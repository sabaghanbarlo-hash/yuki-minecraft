"""Minecraft-style pixel text.

Monocraft (SIL Open Font License, github.com/IdreesInc/Monocraft) is a free font drawn on Minecraft's own 8-pixel grid.
It is monospaced, so every glyph is rendered on its own at 1 pixel = 1 font pixel with no anti-aliasing, trimmed to its ink and
re-spaced with a 1 pixel gap (space = 4 pixels), which is how Minecraft's proportional default font lays text out.
The caption is then scaled up with nearest-neighbour, so the pixels stay hard and square like in the game.
A font file you own (for example the real Minecraft font as a .ttf) can be dropped in as assets/fonts/minecraft.ttf and is used first.
"""
import functools, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = [
    os.environ.get("MC_FONT", ""),
    str(ROOT / "assets/fonts/minecraft.ttf"),
    str(ROOT / "assets/fonts/Monocraft.ttf"),
    str(ROOT / "assets/fonts/Monocraft-ttf/Monocraft.ttf"),
]
SPACE = 4          # width of a space, in font pixels
GAP = 1            # gap between letters, in font pixels
ROWS = 12          # glyph canvas height (cap height is 7, descenders go below)
TOP = 1            # baseline row offset inside the canvas


def font_path():
    for p in CANDIDATES:
        if p and Path(p).exists():
            return p
    raise SystemExit("Pixel font not found. Run tools/get_font.sh (downloads Monocraft, OFL) or set MC_FONT=/path/to/font.ttf")


@functools.lru_cache(None)
def _font():
    return ImageFont.truetype(font_path(), 8)


@functools.lru_cache(None)
def glyph(ch):
    """-> (bool mask [ROWS, w], advance) for one character, trimmed to its ink."""
    if ch == " ":
        return np.zeros((ROWS, 0), bool), SPACE
    im = Image.new("L", (24, ROWS + 4), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"                                   # hard pixels, no anti-aliasing
    d.text((4, TOP), ch, font=_font(), fill=255)
    a = np.asarray(im) > 127
    a = a[:ROWS]
    cols = np.where(a.any(0))[0]
    if len(cols) == 0:
        return np.zeros((ROWS, 0), bool), SPACE
    a = a[:, cols[0]:cols[-1] + 1]
    return a, a.shape[1] + GAP


def text_mask(s):
    """Render a string as one bool mask [ROWS, width] (proportional spacing)."""
    parts, x = [], 0
    for ch in s:
        g, adv = glyph(ch)
        parts.append((x, g))
        x += adv
    w = max(1, x - GAP)
    m = np.zeros((ROWS, w), bool)
    for x0, g in parts:
        if g.shape[1]:
            m[:, x0:x0 + g.shape[1]] |= g
    return m


def text_width(s):
    return text_mask(s).shape[1]


def upscale(arr, k):
    return np.repeat(np.repeat(arr, k, 0), k, 1)
