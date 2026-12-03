"""Central configuration. Every value can be overridden with an environment variable."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = Path(os.environ.get("STUDIO_PROJECTS_DIR", ROOT / "projects"))
CACHE_DIR = Path(os.environ.get("STUDIO_CACHE_DIR", Path.home() / ".cache" / "studio"))

# --- Transcription -------------------------------------------------------
WHISPER_MODEL = os.environ.get("STUDIO_WHISPER_MODEL", "small")  # small | medium | large-v3
WHISPER_DEVICE = os.environ.get("STUDIO_WHISPER_DEVICE", "auto")  # auto | cpu | cuda
WHISPER_COMPUTE = os.environ.get("STUDIO_WHISPER_COMPUTE", "int8")

# --- LLM (optional, strongly recommended for topic selection) --------------
ANTHROPIC_MODEL = os.environ.get("STUDIO_LLM_MODEL", "claude-sonnet-5-5")
LLM_ENABLED = bool(os.environ.get("ANTHROPIC_API_KEY")) and os.environ.get("STUDIO_DISABLE_LLM") != "1"

# --- Short constraints ----------------------------------------------------
MIN_SHORT_SEC = float(os.environ.get("STUDIO_MIN_SEC", 20))
TARGET_SHORT_SEC = float(os.environ.get("STUDIO_TARGET_SEC", 50))
MAX_SHORT_SEC = float(os.environ.get("STUDIO_MAX_SEC", 90))
NUM_SHORTS = 3

# --- Output ---------------------------------------------------------------
OUT_W, OUT_H = 1080, 1920
X264_CRF = int(os.environ.get("STUDIO_CRF", 18))
X264_PRESET = os.environ.get("STUDIO_PRESET", "medium")
AUDIO_BITRATE = "192k"
TARGET_LUFS = -14.0

# --- Vision ---------------------------------------------------------------
VISION_FPS = float(os.environ.get("STUDIO_VISION_FPS", 6))  # face analysis sampling rate

FONT_CANDIDATES = {
    "black": [
        "/usr/share/fonts/opentype/inter/Inter-Black.otf",
        "/usr/share/fonts/truetype/inter/Inter-Black.ttf",
        str(CACHE_DIR / "fonts" / "Inter-Black.otf"),
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
        "C:/Windows/Fonts/ariblk.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "bold": [
        "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
        "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
        str(CACHE_DIR / "fonts" / "Inter-Bold.otf"),
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "regular": [
        "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
        "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
        str(CACHE_DIR / "fonts" / "Inter-Regular.otf"),
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
}
