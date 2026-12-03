from __future__ import annotations

import json
import logging
import subprocess
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

log = logging.getLogger("studio")


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    log.debug("run: %s", " ".join(map(str, cmd)))
    res = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(map(str, cmd))}\n{res.stderr[-3000:]}")
    return res


def ffprobe(path: str | Path) -> dict:
    res = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path])
    return json.loads(res.stdout)


def media_info(path: str | Path) -> dict:
    """Small normalised summary of a media file."""
    p = ffprobe(path)
    v = next((s for s in p["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
    info: dict[str, Any] = {"duration": float(p["format"].get("duration", 0) or 0), "has_audio": a is not None}
    if v:
        fr = Fraction(v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1")
        if fr == 0:
            fr = Fraction(v.get("r_frame_rate", "30/1"))
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(sd["rotation"])
        w, h = int(v["width"]), int(v["height"])
        if abs(rot) in (90, 270):
            w, h = h, w
        info.update(width=w, height=h, fps=float(fr), fps_frac=f"{fr.numerator}/{fr.denominator}",
                    vcodec=v.get("codec_name"), nb_frames=int(v.get("nb_frames", 0) or 0))
    if a:
        info.update(acodec=a.get("codec_name"), sample_rate=int(a.get("sample_rate", 0) or 0),
                    channels=int(a.get("channels", 0) or 0))
    return info


def read_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def fmt_ts(sec: float) -> str:
    sec = max(0.0, sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}" if h else f"{int(m):02d}:{s:06.3f}"


class Timer:
    def __init__(self, label: str):
        self.label = label

    def __enter__(self):
        self.t = time.time()
        return self

    def __exit__(self, *a):
        log.info("%s: %.1fs", self.label, time.time() - self.t)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v
