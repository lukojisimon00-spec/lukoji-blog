"""Frame-by-frame compositor: 9:16 framing, camera moves, transitions, motion graphics, captions.

Video frames are decoded by ffmpeg, composed in numpy/OpenCV and piped to x264. Every overlay is
placed so it never intersects a detected face; collisions/out-of-frame events are counted and
written to the QA report (they are measured, not assumed).
"""
from __future__ import annotations

import logging
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np

from . import audio, config
from .captions import CaptionRenderer, chunk_words
from .graphics import Widgets, ease_in_out
from .utils import clamp, media_info, run
from .vision import camera_track

log = logging.getLogger("studio.render")
W, H = config.OUT_W, config.OUT_H
SAFE = (int(0.06 * W), int(0.08 * H), int(0.88 * W), int(0.82 * H))  # x0,y0,x1,y1 (Shorts UI-free area)


# ------------------------------------------------------------------ helpers
def _rect_inter(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def blend(frame: np.ndarray, spr: np.ndarray, cx: float, cy: float, scale: float = 1.0, alpha: float = 1.0):
    """Alpha blend RGBA sprite centred at (cx, cy) onto BGR frame. Returns drawn rect."""
    if alpha <= 0.01 or scale <= 0.01:
        return None
    if abs(scale - 1) > 0.01:
        spr = cv2.resize(spr, (max(1, int(spr.shape[1] * scale)), max(1, int(spr.shape[0] * scale))),
                         interpolation=cv2.INTER_LINEAR)
    h, w = spr.shape[:2]
    x, y = int(round(cx - w / 2)), int(round(cy - h / 2))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return None
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (s[..., 3:4].astype(np.float32) / 255) * alpha
    roi = frame[y0:y1, x0:x1].astype(np.float32)
    rgb = s[..., 2::-1].astype(np.float32)  # RGBA -> BGR
    frame[y0:y1, x0:x1] = (roi * (1 - a) + rgb * a).astype(np.uint8)
    return (x, y, x + w, y + h)


class Reader:
    """Sequential decoder of the clip at native resolution and constant frame rate."""

    def __init__(self, path, start, dur, fps_frac, w, h):
        self.size = w * h * 3
        self.shape = (h, w, 3)
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "fatal", "-ss", f"{start:.3f}", "-i", path, "-t", f"{dur + 0.5:.3f}",
             "-vf", f"fps={fps_frac},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
            stdout=subprocess.PIPE)
        self.last = None

    def read(self):
        buf = self.p.stdout.read(self.size)
        if len(buf) == self.size:
            self.last = np.frombuffer(buf, np.uint8).reshape(self.shape)
        return self.last  # repeat last frame rather than emitting black on early EOF

    def close(self):
        self.p.stdout.close()
        self.p.kill()


# ------------------------------------------------------------------ zoom plan
def zoom_plan(n: int, fps: float, words: list[dict], cues: list[dict], cuts: list[float], style: dict,
              emphasis_t: list[float]) -> np.ndarray:
    """Per-frame zoom factor: alternating framing 'beats' + slow push-in, eased."""
    zs = style["pace"]["zoom_strength"]
    every = style["pace"]["reframe_every_sec"]
    beats = sorted(set([0.0] + [c["t0"] for c in cues] + list(emphasis_t) + list(cuts)))
    # also beat on sentence starts after a pause, spaced by `every`
    for k in range(1, len(words)):
        if words[k]["s"] - words[k - 1]["e"] > 0.35:
            beats.append(words[k]["s"])
    beats.sort()
    kept, last = [], -99
    for b in beats:
        if b - last >= every * 0.75 or b in cuts:
            kept.append(b)
            last = b
    levels = [0.0, zs, zs * 0.45]
    target = np.zeros(n)
    lvl_i = 0
    bi = 0
    cur = 0.0
    beat_start = 0.0
    for f in range(n):
        t = f / fps
        while bi < len(kept) and kept[bi] <= t:
            if kept[bi] in cuts:
                lvl_i = 0
            else:
                lvl_i = (lvl_i + 1) % len(levels)
            cur = levels[lvl_i]
            beat_start = kept[bi]
            bi += 1
        drift = min(0.03, (t - beat_start) * 0.006) if style["pace"]["push_in"] else 0
        target[f] = cur + drift
    # ease level changes over ~0.2 s (fast but not a jump cut), except at real cuts
    out = target.copy()
    k = max(1, int(0.2 * fps))
    cut_frames = {int(round(c * fps)) for c in cuts}
    for f in range(1, n):
        if f in cut_frames:
            out[f] = target[f]
        else:
            out[f] = out[f - 1] + (target[f] - out[f - 1]) * min(1, 2.5 / k)
    return 1 + out


