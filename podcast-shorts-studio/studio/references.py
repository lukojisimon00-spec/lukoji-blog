"""Analysis of the 3-4 editing references (videos or images) -> art-direction profile.

Measured objectively (no guessing):
  * shot list (cuts, average shot length, rhythm), transition type at each cut;
  * camera movement & zoom (optical flow: translation and radial/zoom component);
  * share of shots with faces vs. illustration/B-roll shots;
  * colour palette (k-means), brightness, saturation, contrast;
  * on-screen text/subtitles via Tesseract OCR: vertical position, size, words per screen,
    upper-case ratio, text colours;
  * keyframes + contact sheet per reference.
If ANTHROPIC_API_KEY is set, Claude also looks at the contact sheets and describes what can't
be measured (illustration style, characters, charts, animation types, typography family).
"""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

from . import llm
from .utils import media_info
from .vision import FaceDetector, detect_cuts, iter_frames

log = logging.getLogger("studio.references")
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


# --------------------------------------------------------------------------- measures
def palette(pixels_bgr: np.ndarray, k: int = 6) -> list[dict]:
    px = pixels_bgr.reshape(-1, 3).astype(np.float32)
    if len(px) > 60000:
        px = px[np.random.default_rng(0).choice(len(px), 60000, replace=False)]
    lab = cv2.cvtColor(px.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    _, labels, centers = cv2.kmeans(lab, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 3,
                                    cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k) / len(labels)
    bgr = cv2.cvtColor(centers.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR).reshape(-1, 3)
    out = []
    for c, share in sorted(zip(bgr, counts), key=lambda x: -x[1]):
        hsv = cv2.cvtColor(np.uint8([[c]]), cv2.COLOR_BGR2HSV)[0, 0]
        out.append({"hex": "#%02x%02x%02x" % (c[2], c[1], c[0]), "share": round(float(share), 3),
                    "sat": int(hsv[1]), "val": int(hsv[2])})
    return out


def ocr_text(img_bgr: np.ndarray) -> list[dict]:
    """Word boxes from Tesseract (if installed). Coordinates normalised."""
    if not shutil.which("tesseract"):
        return []
    h, w = img_bgr.shape[:2]
    scale = 1280 / max(h, w)
    small = cv2.resize(img_bgr, (int(w * scale), int(h * scale))) if scale < 1 else img_bgr
    ok, png = cv2.imencode(".png", small)
    res = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11", "tsv"], input=png.tobytes(),
                         capture_output=True)
    words = []
    sh, sw = small.shape[:2]
    for line in res.stdout.decode("utf-8", "ignore").splitlines()[1:]:
        p = line.split("\t")
        if len(p) < 12 or not p[11].strip():
            continue
        try:
            conf = float(p[10])
        except ValueError:
            continue
        txt = p[11].strip()
        if conf < 65 or len(txt) < 2 or not any(ch.isalpha() for ch in txt):
            continue
        x, y, bw, bh = map(int, p[6:10])
        box = small[y:y + bh, x:x + bw]
        col = np.median(box.reshape(-1, 3), axis=0) if box.size else np.array([255, 255, 255])
        # text colour: brightest third of the box pixels (letters are usually lighter than strokes)
        if box.size:
            flat = box.reshape(-1, 3)
            lum = flat.mean(1)
            col = np.median(flat[lum >= np.percentile(lum, 70)], axis=0)
        words.append({"text": txt, "x": x / sw, "y": y / sh, "w": bw / sw, "h": bh / sh, "conf": conf,
                      "color": "#%02x%02x%02x" % (int(col[2]), int(col[1]), int(col[0]))})
    return words


def flow_stats(prev_gray, gray) -> tuple[float, float]:
    flow = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    h, w = gray.shape
    yy, xx = np.mgrid[0:h, 0:w]
    rx, ry = xx - w / 2, yy - h / 2
    rn = np.sqrt(rx ** 2 + ry ** 2) + 1e-6
    radial = (flow[..., 0] * rx + flow[..., 1] * ry) / rn
    mag = np.sqrt((flow ** 2).sum(-1))
    return float(mag.mean() / w), float(radial.mean() / w)


