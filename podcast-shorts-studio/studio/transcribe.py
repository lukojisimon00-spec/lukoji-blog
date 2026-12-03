"""Speech-to-text with word timestamps (faster-whisper, runs locally, free)."""
from __future__ import annotations

import logging
import re
from pathlib import Path

from . import config

log = logging.getLogger("studio.transcribe")

SENT_END = re.compile(r"[.!?…]+[\"»)]*$")


def transcribe(wav: Path, language: str | None = None, progress=None) -> dict:
    from faster_whisper import WhisperModel

    device = config.WHISPER_DEVICE
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    compute = config.WHISPER_COMPUTE if device == "cpu" else "float16"
    model = WhisperModel(config.WHISPER_MODEL, device=device, compute_type=compute)
    # decode ourselves (16 kHz mono WAV made by ingest): avoids PyAV version incompatibilities
    from .speakers import load_wav

    segments, info = model.transcribe(
        load_wav(wav),
        language=language or None,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400},
        beam_size=5,
        condition_on_previous_text=False,  # avoids hallucinated repetitions on long files
    )
    words = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if not text:
                continue
            words.append({"i": len(words), "w": text, "s": round(w.start, 3), "e": round(w.end, 3),
                          "p": round(w.probability, 3)})
        if progress and info.duration:
            progress(min(1.0, seg.end / info.duration))
    words = merge_tokens(words)
    return {"language": info.language, "duration": info.duration, "model": config.WHISPER_MODEL,
            "words": words}


def merge_tokens(words: list[dict]) -> list[dict]:
    """Glue Whisper sub-tokens into display words: j + 'ai -> j'ai, avez + -vous, word + ?"""
    out = []
    for w in words:
        t = w["w"]
        glue_left = out and (t[0] in "'’-" and len(t) > 1 or re.fullmatch(r"[?!:;.,…»)%]+", t)
                             or out[-1]["w"][-1] in "'’" or out[-1]["w"] in ("«", "("))
        if glue_left and not (t[0] == "-" and re.match(r"-\s*\d", t)):
            sep = ""
            out[-1]["w"] += sep + t
            out[-1]["e"] = w["e"]
            out[-1]["p"] = min(out[-1]["p"], w["p"])
        else:
            out.append(dict(w))
    for k, w in enumerate(out):
        w["i"] = k
    return out


def build_sentences(words: list[dict], pause_split: float = 1.2) -> list[dict]:
    """Split the word stream into sentences on punctuation, long pauses or speaker change."""
    sents, cur = [], []

    def flush():
        if not cur:
            return
        text = " ".join(w["w"] for w in cur)
        text = re.sub(r"\s+([,.!?;:…»)])", r"\1", text).replace("« ", "« ").replace("( ", "(")
        sents.append({
            "id": len(sents), "w0": cur[0]["i"], "w1": cur[-1]["i"], "s": cur[0]["s"], "e": cur[-1]["e"],
            "text": text, "spk": _majority([w.get("spk") for w in cur]),
            "is_question": text.rstrip().endswith("?"),
        })
        cur.clear()

    for k, w in enumerate(words):
        if cur:
            gap = w["s"] - cur[-1]["e"]
            if gap > pause_split or (w.get("spk") is not None and w.get("spk") != cur[-1].get("spk") and gap > 0.15):
                flush()
        cur.append(w)
        if SENT_END.search(w["w"]):
            flush()
    flush()
    return sents


def _majority(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return max(set(vals), key=vals.count)


def refine_onsets(words: list[dict], audio, sr: int = 16000, early_tol: float = 0.06) -> int:
    """Never show a word before it is heard: move each word start forward to the measured voice onset
    (first 10 ms frame above 35% of the local peak) when Whisper placed it too early. Returns #fixed."""
    import numpy as np

    hop = sr // 100
    fixed = 0
    for k, w in enumerate(words):
        a, b = int((w["s"] - 0.25) * sr), int((w["s"] + 0.35) * sr)
        seg = audio[max(0, a):max(0, b)]
        if len(seg) < hop * 3:
            continue
        rms = np.sqrt(np.convolve(seg ** 2, np.ones(hop) / hop, "valid")[::hop])
        if rms.max() < 1e-3:
            continue
        onset = max(0, a) / sr + int(np.argmax(rms > 0.35 * rms.max())) / 100
        if onset > w["s"] + early_tol and onset < w["e"] - 0.04:
            w["s"] = round(onset - 0.02, 3)
            fixed += 1
    return fixed
