"""Audio: clip extraction, loudness normalisation, procedural sound effects, optional music bed.

Sound effects are synthesised (no third-party samples, no licence problem). Music is only used
if the user provides a file they have the rights to.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from .config import TARGET_LUFS
from .utils import run

SR = 48000


def _write(path: Path, x: np.ndarray):
    x = np.clip(x, -1, 1)
    st = np.stack([x, x], 1) if x.ndim == 1 else x
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((st * 32767).astype(np.int16).tobytes())


def whoosh(d=0.45):
    n = int(SR * d)
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(n)
    # sweep a resonant band-pass by filtering in the frequency domain per block
    out = np.zeros(n)
    blk = 1024
    for i in range(0, n, blk):
        seg = noise[i:i + blk]
        f = np.fft.rfft(seg)
        freqs = np.fft.rfftfreq(len(seg), 1 / SR)
        c = 300 + 3500 * (i / n)
        f *= np.exp(-((freqs - c) / (c * 0.6)) ** 2)
        out[i:i + blk] = np.fft.irfft(f, len(seg))
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    out = out * env
    return out / (np.abs(out).max() + 1e-9)


def pop(d=0.12, f0=900):
    t = np.arange(int(SR * d)) / SR
    x = np.sin(2 * np.pi * (f0 - 500 * t / d) * t) * np.exp(-t * 35)
    return x / np.abs(x).max()


def ding(d=0.6):
    t = np.arange(int(SR * d)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1568, 1), (2093, 0.6), (3136, 0.25))) * np.exp(-t * 7)
    return x / np.abs(x).max()


def build_sfx(events: list[tuple[float, str]], duration: float, gain_db: float = -20) -> np.ndarray:
    track = np.zeros(int(SR * duration) + SR)
    lib = {"whoosh": whoosh(), "pop": pop(), "ding": ding()}
    g = 10 ** (gain_db / 20)
    for t, kind in events:
        s = lib[kind]
        i = int(max(0, t - (0.2 if kind == "whoosh" else 0)) * SR)
        j = min(len(track), i + len(s))
        track[i:j] += s[: j - i] * g * (0.7 if kind == "whoosh" else 1.0)
    return track[: int(SR * duration)]


def make_audio(src: str, start: float, duration: float, sfx_events, out_wav: Path, work: Path,
               music: str | None = None, sfx: bool = True) -> Path:
    voice = work / "voice.wav"
    # loudness-normalised voice, exact length
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", src, "-t", f"{duration:.3f}", "-vn",
         "-af", f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11,aresample={SR},apad,atrim=0:{duration:.4f}",
         "-ac", "2", "-ar", str(SR), voice])
    inputs = ["-i", voice]
    filt = []
    n = 1
    if sfx and sfx_events:
        fx = work / "sfx.wav"
        _write(fx, build_sfx(sfx_events, duration))
        inputs += ["-i", fx]
        n += 1
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        filt.append(f"[{n}:a]volume=0.22,atrim=0:{duration:.4f}[mus];[mus][0:a]sidechaincompress=threshold=0.03:"
                    f"ratio=8:attack=20:release=400[duck]")
        n += 1
    mix_in = "[0:a]" + ("[1:a]" if sfx and sfx_events else "") + ("[duck]" if music else "")
    k = mix_in.count("[")
    filt.append(f"{mix_in}amix=inputs={k}:normalize=0:duration=first,alimiter=limit=0.95,"
                f"atrim=0:{duration:.4f}[out]")
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[out]",
         "-ar", str(SR), "-ac", "2", out_wav])
    return out_wav
