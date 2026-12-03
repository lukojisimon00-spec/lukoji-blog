#!/usr/bin/env python3
"""Visual + timing quality control of a rendered project (used by the shorts-quality-control skill).

  python tools/qc.py PROJECT_ID

Writes projects/<id>/outputs/qc/:
  SHORT_NN_sheet.jpg  contact sheet (timestamped) at 1 s, every 3 s and at each animation -> LOOK at it
  qc_report.md        measured checks + caption timing (words highlighted before they are heard)
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio.pipeline import Project  # noqa: E402
from studio.speakers import load_wav  # noqa: E402
from studio.utils import read_json  # noqa: E402


def frame_at(video, t, h=640):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale=-2:{h}", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    img = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)
    if img is not None:
        cv2.putText(img, f"{t:.1f}s", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
        cv2.putText(img, f"{t:.1f}s", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return img


def sheet(video, times, dest, per_row=8):
    imgs = [i for i in (frame_at(video, t) for t in times) if i is not None]
    rows = [imgs[k:k + per_row] for k in range(0, len(imgs), per_row)]
    rows = [np.hstack(r + [np.zeros_like(imgs[0])] * (per_row - len(r))) for r in rows]
    cv2.imwrite(str(dest), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


def onsets(audio, words, sr=16000):
    """Return (word, start, measured_onset) — onset = first 10 ms frame above 35% of the local peak."""
    out = []
    hop = sr // 100
    for w in words:
        a, b = int((w["s"] - 0.25) * sr), int((w["s"] + 0.35) * sr)
        seg = audio[max(0, a):max(0, b)]
        if len(seg) < hop * 3:
            continue
        rms = np.sqrt(np.convolve(seg ** 2, np.ones(hop) / hop, "valid")[::hop])
        if rms.max() < 1e-3:
            continue
        k = int(np.argmax(rms > 0.35 * rms.max()))
        out.append((w["w"], w["s"], max(0, a) / sr + k / 100))
    return out


def main(pid):
    p = Project(pid)
    out = p.f("outputs")
    qc = out / "qc"
    qc.mkdir(exist_ok=True)
    rep = read_json(out / "render_report.json")
    tr = read_json(p.f("transcript.json"))
    audio = load_wav(p.f("media/audio16k.wav"))
    L = [f"# Contrôle qualité — {pid}", ""]
    for r in rep:
        name, qa, t = r["name"], r["qa"], r["topic"]
        video = out / f"{name}.mp4"
        times = sorted(set([1.0] + list(np.arange(3, qa["duration"] - 0.3, 3)) +
                           [c["t0"] + 0.6 for c in r["cues"]]))
        sheet(video, times, qc / f"{name}_sheet.jpg")
        S = tr["sentences"]
        words = tr["words"][S[t["s0"]]["w0"]:S[t["s1"]]["w1"] + 1]
        ons = onsets(audio, words)
        early = [(w, s, o) for w, s, o in ons if s < o - 0.12]
        ch = r["checks"]
        L += [f"## {name} — {t['title']}", "",
              f"- Planche à regarder : `qc/{name}_sheet.jpg` ({len(times)} images)",
              f"- Format/codec/sync/noir : {'OK' if ch['all_ok'] else 'À CORRIGER'} ({ch})",
              f"- Graphiques sur un visage : {qa['face_overlap_frames']} image(s) ; sous-titres hors cadre : "
              f"{qa['offscreen_caption_frames']} ; agrandissement max ×{qa['max_upscale']:.2f}",
              f"- Calage des sous-titres : {len(ons)} mots mesurés, {len(early)} affiché(s) > 120 ms avant d'être "
              f"entendu(s)" + (" : " + ", ".join(f"« {w} » ({o - s:.2f}s)" for w, s, o in
                                                sorted(early, key=lambda x: x[1] - x[2])[:6]) if early else ""), ""]
    (qc / "qc_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
