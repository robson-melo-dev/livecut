"""livecut <command> [-p PROJECT_DIR] ...  (without -p: current folder)"""
import argparse, os, sys
from pathlib import Path


def main(argv=None):
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.stdout.reconfigure(line_buffering=True)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="livecut", description="Turn long videos (lives, podcasts) into shorts and long cuts, 100% local.")
    ap.add_argument("-p", "--project", default=".", help="project folder (default: current)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="create the project and transcribe the video")
    s.add_argument("video", help=".mp4 file or URL (YouTube, via yt-dlp)")
    s.add_argument("--names", help="proper names/jargon, comma-separated (Whisper prompt)")
    s.add_argument("--model", default="small", help="Whisper model for transcription (small|medium)")
    s.add_argument("--lang", default="auto", help="spoken language code (en, pt, es...) or auto-detect")
    s.add_argument("--credit", help="credit line / link to the full video, used in descriptions")

    s = sub.add_parser("outline", help="transcript in 60 s blocks")
    s.add_argument("a", nargs="?", type=float, default=0)
    s.add_argument("b", nargs="?", type=float, default=1e9)
    s.add_argument("--step", type=float, default=60)

    s = sub.add_parser("lines", help="transcript lines with time in seconds")
    s.add_argument("a", type=float)
    s.add_argument("b", type=float)

    s = sub.add_parser("probe", help="exact words near T; tests an anchor phrase")
    s.add_argument("t", type=float)
    s.add_argument("phrase", nargs="?")

    s = sub.add_parser("faces", help="face contact sheets (pick the thumbnail frame)")
    s.add_argument("a", type=float)
    s.add_argument("b", type=float)
    s.add_argument("--step", type=float, default=2.0)
    s.add_argument("--name")

    for name, h in [("render", "render cuts"), ("thumbs", "generate thumbnails"),
                    ("publish", "chapters + PUBLISH.md"), ("check", "contact sheets to review"),
                    ("all", "render + thumbs + publish + check")]:
        s = sub.add_parser(name, help=h)
        s.add_argument("ids", nargs="*", help="filter edits by name (substring)")

    a = ap.parse_args(argv)
    root = Path(a.project).resolve()
    if a.cmd == "init":
        from livecut import extract
        return extract.init(a.video, root, a.names, a.model, a.credit, a.lang)

    from livecut import ctx
    if not (root / "project.json").exists():
        raise SystemExit(f"{root} is not a project (run: livecut -p {root} init <video>)")
    P = ctx.use(root)
    from livecut import review, render, thumbs, publish
    if a.cmd == "outline":
        return review.outline(a.a, a.b, a.step)
    if a.cmd == "lines":
        return review.lines(a.a, a.b)
    if a.cmd == "probe":
        return review.probe(a.t, a.phrase)
    if a.cmd == "faces":
        return review.faces(a.a, a.b, a.step, a.name)

    paths = P.edit_paths(a.ids)
    if not paths:
        raise SystemExit(f"no edits in {P.edits}" + (f" matching {a.ids}" if a.ids else ""))
    failed = []
    if a.cmd in ("render", "all"):
        for p in paths:
            try:
                render.render(p)
            except SystemExit as e:
                print("FAILED", p.stem, e)
                failed.append(p.stem)
    ok = [p for p in paths if p.stem not in failed]
    if a.cmd in ("thumbs", "all"):
        thumbs.run(ok)
    if a.cmd in ("publish", "all"):
        publish.run(paths)
    if a.cmd in ("check", "all"):
        review.check(ok)
    if failed:
        raise SystemExit(f"{len(failed)} failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
