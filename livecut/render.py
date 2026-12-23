"""Renderiza um corte a partir de edits/<id>.json (formato no README / skill).

Pipeline: âncoras -> jump cut (silêncios) -> planos (câmera/tela) -> peças reenquadradas
-> concat -> palavras (Whisper) -> legendas/cards em ASS -> encode final com loudnorm.
As peças são cacheadas pelo conteúdo (tempo + filtro), então mudar um roteiro só refaz o necessário.
"""
import json, re, subprocess
from livecut import ctx, layout, anchors, words as W

FPS = 30
VENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p"]


def snap(t):
    return round(t * FPS) / FPS


def silences(s, e, noise="-34dB", d=0.6):
    r = ctx.ff("-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", ctx.P.src, "-vn",
               "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-", quiet=False)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return [(s + a, s + b) for a, b in zip(st, en)]


def tighten(s, e, sil, keep=0.15):
    """Remove pausas longas (jump cut), mantendo um respiro de `keep` em cada lado."""
    parts, cur = [], s
    for a, b in sil:
        if a + keep < b - keep:
            parts.append((cur, a + keep))
            cur = b - keep
    parts.append((cur, e))
    return [(snap(a), snap(b)) for a, b in parts if b - a > 0.2]


def vf_short(kind, cx):
    sw, sh = ctx.P.cfg["width"], ctx.P.cfg["height"]
    if kind == "cam":
        cw = int(sh * 9 / 16) // 2 * 2
        x = int(min(max(cx - cw / 2, 0), sw - cw))
        return f"crop={cw}:{sh}:{x}:0,scale=1080:1920:flags=lanczos,setsar=1"
    return ("split[a][b];[a]scale=-2:1920,crop=1080:1920,gblur=sigma=40,eq=brightness=-0.12[bg];"
            "[b]scale=1080:-2:flags=lanczos[fg];[bg][fg]overlay=0:(H-h)/2-140,setsar=1")


def vf_long(kind, cx, zoom):
    sw, sh = ctx.P.cfg["width"], ctx.P.cfg["height"]
    if kind == "cam" and zoom:
        w, h = int(sw / 1.2) // 2 * 2, int(sh / 1.2) // 2 * 2  # punch-in de 1.2x no rosto
        x = int(min(max(cx - w / 2, 0), sw - w))
        y = min(int(sh * 0.037), sh - h)
        return f"crop={w}:{h}:{x}:{y},scale=1920:1080:flags=lanczos,setsar=1"
    return "scale=1920:1080:flags=lanczos,setsar=1"


def plan(edl):
    """-> [(qs, qe, kind, cx, zoom, si)] por plano, já sem silêncios. Cacheado por segmentos."""
    short = edl["type"] == "short"
    cache = ctx.P.work / "plans" / f"{ctx.digest([edl['segments'], short])}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    out, zoom = [], False
    for si, (s, e) in enumerate(edl["segments"]):
        s, e = snap(s), snap(e)
        for a, b in tighten(s, e, silences(s, e)):
            for ps, pe, kind, cx in layout.analyze(a, b):
                ps, pe = snap(ps), snap(pe)
                if pe - ps < 1 / FPS:
                    continue
                # long: alterna zoom a cada plano de câmera e a cada ~9 s dentro de planos longos
                subs = [(ps, pe)]
                if not short and kind == "cam" and pe - ps > 14:
                    n = int((pe - ps) // 9)
                    edges = [snap(ps + (pe - ps) * k / n) for k in range(n + 1)]
                    subs = list(zip(edges, edges[1:]))
                for qs, qe in subs:
                    if kind == "cam":
                        zoom = not zoom
                    out.append([qs, qe, kind, cx, zoom, si])
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out), encoding="utf-8")
    return out


def build_pieces(edl):
    """Corta cada plano num arquivo (cache por conteúdo) e devolve a lista + mapa de tempo."""
    short = edl["type"] == "short"
    pd = ctx.P.work / "pieces"
    pd.mkdir(parents=True, exist_ok=True)
    pieces, tmap, t_out = [], [], 0.0
    for qs, qe, kind, cx, zoom, si in plan(edl):
        vf = vf_short(kind, cx) if short else vf_long(kind, cx, zoom)
        f = pd / f"{ctx.digest([qs, qe, vf])}.mkv"
        if not f.exists():
            tmp = f.with_suffix(".tmp.mkv")
            ctx.ff("-ss", f"{qs:.4f}", "-i", ctx.P.src, "-t", f"{qe - qs:.4f}",
                   "-filter_complex", f"[0:v]fps={FPS},{vf}[v]", "-map", "[v]", "-map", "0:a",
                   *VENC, "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", tmp)
            tmp.replace(f)
        pieces.append(f)
        tmap.append((qs, qe, t_out, si))
        t_out += qe - qs
    return pieces, tmap