# --------------------------------------------------------------------------- per reference
def analyze_reference(path: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() in IMG_EXT:
        return analyze_image(path, out_dir)
    info = media_info(path)
    if "width" not in info:
        raise RuntimeError(f"{path.name}: fichier illisible")
    dur = min(info["duration"], 180.0)
    fps = info["fps"]
    cuts = detect_cuts(str(path), 0, dur, fps)
    bounds = [0.0] + cuts + [dur]
    shots = [{"t0": round(bounds[i], 2), "t1": round(bounds[i + 1], 2)} for i in range(len(bounds) - 1)]
    det = FaceDetector()
    samples, pix = [], []
    prev = None
    for i, fr in iter_frames(str(path), 0, dur, 4, 480):
        t = i / 4
        gray = cv2.cvtColor(cv2.resize(fr, (160, int(160 * fr.shape[0] / fr.shape[1]))), cv2.COLOR_BGR2GRAY)
        mot, zoom = flow_stats(prev, gray) if prev is not None and not any(abs(t - c) < 0.3 for c in cuts) else (None, None)
        prev = gray
        hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
        faces = det(fr)
        samples.append({"t": t, "motion": mot, "zoom": zoom, "faces": len(faces),
                        "face_area": max([f[2] * f[3] for f in faces], default=0) / (fr.shape[0] * fr.shape[1]),
                        "bright": float(hsv[..., 2].mean()), "sat": float(hsv[..., 1].mean())})
        if i % 2 == 0:
            pix.append(fr[::6, ::6])
    # OCR at ~1 fps (max 40 frames) on full-res frames
    ocr = []
    step = max(1.0, dur / 40)
    for i, fr in iter_frames(str(path), 0, dur, 1 / step, 1080):
        ocr.append({"t": i * step, "words": ocr_text(fr)})
    # per shot stats + keyframes
    for k, sh in enumerate(shots):
        ss = [s for s in samples if sh["t0"] <= s["t"] < sh["t1"]]
        sh["duration"] = round(sh["t1"] - sh["t0"], 2)
        sh["faces"] = round(float(np.mean([s["faces"] > 0 for s in ss])) if ss else 0, 2)
        mv = [s["motion"] for s in ss if s["motion"] is not None]
        zm = [s["zoom"] for s in ss if s["zoom"] is not None]
        sh["motion"] = round(float(np.mean(mv)) if mv else 0, 4)
        sh["zoom"] = round(float(np.mean(zm)) if zm else 0, 4)
        sh["text"] = int(np.mean([len(o["words"]) for o in ocr if sh["t0"] <= o["t"] < sh["t1"]] or [0]))
    # transitions: motion spike around cuts -> whip/zoom transition, else hard cut
    trans = []
    for c in cuts:
        around = [s["motion"] for s in samples if s["motion"] is not None and abs(s["t"] - c) < 0.6]
        base = np.median([s["motion"] for s in samples if s["motion"] is not None] or [0])
        trans.append("dynamique" if around and max(around) > 3 * base + 0.004 else "cut")
    keyframes = _keyframes(path, shots, out_dir)
    sheet = _contact_sheet(keyframes, out_dir / "contact_sheet.jpg")
    caps = _caption_stats(ocr)
    mot = [s["motion"] for s in samples if s["motion"] is not None]
    zooms = [s["zoom"] for s in samples if s["zoom"] is not None]
    ref = {
        "name": path.name, "kind": "video", "duration": round(info["duration"], 2),
        "width": info["width"], "height": info["height"], "fps": round(fps, 3),
        "vertical": info["height"] > info["width"],
        "shots": shots, "n_shots": len(shots),
        "avg_shot_sec": round(dur / max(1, len(shots)), 2),
        "cuts_per_min": round(len(cuts) / max(dur, 1) * 60, 1),
        "transitions": {"cut": trans.count("cut"), "dynamique": trans.count("dynamique")},
        "camera_motion": round(float(np.mean(mot)) if mot else 0, 4),
        "zoom_in_ratio": round(float(np.mean([z > 0.0015 for z in zooms])) if zooms else 0, 3),
        "face_shot_ratio": round(float(np.mean([s["faces"] >= 0.5 for s in shots])), 2),
        "broll_ratio": round(float(np.mean([s["faces"] < 0.5 for s in shots])), 2),
        "palette": palette(np.concatenate([p.reshape(-1, 3) for p in pix])) if pix else [],
        "brightness": round(float(np.mean([s["bright"] for s in samples])), 1),
        "saturation": round(float(np.mean([s["sat"] for s in samples])), 1),
        "captions": caps, "keyframes": [str(k) for k in keyframes], "contact_sheet": str(sheet) if sheet else None,
    }
    return ref


def analyze_image(path: Path, out_dir: Path) -> dict:
    img = cv2.imread(str(path))
    if img is None:
        raise RuntimeError(f"{path.name}: image illisible")
    words = ocr_text(img)
    kf = out_dir / "keyframe_000.jpg"
    cv2.imwrite(str(kf), img)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return {"name": path.name, "kind": "image", "width": img.shape[1], "height": img.shape[0],
            "vertical": img.shape[0] > img.shape[1], "palette": palette(img[::4, ::4]),
            "brightness": round(float(hsv[..., 2].mean()), 1), "saturation": round(float(hsv[..., 1].mean()), 1),
            "captions": _caption_stats([{"t": 0, "words": words}]), "keyframes": [str(kf)], "contact_sheet": str(kf),
            "face_shot_ratio": 1.0 if FaceDetector()(img) else 0.0}


def _caption_stats(ocr) -> dict:
    allw = [w for o in ocr for w in o["words"]]
    if not allw:
        return {"detected": False}
    frames_with = [o for o in ocr if o["words"]]
    letters = "".join(w["text"] for w in allw if w["text"].isalpha())
    up = sum(ch.isupper() for ch in letters) / max(1, len(letters))
    cols = [w["color"] for w in allw]
    return {
        "detected": True,
        "frames_with_text_ratio": round(len(frames_with) / max(1, len(ocr)), 2),
        "y_center": round(float(np.median([w["y"] + w["h"] / 2 for w in allw])), 3),
        "text_height": round(float(np.median([w["h"] for w in allw])), 4),
        "words_per_screen": round(float(np.median([len(o["words"]) for o in frames_with])), 1),
        "uppercase_ratio": round(up, 2),
        "colors": sorted(set(cols), key=cols.count, reverse=True)[:4],
        "sample_text": " | ".join(" ".join(w["text"] for w in o["words"][:8]) for o in frames_with[:5]),
    }


def _keyframes(path: Path, shots, out_dir: Path, max_n: int = 12) -> list[Path]:
    picks = shots if len(shots) <= max_n else [shots[int(i)] for i in np.linspace(0, len(shots) - 1, max_n)]
    out = []
    for k, sh in enumerate(picks):
        t = (sh["t0"] + sh["t1"]) / 2
        p = out_dir / f"keyframe_{k:03d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=-2:480", str(p)], check=False)
        if p.exists():
            out.append(p)
    return out