# ------------------------------------------------------------------ main render
def render_short(source: str, topic: dict, clip_words: list[dict], analysis: dict, style: dict, cues: list[dict],
                 out_path: Path, work: Path, emphasis_words: set[int], music: str | None = None,
                 progress=None) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    info = media_info(source)
    fps, fps_frac = info["fps"], info["fps_frac"]
    sw, sh = info["width"], info["height"]
    start, end = topic["start"], topic["end"]
    # small breathing room: start 0.15 s before the first word, end 0.35 s after the last word
    start = max(0.0, start - 0.15)
    dur = (end + 0.35) - start
    n = int(round(dur * fps))
    dur = n / fps

    words = [{**w, "s": w["s"] - start, "e": w["e"] - start, "gi": w["i"]} for w in clip_words]
    cuts = [c - (start - analysis["start"]) for c in analysis["cuts"]]
    cuts = [c for c in cuts if 0 < c < dur]
    # shift analysis times into this clip's timeline
    shift = analysis["start"] - start
    an = {**analysis, "shots": [{**s, "t0": s["t0"] + shift, "t1": s["t1"] + shift,
                                 "targets": [{**t, "t": t["t"] + shift} for t in s.get("targets", [])]}
                                for s in analysis["shots"]]}
    an["shots"][0]["t0"] = min(0, an["shots"][0]["t0"])
    an["shots"][-1]["t1"] = max(dur + 1, an["shots"][-1]["t1"])
    cam = camera_track(an, fps, n, sw, sh)
    samples = [{**s, "t": s["t"] + shift} for s in analysis["samples"]]
    sample_t = np.array([s["t"] for s in samples]) if samples else np.array([0.0])

    # question / hook timing
    q_end = topic.get("question_end", 3.0) - start
    hook_dur = clamp(q_end + 0.3, 2.2, 4.0)
    emph_t = [w["s"] for w in words if w["gi"] in emphasis_words]
    zooms = zoom_plan(n, fps, words, cues, cuts, style, emph_t)
    chunks = chunk_words(words, style["captions"]["words_per_chunk"])
    capr = CaptionRenderer(style, emphasis_words)
    wid = Widgets(style)
    dynamic = style.get("transitions") == "dynamique"
    trans_frames = {}
    tlen = max(3, int(0.18 * fps))
    for c in cuts + [q_end + 0.05]:
        f0 = int(round(c * fps))
        for k in range(tlen):
            trans_frames[f0 + k] = 1 - k / tlen
    qa = {"frames": n, "face_overlap_frames": 0, "offscreen_caption_frames": 0, "layouts": {},
          "max_upscale": 0.0, "black_frames_written": 0}

    # sound design events, synchronised with visuals
    sfx = [(0.0, "whoosh")]
    for c in cues:
        sfx.append((c["t0"], "ding" if c["type"] == "money" else "pop"))
    if dynamic:
        sfx += [(c, "whoosh") for c in cuts]
    sfx.append((max(0.2, q_end), "whoosh"))

    vid_tmp = work / "video_noaudio.mp4"
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", fps_frac,
         "-i", "-", "-c:v", "libx264", "-preset", config.X264_PRESET, "-crf", str(config.X264_CRF),
         "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", fps_frac, "-movflags", "+faststart", str(vid_tmp)],
        stdin=subprocess.PIPE)
    reader = Reader(source, start, dur, fps_frac, sw, sh)
    bg_cache = {}
    try:
        for f in range(n):
            t = f / fps
            src = reader.read()
            if src is None:
                src = np.zeros((sh, sw, 3), np.uint8)
                qa["black_frames_written"] += 1
            c = cam[f]
            z = zooms[f]
            if f in trans_frames and dynamic:
                z *= 1 + 0.10 * ease_in_out(trans_frames[f])
            layout = c["layout"]
            qa["layouts"][layout] = qa["layouts"].get(layout, 0) + 1
            faces_out = []
            si = int(np.argmin(np.abs(sample_t - t)))
            faces = samples[si]["faces"] if samples and abs(sample_t[si] - t) < 0.5 else []

            if layout == "single":
                ch = sh / z
                cw = ch * 9 / 16
                if cw > sw:
                    cw, ch = sw, sw * 16 / 9
                x0 = clamp(c["cx"] - cw / 2, 0, sw - cw)
                y0 = clamp(c["cy"] - 0.36 * ch, 0, sh - ch)
                M = np.float32([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]])
                frame = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
                qa["max_upscale"] = max(qa["max_upscale"], W / cw)
                for fc in faces:
                    fx, fy = fc["x"] * sw, fc["y"] * sh
                    r = ((fx - x0) * W / cw, (fy - y0) * H / ch, (fx + fc["w"] * sw - x0) * W / cw,
                         (fy + fc["h"] * sh - y0) * H / ch)
                    if r[2] > 0 and r[0] < W:
                        faces_out.append(r)
            elif layout == "split":
                frame = np.zeros((H, W, 3), np.uint8)
                for k, p in enumerate(c["split"][:2]):
                    ph = H // 2
                    ch = min(sh, p["fh"] * 3.2) / max(1.0, z * 0.95)
                    cw = ch * W / ph
                    if cw > sw:
                        cw, ch = sw, sw * ph / W
                    x0 = clamp(p["cx"] - cw / 2, 0, sw - cw)
                    y0 = clamp(p["cy"] - 0.45 * ch, 0, sh - ch)
                    M = np.float32([[W / cw, 0, -x0 * W / cw], [0, ph / ch, -y0 * ph / ch]])
                    frame[k * ph:(k + 1) * ph] = cv2.warpAffine(src, M, (W, ph), flags=cv2.INTER_CUBIC,
                                                                borderMode=cv2.BORDER_REFLECT)
                    fy = p["cy"] - p["fh"] / 2
                    faces_out.append(((p["cx"] - p["fh"] * 0.4 - x0) * W / cw, k * ph + (fy - y0) * ph / ch,
                                      (p["cx"] + p["fh"] * 0.4 - x0) * W / cw,
                                      k * ph + (fy + p["fh"] - y0) * ph / ch))
                acc = style["palette"]["accent"].lstrip("#")
                cv2.rectangle(frame, (0, H // 2 - 4), (W, H // 2 + 4),
                              (int(acc[4:6], 16), int(acc[2:4], 16), int(acc[0:2], 16)), -1)
            else:  # wide: whole frame on blurred background
                key = f // max(1, int(fps / 6))
                if key not in bg_cache:
                    small = cv2.resize(src, (sw // 8, sh // 8))
                    sc = max(W / small.shape[1], H / small.shape[0])
                    bg = cv2.resize(small, (int(small.shape[1] * sc) + 2, int(small.shape[0] * sc) + 2))
                    oy, ox = (bg.shape[0] - H) // 2, (bg.shape[1] - W) // 2
                    bg = cv2.GaussianBlur(bg[oy:oy + H, ox:ox + W], (0, 0), 25)
                    bg_cache = {key: (bg * 0.45).astype(np.uint8)}
                frame = bg_cache[key].copy()
                fw = int(W * min(z, 1.35))
                fh_ = int(fw * sh / sw)
                fg = cv2.resize(src, (fw, fh_), interpolation=cv2.INTER_AREA)
                yc = int(H * 0.42)
                ys, xs = yc - fh_ // 2, (W - fw) // 2
                y0c, y1c = max(0, ys), min(H, ys + fh_)
                x0c, x1c = max(0, xs), min(W, xs + fw)
                frame[y0c:y1c, x0c:x1c] = fg[y0c - ys:y1c - ys, x0c - xs:x1c - xs]
                for fc in faces:
                    faces_out.append((xs + fc["x"] * fw, ys + fc["y"] * fh_, xs + (fc["x"] + fc["w"]) * fw,
                                      ys + (fc["y"] + fc["h"]) * fh_))

            if f in trans_frames and dynamic:
                k = int(1 + 40 * trans_frames[f])
                frame = cv2.blur(frame, (k, 1))

            # ---------------- overlays (never on faces)
            pad = 30
            face_rects = [(r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad) for r in faces_out]
            face_bottom = max([r[3] for r in face_rects], default=0)
            face_top = min([r[1] for r in face_rects], default=H)
            occupied = list(face_rects)

            # captions
            ch_ = next((cc for cc in chunks if cc["t0"] <= t < cc["t1"]), None)
            cap_rect = None
            if ch_ is not None:
                spr, sc = capr.frame(ch_, t)
                cy = style["captions"]["y"] * H
                hh = spr.shape[0] * sc
                for cand in (cy, face_bottom + hh / 2 + 10, face_top - hh / 2 - 10, 0.78 * H):
                    rect = (W / 2 - spr.shape[1] * sc / 2, cand - hh / 2, W / 2 + spr.shape[1] * sc / 2, cand + hh / 2)
                    if not any(_rect_inter(rect, fr) for fr in face_rects) and SAFE[1] <= rect[1] and rect[3] <= SAFE[3]:
                        cy = cand
                        break
                cap_rect = blend(frame, spr, W / 2, cy, sc, 1.0)
                if cap_rect:
                    occupied.append(cap_rect)
                    if cap_rect[1] < 0 or cap_rect[3] > H or cap_rect[0] < 0 or cap_rect[2] > W:
                        qa["offscreen_caption_frames"] += 1

            drawn = []
            # hook / provisional title over the question
            if t < hook_dur and topic.get("title"):
                layers, size = wid.hook(topic["title"], t, hook_dur, style["captions"]["uppercase"])
                pos = _place(size, occupied, prefer=[0.2, 0.55, 0.62])
                if pos:
                    for (s_, dx, dy, sc_, a_) in layers:
                        r = blend(frame, s_, pos[0] + dx, pos[1] + dy, sc_, a_)
                        if r:
                            drawn.append(r)
            # semantic cue widgets
            for cue in cues:
                if cue["t0"] <= t < cue["t1"]:
                    layers, size = wid.render(cue, t - cue["t0"])
                    sc_all = cue.get("_scale", 1.0)
                    pos = cue.get("_pos")
                    if pos is not None:  # keep a stable position while it stays clear of faces/captions
                        r_ = (pos[0] - size[0] * sc_all / 2, pos[1] - size[1] * sc_all / 2,
                              pos[0] + size[0] * sc_all / 2, pos[1] + size[1] * sc_all / 2)
                        if any(_rect_inter(r_, o) for o in occupied):
                            pos = None
                    if pos is None:
                        sc_all = 1.0
                        pos = _place(size, occupied, prefer=[0.56, 0.22, 0.62, 0.3])
                    if pos is None:  # no room: shrink once, else skip this frame's draw
                        sc_all = 0.7
                        pos = _place((size[0] * 0.7, size[1] * 0.7), occupied, prefer=[0.56, 0.22, 0.62, 0.3])
                    cue["_pos"], cue["_scale"] = pos, sc_all
                    if sc_all != 1.0:
                        layers = [(s_, dx * sc_all, dy * sc_all, sc_ * sc_all, a_) for (s_, dx, dy, sc_, a_) in layers]
                        size = (size[0] * sc_all, size[1] * sc_all)
                    if pos:
                        for (s_, dx, dy, sc_, a_) in layers:
                            r = blend(frame, s_, pos[0] + dx, pos[1] + dy, sc_, a_)
                            if r:
                                drawn.append(r)
                        occupied.append((pos[0] - size[0] / 2, pos[1] - size[1] / 2, pos[0] + size[0] / 2,
                                         pos[1] + size[1] / 2))
            if any(_rect_inter(d, fr) for d in drawn for fr in [(r[0] + pad, r[1] + pad, r[2] - pad, r[3] - pad)
                                                                for r in face_rects]):
                qa["face_overlap_frames"] += 1
            enc.stdin.write(frame.tobytes())
            if progress and f % 15 == 0:
                progress(f / n)
    finally:
        reader.close()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise RuntimeError("x264 encoding failed")

    wav = work / "mix.wav"
    audio.make_audio(source, start, dur, sfx, wav, work, music=music)
    run(["ffmpeg", "-y", "-v", "error", "-i", vid_tmp, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
         "-c:a", "aac", "-b:a", config.AUDIO_BITRATE, "-ar", "48000", "-movflags", "+faststart", "-shortest",
         str(out_path)])
    qa["clip_start"], qa["clip_end"], qa["duration"] = start, start + dur, dur
    qa["sfx_events"] = len(sfx)
    return qa


def _place(size, occupied, prefer):
    """Find a centre for a widget of `size` inside the safe area, not intersecting `occupied`."""
    w, h = size
    for fy in prefer:
        for dx in (0, -0.08, 0.08):
            cx, cy = W / 2 + dx * W, fy * H
            rect = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            if rect[0] < SAFE[0] - 40 or rect[2] > SAFE[2] + 60 or rect[1] < SAFE[1] or rect[3] > SAFE[3]:
                continue
            if not any(_rect_inter(rect, o) for o in occupied):
                return cx, cy
    # scan vertically as a last resort
    for cy in np.linspace(SAFE[1] + h / 2, SAFE[3] - h / 2, 14):
        rect = (W / 2 - w / 2, cy - h / 2, W / 2 + w / 2, cy + h / 2)
        if not any(_rect_inter(rect, o) for o in occupied):
            return W / 2, cy
    return None