def to_out(t, tmap, skip_seg=None):
    """Tempo da origem -> tempo do corte. Se cair num silêncio cortado, vai para o próximo plano."""
    cand = [(s, e, o) for s, e, o, si in tmap if si != skip_seg]
    for s, e, o in cand:
        if s <= t < e:
            return o + t - s
    return None


def next_out(t, tmap, skip_seg=None):
    r = to_out(t, tmap, skip_seg)
    if r is not None:
        return r
    nxt = [(s, o) for s, e, o, si in tmap if si != skip_seg and s >= t]
    return min(nxt)[1] if nxt else None


# ---------------------------------------------------------------- ASS

def ts(t):
    t = max(0, t)
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def chunks(ws, max_words, max_chars):
    out, cur = [], []
    for w in ws:
        gap = cur and w["s"] - cur[-1]["e"] > 0.35
        long_ = cur and len(" ".join(x["w"] for x in cur + [w])) > max_chars
        if cur and (len(cur) >= max_words or gap or long_):
            out.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.?!]$", w["w"]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def clean(w):
    return re.sub(r"[,.;:]+$", "", w).upper().replace("{", "(").replace("}", ")")


def ass_header(wid, hei, styles):
    return (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {wid}\nPlayResY: {hei}\nWrapStyle: 0\n"
            "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, "
            "SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
            "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            + "\n".join(styles) + "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
            "MarginV, Effect, Text\n")


YEL, RED = "&H0000E1FF&", "&H002A2AE6&"  # BGR


def ass_short(edl, ws):
    st = ["Style: Cap,Montserrat Black,100,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,8,3,2,50,50,420,1",
          "Style: Hook,Anton,150,&H00101010,&H00FFFFFF,&H0000E1FF,&H00000000,0,0,0,0,100,100,1,0,3,24,0,8,70,70,200,1",
          "Style: Card,Anton,130,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,3,26,0,8,80,80,420,1",
          "Style: CardSub,Montserrat ExtraBold,68,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,3,16,0,8,80,80,610,1"]
    ev = []
    cs = chunks(ws, 3, 16)
    for k, c in enumerate(cs):
        for i, w in enumerate(c):
            end = c[i + 1]["s"] if i + 1 < len(c) else w["e"] + 0.25
            if i + 1 == len(c) and k + 1 < len(cs):
                end = min(end, cs[k + 1][0]["s"])
            txt = " ".join(
                (r"{\c" + YEL + r"\fscx112\fscy112}" + clean(x["w"]) + r"{\r}") if j == i else clean(x["w"])
                for j, x in enumerate(c))
            ev.append(f"Dialogue: 0,{ts(w['s'])},{ts(end)},Cap,,0,0,0,,{txt}")
    if edl.get("hook"):
        ev.append(f"Dialogue: 2,{ts(0)},{ts(4.2)},Hook,,0,0,0,,"
                  r"{\fad(0,200)\fscx40\fscy40\t(0,180,\fscx110\fscy110)\t(180,300,\fscx100\fscy100)}"
                  + edl["hook"].upper())
    return st, ev


def ass_long(edl, tmap):
    st = ["Style: Card,Anton,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,3,18,0,7,70,70,70,1",
          "Style: CardSub,Montserrat ExtraBold,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,3,12,0,7,70,70,205,1",
          "Style: Title,Anton,180,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,9,0,5,120,120,0,1",
          "Style: Fx,Arial,10,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1"]
    ev = []
    if edl.get("teaser"):
        t1 = next(o + (e - s) for s, e, o, si in reversed(tmap) if si == 0)
        rect = r"{\p1}m 0 0 l 1920 0 1920 1080 0 1080{\p0}"
        ev.append(f"Dialogue: 5,{ts(t1 - 0.05)},{ts(t1 + 0.35)},Fx,,0,0,0,,"
                  r"{\an7\pos(0,0)\1c&HFFFFFF&\fad(60,300)}" + rect)
        ev.append(f"Dialogue: 4,{ts(t1)},{ts(t1 + 3.4)},Fx,,0,0,0,,"
                  r"{\an7\pos(0,0)\1c&H000000&\1a&H60&\fad(150,400)}" + rect)
        ev.append(f"Dialogue: 6,{ts(t1 + 0.1)},{ts(t1 + 3.3)},Title,,0,0,0,,"
                  r"{\fad(0,350)\fscx60\fscy60\t(0,220,\fscx105\fscy105)\t(220,350,\fscx100\fscy100)}"
                  + edl["title"].upper().replace("\n", r"\N"))
    return st, ev


def title_end(edl, tmap):
    """Fim do título do longo / gancho do short (cards não podem aparecer por cima deles)."""
    if edl["type"] == "short":
        return 4.3 if edl.get("hook") else 0
    if not edl.get("teaser"):
        return 0
    return next(o + (e - s) for s, e, o, si in reversed(tmap) if si == 0) + 3.4