def _contact_sheet(frames: list[Path], dest: Path) -> Path | None:
    imgs = [cv2.imread(str(f)) for f in frames]
    imgs = [cv2.resize(i, (int(i.shape[1] * 320 / i.shape[0]), 320)) for i in imgs if i is not None]
    if not imgs:
        return None
    cols = 6
    w = max(i.shape[1] for i in imgs)
    rows = (len(imgs) + cols - 1) // cols
    sheet = np.full((rows * 330, cols * (w + 10), 3), 20, np.uint8)
    for k, im in enumerate(imgs):
        r, c = divmod(k, cols)
        sheet[r * 330: r * 330 + 320, c * (w + 10): c * (w + 10) + im.shape[1]] = im
    cv2.imwrite(str(dest), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return dest


# --------------------------------------------------------------------------- aggregate
LLM_REF_SYSTEM = """Tu es directeur artistique spécialisé en motion design pour YouTube Shorts. On te montre les \
planches-contact (une image par plan) de références de montage, avec des mesures objectives. Décris précisément ce \
qui ne peut pas être mesuré : style graphique, typographie (famille, graisse, casse, contour, ombre), style des \
sous-titres, illustrations 2D/3D, personnages animés, graphiques/interfaces, icônes, emojis, manière dont les \
visuels racontent le propos, rythme. Base-toi uniquement sur ce que tu vois : si un élément n'est pas visible, \
dis-le. Ne copie pas : extrais des principes réutilisables."""

LLM_REF_SCHEMA = {
    "type": "object",
    "properties": {
        "per_reference": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string"}, "description": {"type": "string"}}}},
        "principles": {"type": "array", "items": {"type": "string"},
                       "description": "Principes de montage à appliquer au projet"},
        "caption_style": {"type": "string", "enum": ["karaoke_highlight", "word_pop", "line_static", "box_highlight"]},
        "font_weight": {"type": "string", "enum": ["black", "bold"]},
        "uppercase": {"type": "boolean"},
        "graphic_style": {"type": "string", "enum": ["flat_2d", "glass_ui", "bold_sticker", "minimal"]},
        "uses_illustrations": {"type": "boolean"},
        "uses_charts": {"type": "boolean"},
        "uses_emojis": {"type": "boolean"},
        "accent_color": {"type": "string", "description": "#rrggbb dominant accent seen in text/graphics"},
    },
    "required": ["principles", "caption_style", "graphic_style"],
}


def build_style(refs: list[dict], instructions: str = "") -> dict:
    """Merge reference measures into the parameters the renderer uses."""
    vids = [r for r in refs if r.get("kind") == "video"]
    caps = [r["captions"] for r in refs if r.get("captions", {}).get("detected")]

    # palette: accent = most saturated, reasonably bright colour among references (+ caption colours)
    cand = []
    for r in refs:
        for p in r.get("palette", []):
            if p["share"] >= 0.02:
                cand.append((p["sat"] * (p["val"] / 255) * (0.5 + p["share"]), p["hex"]))
    for c in caps:
        for col in c.get("colors", [])[1:3]:
            h = col.lstrip("#")
            b, g, r_ = int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)
            hsv = cv2.cvtColor(np.uint8([[[b, g, r_]]]), cv2.COLOR_BGR2HSV)[0, 0]
            if hsv[1] > 90 and hsv[2] > 120:
                cand.append((int(hsv[1]) * int(hsv[2]) / 255 * 1.5, col))
    cand.sort(reverse=True)
    accent = cand[0][1] if cand and cand[0][0] > 60 else "#ffd400"
    accent2 = next((c for s, c in cand[1:] if _hue_dist(c, accent) > 40 and s > 40), "#00e0ff")

    avg_shot = float(np.median([r["avg_shot_sec"] for r in vids])) if vids else 3.0
    zoom_ratio = float(np.mean([r["zoom_in_ratio"] for r in vids])) if vids else 0.2
    motion = float(np.mean([r["camera_motion"] for r in vids])) if vids else 0.003
    broll = float(np.mean([r.get("broll_ratio", 0) for r in vids])) if vids else 0.2
    dyn = sum(r["transitions"]["dynamique"] for r in vids)
    tot = sum(r["transitions"]["cut"] + r["transitions"]["dynamique"] for r in vids)
    y_center = float(np.median([c["y_center"] for c in caps])) if caps else 0.7
    wps = float(np.median([c["words_per_screen"] for c in caps])) if caps else 3
    upper = float(np.median([c["uppercase_ratio"] for c in caps])) if caps else 0.5
    th = float(np.median([c["text_height"] for c in caps])) if caps else 0.035

    style = {
        "palette": {"accent": accent, "accent2": accent2, "text": "#ffffff", "stroke": "#000000",
                    "panel": "#101114"},
        "captions": {
            "y": round(min(0.82, max(0.55, y_center)), 3),
            "words_per_chunk": int(min(5, max(1, round(wps)))),
            "uppercase": upper > 0.6,
            "size": round(min(0.06, max(0.035, th * 1.15)), 4),
            "style": "karaoke_highlight", "weight": "black",
        },
        "pace": {
            "avg_shot_sec": round(avg_shot, 2),
            # how often we re-frame (punch-in / out) on a static podcast shot
            "reframe_every_sec": round(min(6.0, max(1.8, avg_shot * 1.2)), 2),
            "zoom_strength": round(0.06 + min(0.1, zoom_ratio * 0.2 + motion * 8), 3),
            "push_in": zoom_ratio > 0.15,
        },
        "transitions": "dynamique" if tot and dyn / tot > 0.25 else "cut",
        "graphics_density": "high" if broll > 0.45 else "medium" if broll > 0.15 else "low",
        "graphic_style": "flat_2d", "uses_illustrations": broll > 0.3, "uses_charts": True,
        "principles": [], "llm": None,
    }
    style["principles"] = _rule_principles(style, vids, caps)

    if llm.available() and refs:
        try:
            content = []
            for r in refs:
                if r.get("contact_sheet"):
                    content.append({"type": "text", "text": f"Référence « {r['name']} » — mesures : " + _summary_line(r)})
                    content.append(llm.image_block(Path(r["contact_sheet"])))
            if instructions:
                content.append({"type": "text", "text": "Instructions de l'utilisateur : " + instructions})
            out = llm.call_tool(LLM_REF_SYSTEM, content, "submit_art_direction", LLM_REF_SCHEMA, 4000)
            style["llm"] = out
            style["principles"] = out.get("principles", []) + style["principles"]
            style["captions"]["style"] = out.get("caption_style", style["captions"]["style"])
            style["captions"]["weight"] = out.get("font_weight", "black")
            if "uppercase" in out:
                style["captions"]["uppercase"] = bool(out["uppercase"])
            style["graphic_style"] = out.get("graphic_style", style["graphic_style"])
            style["uses_illustrations"] = out.get("uses_illustrations", style["uses_illustrations"])
            if str(out.get("accent_color", "")).startswith("#") and len(out["accent_color"]) == 7:
                style["palette"]["accent"] = out["accent_color"]
        except Exception as e:
            log.exception("LLM reference description failed")
            style["principles"].append(f"(Description IA indisponible : {e})")
    return style


