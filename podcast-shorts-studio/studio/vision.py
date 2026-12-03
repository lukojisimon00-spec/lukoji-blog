"""Face detection, tracking, active-speaker detection, camera-cut detection and 9:16 framing plan.

Only the selected clip ranges are analysed (not the whole podcast) to keep it fast.
  * camera cuts: frame-accurate, on tiny frames at the source frame rate;
  * faces: OpenCV YuNet (robust to small faces) -> MediaPipe BlazeFace -> Haar cascade fallbacks;
  * speaking activity: lip opening variance from MediaPipe Face Landmarker;
  * framing: per shot, choose `single` (follow one face / a pair that fits), `split`
    (two speakers stacked) or `wide` (whole frame on blurred background) when cropping would
    cut faces or detection is unreliable.
"""
from __future__ import annotations

import logging
import subprocess

import cv2
import numpy as np

from . import assets, config
from .utils import clamp

log = logging.getLogger("studio.vision")


# --------------------------------------------------------------------------- frame readers
def iter_frames(path: str, start: float, dur: float, fps: float | None, width: int):
    """Yield (t_rel, BGR frame) resized to `width` from ffmpeg. fps None = native rate."""
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True)
    sw, sh = map(int, probe.stdout.strip().split(",")[:2])
    h = int(round(sh * width / sw / 2) * 2)
    vf = f"scale={width}:{h}" + (f",fps={fps}" if fps else "")
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-i", path, "-t", f"{dur:.3f}", "-vf", vf,
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = width * h * 3
    i = 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield i, np.frombuffer(buf, np.uint8).reshape(h, width, 3)
            i += 1
    finally:
        p.stdout.close()
        p.wait()


def detect_cuts(path: str, start: float, dur: float, fps: float) -> list[float]:
    """Hard camera cuts (relative seconds), frame accurate."""
    prev_hist, prev_small = None, None
    scores = []
    for i, fr in iter_frames(path, start, dur, None, 160):
        hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        small = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev_hist is not None:
            hd = 1 - cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
            pd = float(np.mean(np.abs(small - prev_small))) / 255
            scores.append((i, hd, pd))
        prev_hist, prev_small = hist, small
    cuts = []
    if not scores:
        return cuts
    pds = np.array([s[2] for s in scores])
    last = -10
    for k, (i, hd, pd) in enumerate(scores):
        # a cut is an isolated spike of frame difference (robust to same-colour sets / camera angles)
        local = np.concatenate([pds[max(0, k - 6):k], pds[k + 1:k + 7]])
        base = float(np.median(local)) if len(local) else 0.0
        spike = pd > 0.06 and pd > 4 * base + 0.02
        if spike or hd > 0.6:
            t = i / fps
            if t - last > 0.4:
                cuts.append(round(t, 3))
                last = t
    return cuts


# --------------------------------------------------------------------------- face detection
class FaceDetector:
    def __init__(self):
        self.kind = None
        p = assets.asset("yunet.onnx")
        if p is not None:
            try:
                self.det = cv2.FaceDetectorYN.create(str(p), "", (320, 320), 0.6, 0.3, 50)
                self.kind = "yunet"
            except Exception as e:
                log.warning("YuNet unavailable: %s", e)
        if self.kind is None:
            p = assets.asset("blaze_face_short_range.tflite")
            if p is not None:
                import mediapipe as mp
                from mediapipe.tasks.python import vision as mpv
                from mediapipe.tasks.python.core.base_options import BaseOptions

                self.mp = mp
                self.det = mpv.FaceDetector.create_from_options(
                    mpv.FaceDetectorOptions(base_options=BaseOptions(model_asset_path=str(p)), min_detection_confidence=0.5))
                self.kind = "mediapipe"
        if self.kind is None:
            self.det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            self.kind = "haar"
        log.info("face detector: %s", self.kind)

    def __call__(self, img) -> list[tuple[float, float, float, float, float]]:
        h, w = img.shape[:2]
        out = []
        if self.kind == "yunet":
            self.det.setInputSize((w, h))
            _, faces = self.det.detect(img)
            for f in faces if faces is not None else []:
                out.append((float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[-1])))
        elif self.kind == "mediapipe":
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            res = self.det.detect(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb))
            for d in res.detections:
                b = d.bounding_box
                out.append((b.origin_x, b.origin_y, b.width, b.height, d.categories[0].score))
        else:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            for (x, y, fw, fh) in self.det.detectMultiScale(gray, 1.1, 6, minSize=(24, 24)):
                out.append((float(x), float(y), float(fw), float(fh), 0.7))
        return [o for o in out if o[2] > 12 and o[3] > 12]


