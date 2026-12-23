"""Acha o tempo exato (por palavra) de uma frase dentro de uma janela da origem.

Segmento no edit: {"near": [a, b], "from": "primeiras palavras", "to": "últimas palavras"}
-> [início da 1ª palavra de `from`, fim da última palavra de `to`].

O Whisper às vezes "engole" o começo de uma janela que abre no meio da fala; por isso cada
busca tenta a janela padrão e, se não achar, janelas deslocadas.
"""
import json, re, unicodedata
from difflib import SequenceMatcher
from livecut import ctx, words as W

SHIFTS = (0, -6, 6, -12)


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def window_words(a, b):
    d = ctx.P.work / "anchors"
    d.mkdir(parents=True, exist_ok=True)
    a = max(0.0, a)
    j = d / f"{a:.0f}_{b:.0f}.json"
    if not j.exists():
        wav = d / f"{a:.0f}_{b:.0f}.wav"
        ctx.ff("-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", ctx.P.src, "-vn", "-ac", "1", "-ar", "16000", wav)
        ws = [dict(w, s=round(w["s"] + a, 3), e=round(w["e"] + a, 3)) for w in W.words(wav, ctx.P.cfg.get("anchor_model", "medium"))]
        wav.unlink()
        if not ws:
            return []  # não guarda janela vazia (falha do VAD); a próxima tentativa refaz
        j.write_text(json.dumps(ws, ensure_ascii=False), encoding="utf-8")
    return json.loads(j.read_text(encoding="utf-8"))


def find(ws, phrase, after=-1, min_ratio=0.6):
    toks = norm(phrase).split()
    n = len(toks)
    best, bi = 0, None
    for i in range(len(ws) - n + 1):
        if ws[i]["s"] < after:
            continue
        cand = " ".join(norm(w["w"]) for w in ws[i:i + n])
        r = SequenceMatcher(None, cand, " ".join(toks)).ratio()
        if r > best:
            best, bi = r, i
    if bi is None or best < min_ratio:
        raise SystemExit(f"anchor not found ({best:.2f}): {phrase}")
    return bi, bi + n - 1, best


def search(a, b, phrase, after=-1):
    """Tenta a janela [a, b] e deslocamentos -> (words, i, j, ratio)."""
    err = None
    for d in SHIFTS:
        ws = window_words(a + d, b + d)
        try:
            return (ws, *find(ws, phrase, after))
        except SystemExit as e:
            err = e
    raise err


def resolve(seg):
    if isinstance(seg, list):
        return seg
    a, b = seg["near"]
    w1, i, _, r1 = search(a - 8, a + 30, seg["from"])
    w2, _, j, r2 = search(b - 30, b + 8, seg["to"], after=w1[i]["s"])
    s, e = w1[i]["s"] - 0.12, w2[j]["e"] + 0.3
    if j + 1 < len(w2):
        e = min(e, w2[j + 1]["s"] - 0.03)
    print(f"  [{s:8.2f} {e:8.2f}] {r1:.2f}/{r2:.2f} {seg['from'][:30]}… {seg['to'][-30:]}")
    return [s, e]


def say(t, phrase):
    ws, i, _, _ = search(t - 20, t + 20, phrase)
    return ws[i]["s"]
