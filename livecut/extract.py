"""livecut init: creates the project folder from a video (or URL, via yt-dlp) and transcribes it."""
import json, re, subprocess, sys, time
from pathlib import Path
import imageio_ffmpeg
from livecut import ctx, words as W


def download(url, dest):
    dest.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "yt_dlp", "-f", "bv*[height<=1080]+ba/b[height<=1080]", "--merge-output-format", "mp4",
           "--ffmpeg-location", ctx.FF, "-o", str(dest / "%(title).80s.%(ext)s"), "--print", "after_move:filepath", url]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(r.stderr[-2000:] or "yt-dlp failed (install with: pip install yt-dlp)")
    return Path(r.stdout.strip().splitlines()[-1])


def probe(src):
    gen = imageio_ffmpeg.read_frames(str(src))
    meta = next(gen)
    gen.close()
    w, h = meta["size"]
    return {"duration": round(meta["duration"], 2), "fps": meta["fps"], "width": w, "height": h}


def mmss(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def transcribe(root, model="small"):
    P = ctx.use(root)
    sd = root / "source"
    wav = sd / "audio.wav"
    if not wav.exists():
        ctx.ff("-i", P.src, "-vn", "-ac", "1", "-ar", "16000", wav)
    dur, t0, rows = P.cfg["duration"], time.time(), []
    segs, info = W.segments(wav, model)
    if P.cfg.get("lang", "auto") == "auto":
        P.cfg["lang"] = info.language
        (root / "project.json").write_text(json.dumps(P.cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"language detected: {info.language}")
    with open(sd / "transcript.txt", "w", encoding="utf-8") as f:
        for s in segs:
            rows.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()})
            f.write(f"[{mmss(s.start)} -> {mmss(s.end)}] {s.text.strip()}\n")
            if len(rows) % 200 == 0:
                print(f"  {s.end / dur:4.0%} ({time.time() - t0:.0f}s)", flush=True)
    (sd / "transcript.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    wav.unlink()
    print(f"ok {len(rows)} segments -> {sd / 'transcript.txt'}")


def init(video, root, names=None, model="small", credit=None, lang="auto"):
    root = Path(root).resolve()
    if re.match(r"https?://", str(video)):
        video = download(video, root / "source")
    src = Path(video).resolve()
    if not src.exists():
        raise SystemExit(f"video not found: {src}")
    (root / "source").mkdir(parents=True, exist_ok=True)
    (root / "edits").mkdir(exist_ok=True)
    pj = root / "project.json"
    cfg = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {}
    cfg.update({"source": str(src), "title": src.stem, **probe(src)})
    cfg.setdefault("lang", lang or "auto")
    cfg.setdefault("names", [n.strip() for n in names.split(",")] if names else [])
    cfg.setdefault("fix", {})
    cfg.setdefault("credit", credit or "Full video: <LINK>")
    pj.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"project {root} · {cfg['duration'] / 60:.0f} min · {cfg['width']}x{cfg['height']} @ {cfg['fps']}")
    if not (root / "source" / "transcript.txt").exists():
        transcribe(root, model)