class MouthMeter:
    """Lip opening (normalised by face height) with MediaPipe Face Landmarker, on a face crop."""

    def __init__(self):
        self.ok = False
        p = assets.asset("face_landmarker.task")
        if p is None:
            return
        try:
            import mediapipe as mp
            from mediapipe.tasks.python import vision as mpv
            from mediapipe.tasks.python.core.base_options import BaseOptions

            self.mp = mp
            self.lm = mpv.FaceLandmarker.create_from_options(mpv.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(p)), num_faces=1))
            self.ok = True
        except Exception as e:
            log.warning("face landmarker unavailable: %s", e)

    def close(self):
        if self.ok:
            self.lm.close()
            self.ok = False

    def __call__(self, img, box) -> float | None:
        if not self.ok:
            return None
        x, y, w, h = box
        m = 0.35
        x0, y0 = int(max(0, x - m * w)), int(max(0, y - m * h))
        x1, y1 = int(min(img.shape[1], x + w * (1 + m))), int(min(img.shape[0], y + h * (1 + m)))
        crop = img[y0:y1, x0:x1]
        if crop.size == 0 or crop.shape[0] < 20:
            return None
        crop = cv2.resize(crop, (256, int(256 * crop.shape[0] / crop.shape[1])))
        res = self.lm.detect(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                                           data=cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)))
        if not res.face_landmarks:
            return None
        L = res.face_landmarks[0]
        face_h = abs(L[152].y - L[10].y) + 1e-6
        return abs(L[14].y - L[13].y) / face_h


