"""Word-synchronised animated subtitles (text is exactly the transcribed words)."""
from __future__ import annotations

import re
from functools import lru_cache

import numpy as np

from .graphics import ease_out_back, over, text_sprite

PUNCT_BREAK = re.compile(r"[.,!?;:…]$")


def chunk_words(words: list[dict], n: int, max_chars: int = 22) -> list[dict]:
    """words: clip-relative dicts {w, s, e}. Returns chunks {words, t0, t1}."""
    chunks, cur = [], []
    for k, w in enumerate(words):
        if cur:
            gap = w["s"] - cur[-1]["e"]
            chars = sum(len(x["w"]) + 1 for x in cur) + len(w["w"])
            if len(cur) >= n or gap > 0.35 or chars > max_chars or PUNCT_BREAK.search(cur[-1]["w"]):
                chunks.append(cur)
                cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    out = []
    for k, c in enumerate(chunks):
        t0 = c[0]["s"]
        nxt = chunks[k + 1][0]["s"] if k + 1 < len(chunks) else None
        t1 = nxt if nxt is not None and nxt - c[-1]["e"] < 0.7 else c[-1]["e"] + 0.3
        out.append({"words": c, "t0": t0, "t1": t1})
    return out


class CaptionRenderer:
    def __init__(self, style: dict, emphasis: set[int], W: int = 1080):
        cs = style["captions"]
        self.size = int(cs["size"] * 1920)
        self.upper = cs["uppercase"]
        self.mode = cs.get("style", "karaoke_highlight")
        self.weight = cs.get("weight", "black")
        self.accent = style["palette"]["accent"]
        self.accent2 = style["palette"]["accent2"]
        self.emph = emphasis  # global word indices to colour permanently
        self.max_w = int(W * 0.80)

    def _word(self, text, colour, scale=1.0, box=False):
        size = int(self.size * scale)
        if box:
            return text_sprite(text, size, self.weight, "#000000", "#000000", 0, 0, bg=self.accent,
                               pad=max(6, size // 7), radius=size // 5)
        return text_sprite(text, size, self.weight, colour, "#000000", max(4, size // 10), max(3, size // 14))

    @lru_cache(maxsize=2048)
    def _layout(self, key: tuple, active: int, visible: int) -> np.ndarray:
        words = key
        sprites = []
        for k, (txt, gi) in enumerate(words):
            t = txt.upper() if self.upper else txt
            if k >= visible:
                sprites.append(None)
                continue
            is_active = k == active
            if self.mode == "box_highlight" and is_active:
                spr = self._word(t, "#000000", 1.0, box=True)
            elif self.mode in ("karaoke_highlight", "word_pop") and is_active:
                spr = self._word(t, self.accent, 1.08)
            elif gi in self.emph:
                spr = self._word(t, self.accent2 if self.mode != "line_static" else self.accent)
            else:
                spr = self._word(t, "#ffffff")
            sprites.append(spr)
        space = int(self.size * 0.28)
        # line breaking on measured widths
        ref = [s if s is not None else self._word((words[k][0].upper() if self.upper else words[k][0]), "#ffffff")
               for k, s in enumerate(sprites)]
        lines, cur, cw = [], [], 0
        for k, s in enumerate(ref):
            if cur and cw + space + s.shape[1] > self.max_w:
                lines.append(cur)
                cur, cw = [], 0
            cur.append(k)
            cw += (space if len(cur) > 1 else 0) + s.shape[1]
        lines.append(cur)
        line_h = int(max(s.shape[0] for s in ref) * 0.92)
        W = max(sum(ref[k].shape[1] for k in ln) + space * (len(ln) - 1) for ln in lines)
        H = line_h * len(lines) + 20
        canvas = np.zeros((H, W + 20, 4), np.uint8)
        for li, ln in enumerate(lines):
            lw = sum(ref[k].shape[1] for k in ln) + space * (len(ln) - 1)
            x = (W + 20 - lw) // 2
            for k in ln:
                s = sprites[k]
                if s is not None:
                    yy = li * line_h + (line_h - s.shape[0]) // 2 + 10
                    over(canvas, s, x + (ref[k].shape[1] - s.shape[1]) // 2, yy)
                x += ref[k].shape[1] + space
        return canvas

    def frame(self, chunk: dict, t: float):
        """Return (sprite, scale) for clip time t, or None."""
        ws = chunk["words"]
        active = -1
        for k, w in enumerate(ws):
            if w["s"] <= t:
                active = k
        visible = len(ws) if self.mode != "word_pop" else max(1, active + 1)
        key = tuple((w["w"], w["gi"]) for w in ws)
        spr = self._layout(key, active if (active >= 0 and t <= ws[active]["e"] + 0.15) or self.mode == "word_pop"
                           else -1, visible)
        age = t - chunk["t0"]
        scale = 0.82 + 0.18 * ease_out_back(age / 0.16) if age < 0.16 else 1.0
        return spr, scale
