"""Contexto do projeto (uma pasta por live) e o ffmpeg empacotado.

<projeto>/
  project.json        source, duração, fps, tamanho, names (prompt do Whisper), fix, credit
  source/transcript.*  transcrição por segmento (livecut init)
  edits/<id>.json      roteiro de cada corte (escrito pela skill)
  work/                cache (peças, palavras, âncoras)
  out/                 shorts/, long/, thumbnails/, PUBLISH.md
"""
import hashlib, json, subprocess, sys
from pathlib import Path
import imageio_ffmpeg

ASSETS = Path(__file__).resolve().parent / "assets"
FONTS = ASSETS / "fonts"
FF = imageio_ffmpeg.get_ffmpeg_exe()


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.cfg = json.loads((self.root / "project.json").read_text(encoding="utf-8"))
        self.src = self.cfg["source"]
        self.work = self.root / "work"
        self.out = self.root / "out"
        self.edits = self.root / "edits"

    def edit_paths(self, ids=()):
        ps = sorted(self.edits.glob("*.json"))
        if not ids:
            return ps
        # prefixo primeiro ("s" = shorts, "L" = longos); senão, trecho do nome
        pre = [p for p in ps if any(p.stem.startswith(i) for i in ids)]
        return pre or [p for p in ps if any(i in p.stem for i in ids)]

    def load_edit(self, path):
        return json.loads(Path(path).read_text(encoding="utf-8"))


P: Project = None  # definido pela CLI


def use(root):
    global P
    P = Project(root)
    return P


def ff(*args, quiet=True, cwd=None):
    cmd = [FF, "-hide_banner", "-y"] + (["-v", "error"] if quiet else []) + [str(a) for a in args]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg falhou: {' '.join(cmd[:12])}...")
    return r


def digest(obj, n=12):
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:n]