def callouts(edl, tmap):
    ev, t_min = [], title_end(edl, tmap)
    for c in edl.get("callouts", []):
        t = to_out(c["at"], tmap)
        if t is None:
            print("  callout outside the cut:", c["title"])
            continue
        t = max(t, t_min)
        d = c.get("dur", 3.5)
        pop = r"{\fad(80,250)\fscx30\fscy30\t(0,160,\fscx108\fscy108)\t(160,260,\fscx100\fscy100)}"
        ev.append(f"Dialogue: 3,{ts(t)},{ts(t + d)},Card,,0,0,0,,{pop}{{\\3c{RED}}}" + c["title"].upper())
        if c.get("sub"):
            ev.append(f"Dialogue: 3,{ts(t + 0.15)},{ts(t + d)},CardSub,,0,0,0,,"
                      r"{\fad(120,250)\3c&H000000&}" + c["sub"])
    return ev


def srt(ws):
    def t(x):
        return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x * 1000 % 1000):03d}"
    out = []
    for i, c in enumerate(chunks(ws, 9, 48), 1):
        out.append(f"{i}\n{t(c[0]['s'])} --> {t(c[-1]['e'])}\n{' '.join(w['w'] for w in c)}\n")
    return "\n".join(out)


def apply_fix(ws, fx):
    fx = {k.lower(): v for k, v in fx.items()}
    for w in ws:
        m = re.match(r"^(.*?)([,.;:?!]*)$", w["w"])
        if m[1].lower() in fx:
            w["w"] = fx[m[1].lower()] + m[2]
    return ws


def resolve(edl):
    """Converte âncoras de texto em tempos (segmentos e callouts)."""
    edl["segments"] = [anchors.resolve(s) for s in edl["segments"]]
    for c in list(edl.get("callouts", [])):
        if "say" in c:
            try:
                c["at"] = anchors.say(c["near"], c["say"])
            except SystemExit as e:
                print("  callout skipped:", e)
                edl["callouts"].remove(c)
    return edl


def render(path):
    P = ctx.P
    edl = P.load_edit(path)
    short = edl["type"] == "short"
    print(edl["id"])
    resolve(edl)
    wd = P.work / edl["id"]
    wd.mkdir(parents=True, exist_ok=True)
    pieces, tmap = build_pieces(edl)
    (wd / "tmap.json").write_text(json.dumps(tmap), encoding="utf-8")
    (wd / "list.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in pieces), encoding="utf-8")
    base = wd / "base.mkv"
    ctx.ff("-f", "concat", "-safe", "0", "-i", wd / "list.txt", "-c", "copy", base)
    dur = tmap[-1][2] + tmap[-1][1] - tmap[-1][0]
    wm = P.cfg.get("words_model", {}).get(edl["type"], "medium" if short else "small")
    wj = wd / f"words-{ctx.digest([tmap, wm])}.json"
    if not wj.exists():
        for old in wd.glob("words-*.json"):
            old.unlink()
        wj.write_text(json.dumps(W.words(base, wm), ensure_ascii=False), encoding="utf-8")
    ws = apply_fix(json.loads(wj.read_text(encoding="utf-8")), {**P.cfg.get("fix", {}), **edl.get("fix", {})})
    (wd / "words.json").write_text(json.dumps(ws, ensure_ascii=False), encoding="utf-8")
    st, ev = ass_short(edl, ws) if short else ass_long(edl, tmap)
    ev += callouts(edl, tmap)
    (wd / "subs.ass").write_text(ass_header(1080 if short else 1920, 1920 if short else 1080, st)
                                 + "\n".join(ev) + "\n", encoding="utf-8")
    fonts = P.work / "fonts"  # libass precisa de caminho relativo simples (Windows: "D:" quebra o filtro)
    fonts.mkdir(exist_ok=True)
    for f in ctx.FONTS.glob("*.ttf"):
        if not (fonts / f.name).exists():
            (fonts / f.name).write_bytes(f.read_bytes())
    od = P.out / ("shorts" if short else "long")
    od.mkdir(parents=True, exist_ok=True)
    final = od / f"{edl['id']}.mp4"
    cmd = [ctx.FF, "-hide_banner", "-v", "error", "-y", "-i", "base.mkv",
           "-vf", "subtitles=subs.ass:fontsdir=../fonts",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "48000",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final.with_suffix(".tmp.mp4"))]
    r = subprocess.run(cmd, cwd=wd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(r.stderr[-3000:])
    final.with_suffix(".tmp.mp4").replace(final)  # só substitui o vídeo pronto se o encode terminou
    if not short:
        (od / f"{edl['id']}.srt").write_text(srt(ws), encoding="utf-8")
    print(f"ok {final.name} {dur:.1f}s")
    return final
