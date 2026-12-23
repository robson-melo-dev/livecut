"""Whisper local (faster-whisper, CPU int8): segmentos da live inteira e palavras de trechos."""
from faster_whisper import WhisperModel
from livecut import ctx

_models = {}


def model(name):
    if name not in _models:
        _models[name] = WhisperModel(name, device="cpu", compute_type="int8")
    return _models[name]


def prompt():
    names = ctx.P.cfg.get("names") if ctx.P else None
    return ", ".join(names) + "." if names else None


def lang():
    code = ctx.P.cfg.get("lang", "auto") if ctx.P else "auto"
    return None if code == "auto" else code


def segments(path, name="small"):
    """-> (segments, info); info.language is the detected language."""
    return model(name).transcribe(str(path), language=lang(), vad_filter=True, initial_prompt=prompt())


def words(path, name="medium"):
    """-> [{w, s, e}] com tempo por palavra (relativo ao arquivo)."""
    segs, _ = model(name).transcribe(str(path), language=lang(), word_timestamps=True,
                                     vad_filter=True, initial_prompt=prompt())
    return [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)}
            for seg in segs for w in seg.words if w.word.strip()]
