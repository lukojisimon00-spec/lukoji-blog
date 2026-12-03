"""Motion-design toolkit: sprites (text, icons, cards, maps) and animated widgets.

All graphics are generated procedurally (no stock assets, no licence issue). Sprites are
RGBA numpy arrays (premultiplied later at composite time); expensive drawings are cached so
per-frame work is mostly scaling and alpha blending.
"""
from __future__ import annotations

import json
import logging
import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import assets
from .config import FONT_CANDIDATES

log = logging.getLogger("studio.graphics")
SS = 3  # supersampling factor for anti-aliased vector drawing


# ------------------------------------------------------------------ easing
def ease_out_cubic(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3


def ease_out_back(x, s=1.7):
    x = min(1, max(0, x))
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def ease_out_expo(x):
    x = min(1, max(0, x))
    return 1 if x >= 1 else 1 - 2 ** (-10 * x)


def ease_in_out(x):
    x = min(1, max(0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def envelope(t, dur, tin=0.25, tout=0.25):
    """0->1 entrance progress, 1->0 exit progress."""
    return min(1.0, t / tin) if t < tin else max(0.0, (dur - t) / tout) if t > dur - tout else 1.0


# ------------------------------------------------------------------ colours / fonts
def hex2rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


@lru_cache(maxsize=64)
def font(weight: str, size: int):
    for p in FONT_CANDIDATES.get(weight, []) + FONT_CANDIDATES["bold"]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def to_np(img: Image.Image) -> np.ndarray:
    return np.array(img.convert("RGBA"))


def downsample(img: Image.Image) -> Image.Image:
    return img.resize((max(1, img.width // SS), max(1, img.height // SS)), Image.LANCZOS)


# ------------------------------------------------------------------ text
@lru_cache(maxsize=4096)
def text_sprite(text: str, size: int, weight: str = "black", fill: str = "#ffffff", stroke: str = "#000000",
                stroke_w: int = 0, shadow: int = 0, bg: str | None = None, pad: int = 0, radius: int = 0) -> np.ndarray:
    f = font(weight, size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke_w)
    w, h = r - l + 2 * pad + shadow * 2, b - t + 2 * pad + shadow * 2
    img = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if bg:
        d.rounded_rectangle([0, 0, w - 1 - shadow * 2, h - 1 - shadow * 2], radius=radius, fill=hex2rgb(bg) + (255,))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - l + shadow, pad - t + shadow * 1.6), text, font=f, fill=(0, 0, 0, 170),
                                stroke_width=stroke_w, stroke_fill=(0, 0, 0, 170))
        img = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(shadow * 0.8)), img)
        d = ImageDraw.Draw(img)
    d.text((pad - l, pad - t), text, font=f, fill=hex2rgb(fill) + (255,), stroke_width=stroke_w,
           stroke_fill=hex2rgb(stroke) + (255,))
    return to_np(img)


def wrap(text: str, size: int, weight: str, max_w: int) -> list[str]:
    f = font(weight, size)
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if f.getlength(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------ icons (vector, procedural)
@lru_cache(maxsize=256)
def icon(name: str, size: int, color: str = "#ffffff", color2: str = "#000000") -> np.ndarray:
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c, c2 = hex2rgb(color) + (255,), hex2rgb(color2) + (255,)
    u = S / 100
    lw = int(7 * u)

    def R(*v):
        return [x * u for x in v]

    if name == "money":
        d.rounded_rectangle(R(6, 24, 94, 76), radius=8 * u, fill=c)
        d.rounded_rectangle(R(12, 30, 88, 70), radius=5 * u, outline=c2, width=int(3 * u))
        d.ellipse(R(36, 36, 64, 64), outline=c2, width=int(4 * u))
        f = font("black", int(24 * u))
        d.text((50 * u, 50 * u), "$", font=f, fill=c2, anchor="mm")
    elif name == "warning":
        d.polygon(R(50, 6, 96, 90, 4, 90), fill=c)
        d.rounded_rectangle(R(45, 32, 55, 66), radius=4 * u, fill=c2)
        d.ellipse(R(44, 72, 56, 84), fill=c2)
    elif name in ("chart_up", "chart_down"):
        hs = [30, 52, 78] if name == "chart_up" else [78, 52, 30]
        for k, hh in enumerate(hs):
            d.rounded_rectangle(R(10 + k * 28, 92 - hh, 32 + k * 28, 92), radius=3 * u, fill=c)
        pts = R(8, 60, 40, 40, 58, 50, 90, 14) if name == "chart_up" else R(8, 14, 40, 34, 58, 26, 90, 62)
        d.line(pts, fill=c2, width=lw, joint="curve")
        ax, ay = pts[-2], pts[-1]
        if name == "chart_up":
            d.polygon([ax + 4 * u, ay - 4 * u, ax - 14 * u, ay - 2 * u, ax + 2 * u, ay + 14 * u], fill=c2)
        else:
            d.polygon([ax + 4 * u, ay + 4 * u, ax - 14 * u, ay + 2 * u, ax + 2 * u, ay - 14 * u], fill=c2)
    elif name == "building":
        d.rectangle(R(18, 14, 82, 94), fill=c)
        for r_ in range(4):
            for k in range(3):
                d.rectangle(R(26 + k * 19, 22 + r_ * 16, 36 + k * 19, 32 + r_ * 16), fill=c2)
        d.rectangle(R(42, 78, 58, 94), fill=c2)
    elif name == "people":
        for cx, sc in ((28, 0.8), (72, 0.8), (50, 1.0)):
            r = 12 * sc
            d.ellipse(R(cx - r, 34 - r * 1.2, cx + r, 34 + r * 0.8), fill=c, outline=c2, width=int(2 * u))
            d.pieslice(R(cx - 24 * sc, 52, cx + 24 * sc, 100 * sc + 4), 180, 360, fill=c, outline=c2,
                       width=int(2 * u))
    elif name == "person":
        d.ellipse(R(32, 8, 68, 44), fill=c)
        d.pieslice(R(14, 50, 86, 122), 180, 360, fill=c)
    elif name == "phone":
        d.rounded_rectangle(R(26, 4, 74, 96), radius=10 * u, fill=c)
        d.rounded_rectangle(R(31, 14, 69, 80), radius=3 * u, fill=c2)
        d.ellipse(R(45, 84, 55, 92), fill=c2)
    elif name == "graduation":
        d.polygon(R(50, 14, 96, 36, 50, 58, 4, 36), fill=c)
        d.rectangle(R(26, 44, 74, 72), fill=c)
        d.line(R(86, 40, 86, 74), fill=c, width=int(4 * u))
        d.ellipse(R(80, 70, 92, 82), fill=c)
    elif name == "idea":
        d.ellipse(R(20, 4, 80, 64), fill=c)
        d.rectangle(R(36, 58, 64, 78), fill=c)
        d.rounded_rectangle(R(34, 80, 66, 92), radius=4 * u, fill=c)
        d.line(R(50, 64, 50, 34), fill=c2, width=int(4 * u))
        d.line(R(40, 30, 50, 40, 60, 30), fill=c2, width=int(4 * u))
    elif name == "clock":
        d.ellipse(R(6, 6, 94, 94), fill=c)
        d.line(R(50, 50, 50, 22), fill=c2, width=lw)
        d.line(R(50, 50, 72, 62), fill=c2, width=lw)
        d.ellipse(R(45, 45, 55, 55), fill=c2)
    elif name == "heart":
        d.ellipse(R(8, 14, 54, 58), fill=c)
        d.ellipse(R(46, 14, 92, 58), fill=c)
        d.polygon(R(10, 44, 90, 44, 50, 92), fill=c)
    elif name == "rocket":
        d.polygon(R(50, 2, 70, 30, 70, 70, 30, 70, 30, 30), fill=c)
        d.ellipse(R(40, 26, 60, 46), fill=c2)
        d.polygon(R(30, 50, 14, 78, 30, 70), fill=c)
        d.polygon(R(70, 50, 86, 78, 70, 70), fill=c)
        d.polygon(R(38, 72, 62, 72, 50, 98), fill=(255, 140, 30, 255))
    elif name == "check":
        d.ellipse(R(4, 4, 96, 96), fill=c)
        d.line(R(26, 52, 44, 70, 76, 34), fill=c2, width=int(10 * u), joint="curve")
    elif name == "cross":
        d.ellipse(R(4, 4, 96, 96), fill=c)
        d.line(R(30, 30, 70, 70), fill=c2, width=int(10 * u))
        d.line(R(70, 30, 30, 70), fill=c2, width=int(10 * u))
    elif name == "globe":
        d.ellipse(R(6, 6, 94, 94), outline=c, width=lw)
        d.ellipse(R(30, 6, 70, 94), outline=c, width=int(5 * u))
        d.line(R(6, 50, 94, 50), fill=c, width=int(5 * u))
        d.line(R(14, 28, 86, 28), fill=c, width=int(4 * u))
        d.line(R(14, 72, 86, 72), fill=c, width=int(4 * u))
    elif name == "pin":
        d.ellipse(R(18, 2, 82, 66), fill=c)
        d.polygon(R(24, 48, 76, 48, 50, 98), fill=c)
        d.ellipse(R(36, 20, 64, 48), fill=c2)
    else:
        d.ellipse(R(10, 10, 90, 90), fill=c)
    return to_np(downsample(img))


# ------------------------------------------------------------------ cards
@lru_cache(maxsize=128)
def card(w: int, h: int, fill: str = "#101114", alpha: int = 235, radius: int = 36, border: str | None = None,
         border_w: int = 0, glow: str | None = None) -> np.ndarray:
    pad = 30 if glow else 0
    img = Image.new("RGBA", ((w + 2 * pad) * SS, (h + 2 * pad) * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    box = [pad * SS, pad * SS, (pad + w) * SS - 1, (pad + h) * SS - 1]
    if glow:
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle(box, radius=radius * SS, fill=hex2rgb(glow) + (150,))
        img = Image.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(14 * SS)))
        d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=radius * SS, fill=hex2rgb(fill) + (alpha,),
                        outline=hex2rgb(border) + (255,) if border else None, width=border_w * SS)
    return to_np(downsample(img))


def stack(sprites: list[np.ndarray], gap: int = 10, align: str = "center") -> np.ndarray:
    w = max(s.shape[1] for s in sprites)
    h = sum(s.shape[0] for s in sprites) + gap * (len(sprites) - 1)
    out = np.zeros((h, w, 4), np.uint8)
    y = 0
    for s in sprites:
        x = (w - s.shape[1]) // 2 if align == "center" else 0
        out[y:y + s.shape[0], x:x + s.shape[1]] = s
        y += s.shape[0] + gap
    return out


def over(base: np.ndarray, spr: np.ndarray, x: int, y: int) -> np.ndarray:
    """Alpha-composite RGBA sprite onto RGBA base (in place) at top-left x,y."""
    H, W = base.shape[:2]
    h, w = spr.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return base
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    b = base[y0:y1, x0:x1].astype(np.float32)
    a = s[..., 3:4] / 255
    ba = b[..., 3:4] / 255
    oa = a + ba * (1 - a)
    rgb = (s[..., :3] * a + b[..., :3] * ba * (1 - a)) / np.maximum(oa, 1e-6)
    base[y0:y1, x0:x1] = np.concatenate([rgb, oa * 255], -1).clip(0, 255).astype(np.uint8)
    return base


# ------------------------------------------------------------------ world map
_WORLD = None


def _world():
    global _WORLD
    if _WORLD is None:
        p = assets.asset("world_110m.geojson")
        _WORLD = json.loads(Path(p).read_text()) if p else {"features": []}
    return _WORLD


def _iso(feat):
    pr = feat["properties"]
    for k in ("ISO_A2_EH", "ISO_A2", "WB_A2"):
        v = pr.get(k)
        if v and v != "-99":
            return v.lower()
    return ""


@lru_cache(maxsize=32)
def map_sprite(iso2: str, w: int, h: int, accent: str, land: str = "#3a3f4b", sea: str = "#151821") -> np.ndarray | None:
    feats = _world()["features"]
    target = [f for f in feats if _iso(f) == iso2]
    if not target:
        return None

    def polys(f):
        g = f["geometry"]
        return g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]

    pts = np.concatenate([np.array(r[0]) for f in target for r in polys(f)])
    (x0, y0), (x1, y1) = pts.min(0), pts.max(0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    span = max(x1 - x0, (y1 - y0) * w / h, 30) * 2.2
    vx0, vx1 = cx - span / 2, cx + span / 2
    vspan = span * h / w
    vy0, vy1 = cy - vspan / 2, cy + vspan / 2
    S = SS
    img = Image.new("RGBA", (w * S, h * S), hex2rgb(sea) + (255,))
    d = ImageDraw.Draw(img)

    def proj(lon, lat):
        return ((lon - vx0) / (vx1 - vx0) * w * S, (vy1 - lat) / (vy1 - vy0) * h * S)

    for f in feats:
        hit = _iso(f) == iso2
        for poly in polys(f):
            ring = [proj(*p) for p in poly[0]]
            if len(ring) > 2:
                d.polygon(ring, fill=hex2rgb(accent if hit else land) + (255,),
                          outline=hex2rgb(sea) + (255,))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=28 * S, fill=255)
    img.putalpha(mask)
    out = to_np(downsample(img))
    px, py = proj(cx, cy)
    return out, (px / S, py / S)


@lru_cache(maxsize=32)
def flag_sprite(iso2: str, w: int) -> np.ndarray | None:
    p = assets.flag_png(iso2, 360)
    if p is None:
        return None
    img = Image.open(p).convert("RGBA").resize((w, int(w * 0.75)), Image.LANCZOS)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=max(6, w // 14), fill=255)
    img.putalpha(mask)
    return to_np(img)


# ------------------------------------------------------------------ widgets
class Widgets:
    """Each widget returns a list of layers (sprite, cx, cy, scale, alpha) for local time t."""

    def __init__(self, style: dict, W: int = 1080, H: int = 1920):
        self.st, self.W, self.H = style, W, H
        pal = style["palette"]
        self.accent, self.accent2, self.panel = pal["accent"], pal["accent2"], pal.get("panel", "#101114")
        self.good, self.bad = "#2ee59d", "#ff4d4d"

    def tone(self, t):
        return {"good": self.good, "bad": self.bad}.get(t, self.accent)

    # -- counter used by money / number / percent
    def _counter_text(self, cue, p):
        v = cue["value"] * ease_out_expo(p)
        if cue["type"] == "money":
            from .cues import _money
            if p >= 1:
                return cue["label"]
            v = round(v) if cue["value"] < 1e6 else v
            return _money(v, cue["currency"])
        from .cues import _fmt
        if p >= 1:
            return cue["label"].replace(" %", "%")
        s = _fmt(round(v, 1) if cue["value"] < 10 else round(v))
        return s + ("%" if cue["type"] == "percent" else (" " + cue.get("unit", "") if cue.get("unit") else ""))

    def render(self, cue: dict, t: float) -> tuple[list, tuple[int, int]]:
        """Return (layers relative to widget centre, widget size)."""
        dur = cue["t1"] - cue["t0"]
        e = envelope(t, dur, 0.3, 0.3)
        pop = ease_out_back(t / 0.35) if t < 0.35 else 1.0
        if t > dur - 0.3:
            pop = 0.85 + 0.15 * e
        fn = getattr(self, "_" + cue["type"], self._concept)
        layers, size = fn(cue, t, dur)
        return [(s, x, y, sc * pop, a * e) for (s, x, y, sc, a) in layers], size

    def _money(self, cue, t, dur):
        layers = []
        bill = icon("money", 170, self.good, "#0b3d26")
        for k, (dx, rot) in enumerate(((-150, -16), (150, 14), (0, -4))):
            p = ease_out_back((t - 0.1 * k) / 0.45)
            if p <= 0:
                continue
            m = cv2.getRotationMatrix2D((bill.shape[1] / 2, bill.shape[0] / 2), rot + 6 * math.sin(t * 3 + k), 1)
            spr = cv2.warpAffine(bill, m, (bill.shape[1], bill.shape[0]), flags=cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
            layers.append((spr, dx * p, -95 - 25 * math.sin(t * 2 + k) - 60 * (1 - p), 1.0, min(1, p)))
        txt = text_sprite(self._counter_text(cue, t / 0.9), 150, "black", self.accent, "#000000", 10, 6)
        layers.append((card(640, 200, self.panel, 225, 40, self.accent, 4), 0, 70, 1, 1))
        layers.append((txt, 0, 70, min(1.0, 560 / txt.shape[1]), 1))
        return layers, (680, 460)

    def _number(self, cue, t, dur):
        txt = text_sprite(self._counter_text(cue, t / 0.9), 130, "black", self.accent, "#000000", 10, 6)
        return [(card(700, 200, self.panel, 225, 40, self.accent, 4), 0, 0, 1, 1),
                (txt, 0, 0, min(1.0, 640 / txt.shape[1]), 1)], (720, 220)

    def _percent(self, cue, t, dur):
        size = 300
        ring = np.zeros((size, size, 4), np.uint8)
        p = ease_out_cubic(t / 1.0) * min(100, cue["value"]) / 100
        cv2.circle(ring, (size // 2, size // 2), 120, (255, 255, 255, 60), 26, cv2.LINE_AA)
        r, g, b = hex2rgb(self.accent)
        cv2.ellipse(ring, (size // 2, size // 2), (120, 120), -90, 0, 360 * p, (r, g, b, 255), 26, cv2.LINE_AA)
        txt = text_sprite(self._counter_text(cue, t / 1.0), 84, "black", "#ffffff", "#000000", 6, 0)
        return [(card(360, 360, self.panel, 225, 60), 0, 0, 1, 1), (ring, 0, 0, 1, 1),
                (txt, 0, 0, min(1, 210 / txt.shape[1]), 1)], (380, 380)

    def _year(self, cue, t, dur):
        year = cue["value"]
        p = ease_out_expo(t / 1.1)
        shown = int(round(year - 12 * (1 - p)))
        w, h = 760, 300
        base = card(w, h, self.panel, 230, 40)
        tl = np.zeros((90, w - 80, 4), np.uint8)
        cv2.line(tl, (0, 45), (w - 80, 45), (255, 255, 255, 140), 4, cv2.LINE_AA)
        off = (1 - p) * 300
        for k in range(-6, 7):
            x = int((w - 80) / 2 + k * 60 + off)
            if 0 <= x < w - 80:
                cv2.line(tl, (x, 30), (x, 60), (255, 255, 255, 150), 3, cv2.LINE_AA)
        r, g, b = hex2rgb(self.accent)
        cv2.circle(tl, ((w - 80) // 2, 45), 16, (r, g, b, 255), -1, cv2.LINE_AA)
        txt = text_sprite(str(shown), 140, "black", self.accent, "#000000", 8, 4)
        cal = icon("clock", 70, "#ffffff", self.panel)
        return [(base, 0, 0, 1, 1), (txt, 30, -40, 1, 1), (cal, -250, -40, 1, 1), (tl, 0, 95, 1, 1)], (w, h)

    def _place(self, cue, t, dur):
        w = 680
        layers = []
        m = map_sprite(cue["iso"], w, 380, self.accent)
        top = -120
        if m is not None:
            msp, (px, py) = m
            layers.append((card(w + 24, 404, self.panel, 240, 40), 0, top, 1, 1))
            layers.append((msp, 0, top, 1, 1))
            drop = ease_out_back((t - 0.25) / 0.4)
            if drop > 0:
                pin = icon("pin", 80, self.bad, "#ffffff")
                layers.append((pin, px - w / 2, top + py - 190 / 2 - 40 * (1 - drop), 1, min(1, drop)))
        fl = flag_sprite(cue["iso"], 150)
        name = cue["country"] if cue["country"].lower() != cue["label"].lower() else ""
        lbl = text_sprite(cue["label"].upper(), 76, "black", "#ffffff", "#000000", 6, 4)
        sub = text_sprite(name, 44, "bold", self.accent, "#000000", 4, 0) if name else None
        y = top + 250
        if fl is not None:
            layers.append((fl, -w / 2 + 100, y + 20, 1, 1))
        x_txt = 60 if fl is not None else 0
        layers.append((lbl, x_txt, y, min(1, 460 / lbl.shape[1]), 1))
        if sub is not None:
            layers.append((sub, x_txt, y + 70, min(1, 460 / sub.shape[1]), 1))
        return layers, (w + 30, 640)

    def _concept(self, cue, t, dur):
        col = self.tone(cue.get("tone"))
        ic_name = cue.get("icon", "idea")
        badge = card(260, 260, col, 255, 130, None, 0, glow=col)
        ic = icon(ic_name, 150, "#ffffff" if ic_name != "money" else "#ffffff", col)
        wob = 1 + 0.04 * math.sin(t * 6) if t > 0.4 else 1
        lbl = text_sprite(cue["label"], 70, "black", "#ffffff", "#000000", 7, 5)
        return [(badge, 0, -60, wob, 1), (ic, 0, -60, wob, 1),
                (lbl, 0, 125, min(1, 760 / lbl.shape[1]), 1)], (800, 470)

    # -- opening hook: the provisional title above the question
    def hook(self, title: str, t: float, dur: float, uppercase: bool):
        e = envelope(t, dur, 0.35, 0.35)
        lines = wrap(title.upper() if uppercase else title, 72, "black", 860)[:3]
        sprs = [text_sprite(l, 72, "black", "#ffffff", "#000000", 8, 5) for l in lines]
        tag = text_sprite(" QUESTION ", 40, "black", "#000000", "#000000", 0, 0, bg=self.accent, pad=14, radius=14)
        body = stack(sprs, 6)
        layers = []
        p = ease_out_back(t / 0.45)
        layers.append((tag, 0, -body.shape[0] / 2 - 50 - 30 * (1 - p), 1, min(1, t / 0.2) * e))
        for k, s in enumerate(sprs):
            pk = ease_out_cubic((t - 0.08 * (k + 1)) / 0.35)
            y = -body.shape[0] / 2 + sum(x.shape[0] + 6 for x in sprs[:k]) + s.shape[0] / 2
            layers.append((s, 0, y + 40 * (1 - pk), 1, pk * e))
        return layers, (900, body.shape[0] + 120)