# --------------------------------------------------------------------------- analysis
def analyze_clip(video: str, start: float, end: float, src_fps: float, words: list[dict]) -> dict:
    dur = end - start
    cuts = detect_cuts(video, start, dur, src_fps)
    det, mouth = FaceDetector(), MouthMeter()
    work_w = 960
    samples = []
    frame_shape = None
    for i, fr in iter_frames(video, start, dur, config.VISION_FPS, work_w):
        frame_shape = fr.shape
        t = i / config.VISION_FPS
        faces = []
        for (x, y, w, h, sc) in det(fr):
            mo = mouth(fr, (x, y, w, h))
            faces.append({"x": x / fr.shape[1], "y": y / fr.shape[0], "w": w / fr.shape[1], "h": h / fr.shape[0],
                          "score": round(sc, 3), "mouth": None if mo is None else round(mo, 4)})
        # sharpness for thumbnail choice
        sharp = float(cv2.Laplacian(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
        samples.append({"t": round(t, 3), "faces": faces, "sharp": round(sharp, 1)})
    mouth_ok = mouth.ok
    mouth.close()  # release MediaPipe resources now (avoids noisy teardown at interpreter exit)
    shots = _build_shots(samples, cuts, dur)
    _track(samples, shots)
    _speaking(samples)
    spk_side = _map_speakers(samples, words, start)
    _choose_layouts(samples, shots, words, start, spk_side, frame_shape)
    return {"start": start, "end": end, "duration": dur, "cuts": cuts, "samples": samples, "shots": shots,
            "speaker_side": spk_side, "detector": det.kind, "mouth_meter": mouth_ok,
            "aspect": frame_shape[1] / frame_shape[0] if frame_shape else 16 / 9}


def _build_shots(samples, cuts, dur):
    bounds = [0.0] + [c for c in cuts if 0 < c < dur] + [dur]
    return [{"id": k, "t0": bounds[k], "t1": bounds[k + 1]} for k in range(len(bounds) - 1)]


def _shot_of(shots, t):
    for s in shots:
        if s["t0"] <= t < s["t1"]:
            return s["id"]
    return shots[-1]["id"]


def _track(samples, shots):
    """Greedy association of detections into tracks inside each shot."""
    next_id = 0
    for sh in shots:
        tracks = {}  # id -> last face
        for smp in samples:
            if not (sh["t0"] <= smp["t"] < sh["t1"]):
                continue
            used = set()
            for f in sorted(smp["faces"], key=lambda f: -f["w"]):
                cx, cy = f["x"] + f["w"] / 2, f["y"] + f["h"] / 2
                best, bd = None, 1e9
                for tid, g in tracks.items():
                    if tid in used:
                        continue
                    d = np.hypot(cx - g["x"] - g["w"] / 2, cy - g["y"] - g["h"] / 2)
                    if d < max(f["w"], g["w"]) * 0.9 and d < bd:
                        best, bd = tid, d
                if best is None:
                    best = next_id
                    next_id += 1
                tracks[best] = f
                f["track"] = best
                used.add(best)
        sh["n_samples"] = sum(1 for s in samples if sh["t0"] <= s["t"] < sh["t1"])
        counts = {}
        for s in samples:
            if sh["t0"] <= s["t"] < sh["t1"]:
                for f in s["faces"]:
                    counts[f["track"]] = counts.get(f["track"], 0) + 1
        # keep stable tracks (present in >= 35% of the shot samples) and big enough
        sh["tracks"] = [t for t, c in counts.items() if c >= max(1, 0.35 * sh["n_samples"])]


def _speaking(samples):
    """Speaking score per face = local std of lip opening over ~1 s window."""
    by_track = {}
    for k, s in enumerate(samples):
        for f in s["faces"]:
            by_track.setdefault(f.get("track"), []).append((k, f))
    win = max(2, int(config.VISION_FPS * 0.6))
    for tid, seq in by_track.items():
        vals = [f["mouth"] for _, f in seq]
        for j, (_, f) in enumerate(seq):
            w = [v for v in vals[max(0, j - win): j + win + 1] if v is not None]
            f["speak"] = round(float(np.std(w)) if len(w) >= 3 else 0.0, 4)


def _spk_at(words, t_abs):
    for w in words:
        if w["s"] - 0.1 <= t_abs <= w["e"] + 0.1:
            return w.get("spk")
        if w["s"] > t_abs + 1:
            break
    return None


def _map_speakers(samples, words, start):
    """Learn on which side of the frame each audio speaker sits (from lip activity)."""
    votes = {}
    widx = [w for w in words if w["e"] >= start - 1]
    for s in samples:
        fs = [f for f in s["faces"] if f.get("speak") is not None]
        if len(fs) < 2:
            continue
        spk = _spk_at(widx, start + s["t"])
        if spk is None:
            continue
        top = max(fs, key=lambda f: f["speak"])
        if top["speak"] <= 0.004:
            continue
        votes.setdefault(spk, []).append(top["x"] + top["w"] / 2)
    return {str(k): round(float(np.median(v)), 3) for k, v in votes.items() if len(v) >= 3}


def _choose_layouts(samples, shots, words, start, spk_side, frame_shape):
    aspect = frame_shape[1] / frame_shape[0] if frame_shape else 16 / 9
    crop_w = (9 / 16) / aspect  # width of a full-height 9:16 crop, as a fraction of source width
    widx = [w for w in words if w["e"] >= start - 1]
    for sh in shots:
        smp = [s for s in samples if sh["t0"] <= s["t"] < sh["t1"]]
        tracks = sh["tracks"]
        det_rate = np.mean([any(f.get("track") in tracks for f in s["faces"]) for s in smp]) if smp else 0
        sh["targets"] = []
        if not tracks or det_rate < 0.4:
            sh["layout"] = "wide"
            continue
        boxes = {}
        for t in tracks:
            fs = [f for s in smp for f in s["faces"] if f.get("track") == t]
            boxes[t] = {k: float(np.median([f[k] for f in fs])) for k in ("x", "y", "w", "h")}
        if len(tracks) == 1:
            sh["layout"] = "single"
        else:
            x0 = min(b["x"] - 0.4 * b["w"] for b in boxes.values())
            x1 = max(b["x"] + 1.4 * b["w"] for b in boxes.values())
            sh["layout"] = "group" if (x1 - x0) <= crop_w * 0.95 else "follow"
        sh["boxes"] = {str(k): v for k, v in boxes.items()}
        # per-sample framing target (normalised source coords of the region to keep centred)
        active_prev, hold_until = None, -1
        switches = 0
        for s in smp:
            fs = {f["track"]: f for f in s["faces"] if f.get("track") in tracks}
            if sh["layout"] in ("single", "group"):
                bx = [fs.get(t) or {**boxes[t]} for t in tracks]
                x0 = min(b["x"] for b in bx)
                x1 = max(b["x"] + b["w"] for b in bx)
                y0 = min(b["y"] for b in bx)
                y1 = max(b["y"] + b["h"] for b in bx)
                sh["targets"].append({"t": s["t"], "cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2,
                                      "fh": y1 - y0, "active": tracks[0] if len(tracks) == 1 else None})
                continue
            # follow the active speaker: lips first, else audio speaker side, with hysteresis
            spk = _spk_at(widx, start + s["t"])
            cand = None
            speaking = [f for f in fs.values() if f.get("speak", 0) > 0.004]
            if speaking:
                cand = max(speaking, key=lambda f: f["speak"])["track"]
            elif spk is not None and str(spk) in spk_side:
                sx = spk_side[str(spk)]
                cand = min(tracks, key=lambda t: abs(boxes[t]["x"] + boxes[t]["w"] / 2 - sx))
            if active_prev is None:
                active_prev = cand if cand is not None else max(tracks, key=lambda t: boxes[t]["w"])
                hold_until = s["t"] + 1.2
            elif cand is not None and cand != active_prev and s["t"] >= hold_until:
                active_prev = cand
                hold_until = s["t"] + 1.2
                switches += 1
            b = fs.get(active_prev) or boxes[active_prev]
            sh["targets"].append({"t": s["t"], "cx": b["x"] + b["w"] / 2, "cy": b["y"] + b["h"] / 2,
                                  "fh": b["h"], "active": active_prev})
        dur = sh["t1"] - sh["t0"]
        if sh["layout"] == "follow" and len(tracks) == 2 and switches / max(dur, 1) > 0.35:
            sh["layout"] = "split"  # rapid back-and-forth: show both speakers stacked
        if sh["layout"] == "split":
            order = sorted(tracks, key=lambda t: boxes[t]["x"])
            sh["split"] = [{"cx": boxes[t]["x"] + boxes[t]["w"] / 2, "cy": boxes[t]["y"] + boxes[t]["h"] / 2,
                            "fh": boxes[t]["h"], "track": t} for t in order]


# --------------------------------------------------------------------------- per-frame camera
def camera_track(analysis: dict, fps: float, n_frames: int, src_w: int, src_h: int) -> list[dict]:
    """Smoothed per-output-frame framing. Returns dicts: layout, cx, cy (source px), fh (px)."""
    shots = analysis["shots"]
    out = []
    state = None
    for fi in range(n_frames):
        t = fi / fps
        sh = shots[_shot_of(shots, t)]
        if sh["layout"] in ("wide",) or not sh.get("targets"):
            out.append({"layout": sh["layout"] if sh["layout"] != "single" else "wide", "shot": sh["id"]})
            state = None
            continue
        if sh["layout"] == "split":
            out.append({"layout": "split", "shot": sh["id"], "split": [
                {"cx": p["cx"] * src_w, "cy": p["cy"] * src_h, "fh": p["fh"] * src_h} for p in sh["split"]]})
            state = None
            continue
        tg = sh["targets"]
        # linear interpolation between samples
        j = max(0, min(len(tg) - 1, int(np.searchsorted([x["t"] for x in tg], t)) - 1))
        a, b = tg[j], tg[min(j + 1, len(tg) - 1)]
        r = 0 if b["t"] == a["t"] else clamp((t - a["t"]) / (b["t"] - a["t"]), 0, 1)
        cx = (a["cx"] + (b["cx"] - a["cx"]) * r) * src_w
        cy = (a["cy"] + (b["cy"] - a["cy"]) * r) * src_h
        fh = (a["fh"] + (b["fh"] - a["fh"]) * r) * src_h
        if state is None or state["shot"] != sh["id"]:
            state = {"shot": sh["id"], "cx": cx, "cy": cy, "fh": fh, "vx": 0.0, "active": a.get("active")}
        else:
            # speaker switch inside a shot -> quick but smooth pan; otherwise dead-zone + damping
            switch = a.get("active") != state.get("active")
            state["active"] = a.get("active")
            dead = 0.025 * src_w
            err = cx - state["cx"]
            if abs(err) > dead or switch:
                k = 0.25 if switch else 0.06
                state["cx"] += err * k
            state["cy"] += (cy - state["cy"]) * 0.05
            state["fh"] += (fh - state["fh"]) * 0.05
        out.append({"layout": "single", "shot": sh["id"], "cx": state["cx"], "cy": state["cy"], "fh": state["fh"]})
    return out
