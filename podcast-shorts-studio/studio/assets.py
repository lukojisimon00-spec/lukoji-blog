"""Downloads and caches free model/asset files on first use.

Everything here is free and open: YuNet (Apache-2.0, OpenCV Zoo), MediaPipe face
landmarker (Apache-2.0), Natural Earth (public domain), flag-icons (MIT).
"""
from __future__ import annotations

import logging
import urllib.request
from pathlib import Path

from .config import CACHE_DIR

log = logging.getLogger("studio.assets")

URLS = {
    "yunet.onnx": "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "face_landmarker.task": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
    "blaze_face_short_range.tflite": "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite",
    "world_110m.geojson": "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson",
}
FLAG_URL = "https://raw.githubusercontent.com/lipis/flag-icons/main/flags/4x3/{code}.svg"


def _download(url: str, dest: Path) -> Path | None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        log.info("downloading %s", url)
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
            f.write(r.read())
        tmp.replace(dest)
        return dest
    except Exception as e:  # network may be restricted: callers degrade gracefully
        log.warning("could not download %s: %s", url, e)
        return None


def asset(name: str) -> Path | None:
    p = CACHE_DIR / name
    if p.exists() and p.stat().st_size > 0:
        return p
    return _download(URLS[name], p)


def flag_png(iso2: str, width: int = 360) -> Path | None:
    """Return a PNG of the country's flag (rasterised from flag-icons SVG), or None."""
    iso2 = iso2.lower()
    png = CACHE_DIR / "flags" / f"{iso2}_{width}.png"
    if png.exists():
        return png
    svg = CACHE_DIR / "flags" / f"{iso2}.svg"
    if not svg.exists() and _download(FLAG_URL.format(code=iso2), svg) is None:
        return None
    try:
        import cairosvg

        cairosvg.svg2png(url=str(svg), write_to=str(png), output_width=width, output_height=int(width * 0.75))
        return png
    except Exception as e:
        log.warning("flag rasterisation failed (%s): %s", iso2, e)
        return None


def ensure_all() -> dict[str, bool]:
    return {k: asset(k) is not None for k in URLS}
