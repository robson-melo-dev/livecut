"""Divide um trecho do vídeo em planos (cortes de câmera) e diz, para cada plano,
se é câmera (rosto grande -> dá para recortar 9:16 no rosto) ou tela gráfica."""
import subprocess
import numpy as np
import cv2
from livecut import ctx

W, H, FPS = 640, 360, 30
_det = None


def detector():
    global _det
    if _det is None:
        _det = cv2.FaceDetectorYN.create(str(ctx.ASSETS / "yunet.onnx"), "", (W, H), 0.7)
    return _det


def scale():
    return ctx.P.cfg.get("width", 1920) / W


def frames(start, end, fps=FPS):
    cmd = [ctx.FF, "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", ctx.P.src,
           "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def faces(f, min_w=0):
    _, fs = detector().detect(f)
    return [r for r in (fs if fs is not None else []) if r[2] >= min_w]


def analyze(start, end, min_shot=0.4):
    """-> [(s, e, kind, cx)] em tempo de origem; cx em px da origem."""
    sc = scale()
    min_face = ctx.P.cfg.get("min_face", 200) / sc  # rosto >= 200 px na origem = câmera (PIP é menor)
    cuts, samples, prev, i = [0], {}, None, -1
    for i, f in enumerate(frames(start, end)):
        g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (320, 180))
        if prev is not None:
            d = float(np.mean(cv2.absdiff(g, prev)))
            if d > 28 and (i - cuts[-1]) / FPS >= min_shot:
                cuts.append(i)
        if i % 10 == 0:
            samples[i] = f
        prev = g
    cuts.append(i + 1)
    shots = []
    for a, b in zip(cuts, cuts[1:]):
        xs = []
        for k, f in samples.items():
            if a <= k < b:
                fs = faces(f, min_face)
                if fs:
                    x, y, w, h = max(fs, key=lambda r: r[2])[:4]
                    xs.append((x + w / 2) * sc)
        hits = len(xs) / max(1, len([k for k in samples if a <= k < b]))
        kind = "cam" if xs and hits >= 0.4 else "gfx"
        cx = float(np.median(xs)) if xs else ctx.P.cfg.get("width", 1920) / 2
        shots.append([start + a / FPS, start + b / FPS, kind, cx])
    # funde planos vizinhos iguais (rosto no mesmo lugar)
    merged = []
    for s in shots:
        if merged and merged[-1][2] == s[2] and (s[2] == "gfx" or abs(merged[-1][3] - s[3]) < 120):
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    return merged
