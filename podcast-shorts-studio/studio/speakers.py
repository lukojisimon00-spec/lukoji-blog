"""Lightweight speaker separation (who speaks when) and role detection (journalist vs guest).

Method: voice timbre features (MFCC mean/std + pitch statistics) computed on short speech
units, clustered with k-means (k chosen by silhouette). It is free and CPU-only.
Limits: overlapping speech and very similar voices are not separated reliably. For
critical work, install pyannote.audio (needs a free Hugging Face token) - see README.
"""
from __future__ import annotations

import logging
import wave
from pathlib import Path

import numpy as np

log = logging.getLogger("studio.speakers")
SR = 16000


def load_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return data.astype(np.float32) / 32768.0


def _mel_fb(n_fft=512, n_mels=40, sr=SR):
    def hz2mel(f):
        return 2595 * np.log10(1 + f / 700)

    def mel2hz(m):
        return 700 * (10 ** (m / 2595) - 1)

    mels = np.linspace(hz2mel(60), hz2mel(sr / 2 - 200), n_mels + 2)
    bins = np.floor((n_fft + 1) * mel2hz(mels) / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), np.float32)
    for m in range(1, n_mels + 1):
        a, b, c = bins[m - 1], bins[m], bins[m + 1]
        for k in range(a, b):
            fb[m - 1, k] = (k - a) / max(1, b - a)
        for k in range(b, c):
            fb[m - 1, k] = (c - k) / max(1, c - b)
    return fb


_FB = _mel_fb()
_DCT = np.cos(np.pi / 40 * (np.arange(40)[None, :] + 0.5) * np.arange(20)[:, None]).astype(np.float32)


def features(x: np.ndarray) -> np.ndarray | None:
    win, hop = 400, 160
    if len(x) < win * 4:
        return None
    x = np.append(x[0], x[1:] - 0.97 * x[:-1])
    n = 1 + (len(x) - win) // hop
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx] * np.hamming(win).astype(np.float32)
    spec = np.abs(np.fft.rfft(frames, 512)) ** 2
    energy = spec.sum(1)
    keep = energy > np.percentile(energy, 30)  # voiced/loud frames only
    if keep.sum() < 10:
        return None
    logmel = np.log(spec[keep] @ _FB.T + 1e-8)
    mfcc = logmel @ _DCT.T
    mfcc = mfcc[:, 1:]  # drop c0 (loudness)
    # crude pitch via autocorrelation peak on voiced frames
    fr = frames[keep][:: max(1, keep.sum() // 60)]
    ac = np.fft.irfft(np.abs(np.fft.rfft(fr, 1024)) ** 2)[:, :400]
    lo, hi = SR // 400, SR // 70
    lag = lo + np.argmax(ac[:, lo:hi], axis=1)
    f0 = SR / lag
    return np.concatenate([mfcc.mean(0), mfcc.std(0), [np.median(f0) / 100, np.std(f0) / 100]])


def _kmeans(X, k, iters=60, seed=0):
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(8):
        C = X[rng.choice(len(X), k, replace=False)]
        for _ in range(iters):
            d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
            lab = d.argmin(1)
            newC = np.array([X[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
            if np.allclose(newC, C):
                break
            C = newC
        inertia = d[np.arange(len(X)), lab].sum()
        if best is None or inertia < best[0]:
            best = (inertia, lab, C)
    return best[1], best[2]


def _silhouette(X, lab):
    D = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1))
    s = []
    for i in range(len(X)):
        same = lab == lab[i]
        if same.sum() <= 1:
            s.append(0)
            continue
        a = D[i, same].sum() / (same.sum() - 1)
        b = min(D[i, lab == j].mean() for j in set(lab) if j != lab[i])
        s.append((b - a) / max(a, b))
    return float(np.mean(s))


def diarize(wav: Path, words: list[dict], max_speakers: int = 4, num_speakers: int | None = None) -> dict:
    audio = load_wav(wav)
    # 1) speech units: consecutive words without long gaps, max ~4 s
    units, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] > 0.45 or w["e"] - cur[0]["s"] > 4.0
                    or cur[-1]["w"].rstrip("»\"')").endswith(("?", ".", "!", "…"))):
            units.append(cur)
            cur = []
        cur.append(w)
    if cur:
        units.append(cur)
    feats, ok = [], []
    for u in units:
        s, e = int(u[0]["s"] * SR), int(u[-1]["e"] * SR)
        f = features(audio[s:e])
        if f is not None:
            feats.append(f)
            ok.append(u)
    if len(feats) < 4:
        for w in words:
            w["spk"] = 0
        return {"num_speakers": 1, "method": "single"}
    X = np.array(feats)
    X = (X - X.mean(0)) / (X.std(0) + 1e-6)
    # sub-sample for silhouette on long files
    rng = np.random.default_rng(0)
    sub = rng.choice(len(X), min(len(X), 600), replace=False)
    if num_speakers:
        k_best = num_speakers
    else:
        scores = {}
        for k in range(2, max_speakers + 1):
            if len(X) <= k * 2:
                break
            lab, _ = _kmeans(X[sub], k)
            scores[k] = _silhouette(X[sub], lab)
        # prefer fewer speakers unless clearly better (podcasts are mostly 2 people)
        k_best = 2
        for k, sc in sorted(scores.items()):
            if k > 2 and sc > scores.get(2, 0) + 0.05:
                k_best = k
        log.info("speaker silhouettes %s -> k=%d", {k: round(v, 3) for k, v in scores.items()}, k_best)
    lab, C = _kmeans(X, k_best)
    # 2) temporal smoothing: a very short unit between two units of the same speaker is relabelled
    lab = lab.copy()
    for i in range(1, len(lab) - 1):
        dur = ok[i][-1]["e"] - ok[i][0]["s"]
        if lab[i - 1] == lab[i + 1] != lab[i] and dur < 1.0:
            lab[i] = lab[i - 1]
    unit_of = {}
    for u, l in zip(ok, lab):
        for w in u:
            unit_of[w["i"]] = int(l)
    last = int(lab[0])
    for w in words:
        if w["i"] in unit_of:
            last = unit_of[w["i"]]
        w["spk"] = last
    return {"num_speakers": int(k_best), "method": "mfcc-kmeans"}


def assign_roles(sentences: list[dict], words: list[dict]) -> dict:
    """The journalist is the speaker who asks the most questions relative to talk time."""
    stats: dict[int, dict] = {}
    for s in sentences:
        st = stats.setdefault(s["spk"], {"q": 0, "n": 0, "time": 0.0})
        st["n"] += 1
        st["time"] += s["e"] - s["s"]
        st["q"] += int(s["is_question"])
    if not stats:
        return {"journalist": None, "stats": {}}
    total = sum(v["time"] for v in stats.values()) or 1
    score = {k: v["q"] / max(1, v["n"]) + 0.3 * (1 - v["time"] / total) for k, v in stats.items()}
    journalist = max(score, key=score.get)
    return {"journalist": journalist, "stats": {str(k): v for k, v in stats.items()}}