def _summary_line(r):
    if r["kind"] == "image":
        return f"image, palette {[p['hex'] for p in r['palette'][:4]]}, texte {r['captions']}"
    return (f"{r['duration']}s, {r['n_shots']} plans (moy. {r['avg_shot_sec']}s, {r['cuts_per_min']} coupes/min), "
            f"transitions {r['transitions']}, mouvement caméra {r['camera_motion']}, zoom-in {r['zoom_in_ratio']}, "
            f"plans visage {r['face_shot_ratio']}, palette {[p['hex'] for p in r['palette'][:4]]}, "
            f"sous-titres {r['captions']}")


def _rule_principles(style, vids, caps):
    p = []
    if vids:
        p.append(f"Rythme : un plan dure en moyenne {style['pace']['avg_shot_sec']} s dans les références "
                 f"→ recadrage/punch-in toutes les ~{style['pace']['reframe_every_sec']} s sur les plans fixes.")
        p.append("Transitions : " + ("majoritairement dynamiques (mouvement fort autour des coupes) → zooms/whips."
                                     if style["transitions"] == "dynamique" else "coupes franches majoritaires."))
        p.append(f"Plans sans visage (illustrations/B-roll) : {int(np.mean([r['broll_ratio'] for r in vids]) * 100)} % "
                 f"→ densité graphique « {style['graphics_density']} ».")
    if caps:
        c = style["captions"]
        p.append(f"Sous-titres : centrés vers {int(c['y'] * 100)} % de la hauteur, ~{c['words_per_chunk']} mots à "
                 f"l'écran, {'majuscules' if c['uppercase'] else 'casse normale'}.")
    else:
        p.append("Aucun texte détecté par OCR dans les références : style de sous-titres par défaut (karaoké).")
    p.append(f"Couleur d'accent extraite : {style['palette']['accent']} (secondaire {style['palette']['accent2']}).")
    return p


def _hue_dist(a, b):
    def hue(hx):
        h = hx.lstrip("#")
        return int(cv2.cvtColor(np.uint8([[[int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)]]]),
                                cv2.COLOR_BGR2HSV)[0, 0, 0]) * 2
    d = abs(int(hue(a)) - int(hue(b)))
    return min(d, 360 - d)
