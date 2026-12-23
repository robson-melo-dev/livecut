"""Ferramentas para ler a live e conferir resultados sem gastar contexto."""
import json, re, subprocess
import cv2
from PIL import Image, ImageDraw
from livecut import ctx, anchors, layout


def _rows():
    for line in open(ctx.P.root / "source" / "transcript.txt", encoding="utf-8"):
        m = re.match(r"\[(\d+):([\d.]+) -> [\d:.]+\] (.*)", line)
        if m:
            yield int(m[1]) * 60 + float(m[2]), m[3].strip()


def hms(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


def outline(a=0, b=1e9, step=60):
    """Transcrição em blocos de `step` s: uma linha por bloco, para mapear os assuntos."""
    cur, buf = None, []
    for t, txt in _rows():
        if not a <= t < b:
            continue
        k = int(t // step)
        if k != cur:
            if buf:
                print(" ".join(buf))
            cur, buf = k, [f"[{hms(t)}]"]
        buf.append(txt)
    if buf:
        print(" ".join(buf))


def lines(a, b):
    """Linhas com o tempo em segundos (o que vai nos campos `near` dos edits)."""
    for t, txt in _rows():
        if a <= t < b:
            print(f"{t:7.1f} {txt}")


def probe(t, phrase=None, span=20):
    """Palavras com tempo exato perto de t; com frase, testa a âncora."""
    ws = anchors.window_words(t - span, t + span)
    print(" ".join(f"{w['w']}[{w['s']:.1f}]" for w in ws))
    if phrase:
        try:
            ws, i, j, r = anchors.search(t - span, t + span, phrase)
            print(f"\n-> {ws[i]['s']:.2f}–{ws[j]['e']:.2f} ({r:.2f})")
        except SystemExit as e:
            print("\n->", e)


def faces(a, b, step=2.0, name=None):
    """Folhas de contato (rotuladas pelo tempo) só com quadros de rosto grande — para thumbnails."""
    out = ctx.P.work / "thumbs" / (name or f"{a:.0f}_{b:.0f}")
    out.mkdir(parents=True, exist_ok=True)
    hits = []
    for i, f in enumerate(layout.frames(a, b, fps=1 / step)):
        fs = layout.faces(f)
        if fs and max(r[2] for r in fs) > 70:
            hits.append((a + i * step, Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))))
    cols, tw, th, per, files = 6, 320, 180, 36, []
    for n in range(0, len(hits), per):
        part = hits[n:n + per]
        sheet = Image.new("RGB", (cols * tw, ((len(part) + cols - 1) // cols) * th), "black")
        d = ImageDraw.Draw(sheet)
        for k, (t, im) in enumerate(part):
            x, y = k % cols * tw, k // cols * th
            sheet.paste(im.resize((tw, th)), (x, y))
            d.rectangle((x, y, x + 52, y + 14), fill="black")
            d.text((x + 3, y + 2), f"{t:.1f}", fill="yellow")
        files.append(out / f"sheet-{n // per}.jpg")
        sheet.save(files[-1], quality=80)
    print(len(hits), "frames", *files, sep="\n")


def check(paths):
    """Mosaico de cada saída + primeiras/últimas palavras, em work/check/."""
    cd = ctx.P.work / "check"
    cd.mkdir(parents=True, exist_ok=True)
    for p in paths:
        e = ctx.P.load_edit(p)
        short = e["type"] == "short"
        mp4 = ctx.P.out / ("shorts" if short else "long") / f"{e['id']}.mp4"
        if not mp4.exists():
            print("  not rendered:", e["id"])
            continue
        tm = json.loads((ctx.P.work / e["id"] / "tmap.json").read_text(encoding="utf-8"))
        dur = tm[-1][2] + tm[-1][1] - tm[-1][0]
        jpg = cd / f"{e['id']}.jpg"
        # short: 12 quadros do vídeo todo; longo: abertura (teaser + título) a cada 2,5 s
        vf = (f"fps=12/{dur:.2f},scale=216:-1,tile=6x2" if short else "fps=1/2.5,scale=320:-1,tile=4x4")
        try:
            ctx.ff(*([] if short else ["-t", 40]), "-i", mp4, "-vf", vf, "-frames:v", 1, jpg)
        except SystemExit:
            print(f"  UNREADABLE: {mp4.name} — render again (livecut render {e['id']})")
            continue
        ws = json.loads((ctx.P.work / e["id"] / "words.json").read_text(encoding="utf-8"))
        print(f"{e['id']} {dur:.1f}s {jpg}\n  «{' '.join(w['w'] for w in ws[:10])} … {' '.join(w['w'] for w in ws[-10:])}»")
