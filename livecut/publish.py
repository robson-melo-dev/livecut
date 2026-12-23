"""Capítulos dos longos (tempo da origem -> tempo do corte) e out/PUBLISH.md.

No edit do longo: "chapters": [[t_origem, "frase dita", "Título do capítulo"], ...]
                  "publish": {"title": "...", "alt": "...", "description": "...", "tags": "#a #b"}
No edit do short: "publish": {"title": "..."}
"""
import json
from livecut import ctx, anchors
from livecut.render import next_out


def ts(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def chapters(edl):
    p = ctx.P.work / edl["id"] / "tmap.json"
    if not p.exists():
        raise SystemExit(f"{edl['id']}: render it first (livecut render {edl['id']})")
    tm = json.loads(p.read_text(encoding="utf-8"))
    rows = [(0, {"pt": "Introdução", "es": "Introducción"}.get(ctx.P.cfg.get("lang"), "Intro"))]
    for near, phrase, title in edl.get("chapters", []):
        try:
            # capítulo aponta para o trecho principal, não para a repetição no teaser
            t = next_out(anchors.say(near, phrase), tm, 0 if edl.get("teaser") else None)
        except SystemExit as e:
            print("  chapter skipped:", e)
            continue
        if t is not None and t >= 10:
            rows.append((t, title))
    rows.sort()
    # YouTube exige capítulos com >= 10 s
    out = [rows[0]]
    for t, title in rows[1:]:
        if t - out[-1][0] >= 10:
            out.append((t, title))
    return [f"{ts(t)} {title}" for t, title in out]


def duration(edl):
    p = ctx.P.work / edl["id"] / "tmap.json"
    if not p.exists():
        return None
    s, e, o, _ = json.loads(p.read_text(encoding="utf-8"))[-1]
    return o + e - s


def run(paths):
    P = ctx.P
    credit = P.cfg.get("credit", "Full video: <LINK>")
    edls = [P.load_edit(p) for p in paths]
    longs = [e for e in edls if e["type"] == "long"]
    shorts = [e for e in edls if e["type"] == "short"]
    md = [f"# Publishing — {P.cfg.get('title', P.root.name)}", "",
          "> Long-cut captions: upload the `.srt` with the same name (YouTube Studio → Subtitles).",
          "> Thumbnails: publish with **A** and add the others to YouTube's \"Test & compare\".", ""]
    if longs:
        md.append("## Long cuts\n")
    for e in longs:
        pub, dur = e.get("publish", {}), duration(e)
        md.append(f"### `long/{e['id']}.mp4`" + (f" ({ts(dur)})" if dur else ""))
        md.append(f"**Title:** {pub.get('title', e.get('title', '').replace(chr(10), ' '))}")
        if pub.get("alt"):
            md.append(f"**Alternative:** {pub['alt']}")
        th = [f"`thumbnails/{e['id']}-{'ABCDEF'[k]}.jpg`" for k in range(len(e.get("thumbs", [])))]
        if th:
            md.append("**Thumbs:** " + " · ".join(th))
        md.append("**Description:**\n")
        if pub.get("description"):
            md.append(pub["description"] + "\n")
        md.append(credit + "\n")
        try:
            md.append("\n".join(chapters(e)) + "\n")
        except SystemExit as err:
            md.append(f"(chapters pending: {err})\n")
        if pub.get("tags"):
            md.append(pub["tags"] + "\n")
    if shorts:
        md += ["## Shorts (`shorts/`)", "", f"Description: `{credit} #shorts`", "",
               "| File | Title |", "|---|---|"]
        md += [f"| {e['id']} | {e.get('publish', {}).get('title', e.get('hook', '').capitalize())} |" for e in shorts]
    P.out.mkdir(parents=True, exist_ok=True)
    (P.out / "PUBLISH.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("ok", P.out / "PUBLISH.md")
