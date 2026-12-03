"""Deliverables: thumbnails, titles, transcripts (.txt/.srt), timings, QA checks and editing report."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

from .graphics import text_sprite, wrap
from .render import blend
from .utils import fmt_ts, media_info

W, H = 1080, 1920


def qa_check(path: Path, expected_dur: float, src_fps: float) -> dict:
    info = media_info(path)
    res = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-vf", "blackdetect=d=0.08:pix_th=0.06", "-an",
                          "-f", "null", "-"], capture_output=True, text=True)
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", res.stderr)
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,profile,pix_fmt,"
                         "duration,width,height,avg_frame_rate", "-of", "json", str(path)],
                        capture_output=True, text=True).stdout
    import json
    streams = json.loads(pr)["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    vd, ad = float(v.get("duration", 0)), float(a.get("duration", 0)) if a else 0
    checks = {
        "resolution_1080x1920": (info.get("width"), info.get("height")) == (1080, 1920),
        "codec_h264": v["codec_name"] == "h264",
        "pix_fmt_yuv420p": v.get("pix_fmt") == "yuv420p",
        "audio_aac": bool(a) and a["codec_name"] == "aac",
        "fps_matches_source": abs(info.get("fps", 0) - src_fps) < 0.01,
        "duration_ok": abs(info["duration"] - expected_dur) < 0.15,
        "av_duration_gap_ms": round(abs(vd - ad) * 1000),
        "av_sync_ok": abs(vd - ad) < 0.05,
        "black_segments": [(float(s), float(e)) for s, e in blacks],
        "no_black_frames": not blacks,
    }
    checks["all_ok"] = all(checks[k] for k in ("resolution_1080x1920", "codec_h264", "audio_aac", "fps_matches_source",
                                                "duration_ok", "av_sync_ok", "no_black_frames"))
    return checks


def thumbnail(video_out: Path, analysis: dict, clip_offset: float, title: str, style: dict, dest: Path):
    """Sharpest frame with a well-sized face, from the rendered short, + big title."""
    samples = [s for s in analysis["samples"] if s["faces"]]
    if samples:
        best = max(samples, key=lambda s: s["sharp"] * (1 + 4 * max(f["h"] for f in s["faces"])))
        t = max(0.5, best["t"] - clip_offset)
    else:
        t = 1.0
    t = max(4.5, t)  # after the opening title card
    tmp = dest.with_suffix(".raw.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video_out), "-frames:v", "1",
                    str(tmp)], check=False)
    img = cv2.imread(str(tmp))
    if img is None:
        img = np.zeros((H, W, 3), np.uint8)
    tmp.unlink(missing_ok=True)
    # darken lower part for legibility
    grad = np.linspace(0, 0.75, H // 2)[:, None, None]
    img[H // 2:] = (img[H // 2:] * (1 - grad)).astype(np.uint8)
    lines = wrap(title.upper(), 92, "black", 940)[:4]
    y = H * 0.70 - len(lines) * 55
    for k, ln in enumerate(lines):
        col = style["palette"]["accent"] if k == 0 else "#ffffff"
        spr = text_sprite(ln, 92, "black", col, "#000000", 10, 6)
        blend(img, spr, W / 2, y + k * 110, min(1, 980 / spr.shape[1]))
    cv2.imwrite(str(dest), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


def srt(words: list[dict], start: float, roles: dict, max_words=8) -> str:
    out, cur, k = [], [], 1
    J = roles.get("journalist")

    def flush():
        nonlocal k
        if not cur:
            return
        a, b = cur[0]["s"] - start, cur[-1]["e"] - start
        who = "Journaliste" if cur[0].get("spk") == J else "Invité"
        out.append(f"{k}\n{_srt_ts(a)} --> {_srt_ts(b)}\n[{who}] {' '.join(w['w'] for w in cur)}\n")
        k += 1
        cur.clear()

    for w in words:
        if cur and (len(cur) >= max_words or w.get("spk") != cur[-1].get("spk") or re.search(r"[.!?]$", cur[-1]["w"])):
            flush()
        cur.append(w)
    flush()
    return "\n".join(out)


def _srt_ts(s):
    s = max(0, s)
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(sec):02d},{int((sec % 1) * 1000):03d}"


def transcript_txt(sentences, s0, s1, roles) -> str:
    J = roles.get("journalist")
    out, prev = [], None
    for s in sentences[s0:s1 + 1]:
        who = "JOURNALISTE" if s["spk"] == J else "INVITÉ"
        if who != prev:
            out.append(f"\n[{fmt_ts(s['s'])}] {who} :")
            prev = who
        out.append(s["text"])
    return " ".join(out).strip()
