"""Minecraft-style captions, copied from the reference video:

  * short caption chunks (2-6 words, one or two lines), ALL CAPS, centred a little above the middle of the picture
  * Minecraft pixel font, white with a dark drop shadow one pixel (font pixel) down and right
  * one keyword per chunk in Minecraft yellow (#FFFF55, shadow #3F3F15); numbers / "2-MINUTE" style words are yellow too
  * the text pops in at once and goes away at once (no fades), blank between sentences
  * the first sentence (the hook) sits on a blurred, slightly darkened picture
"""
import re
import numpy as np
from . import font as F

WHITE, WHITE_SH = (255, 255, 255), (63, 63, 63)          # Minecraft's formatting codes: white and its shadow
YELLOW, YELLOW_SH = (255, 255, 85), (63, 63, 21)
Y_CENTER = 0.49                                           # vertical centre of the caption block (fraction of the picture height)
MAX_W = 0.86                                              # widest a line may be (fraction of the picture width)

STOP = set("""a an the and or but so if then than that this those these there here is are was were be been being am do does did done have has had
i me my mine we us our you your he him his she her it its they them their of to in on at by for from with as into onto over under about up down out off
not no just very really quite too also even still only can could will would should shall may might must what when where who whom which why how
all any some each every both either neither more most much many such own same other another
don't doesn't didn't isn't aren't wasn't weren't won't wouldn't can't couldn't shouldn't i'm you're we're they're it's that's there's let's i'll you'll
we'll they'll i've you've we've they've like get got anything everything something nothing anyone everyone someone anymore anyway
now one two way""".split())


# ------------------------------------------------------------------ chunking
def shown(w):
    """What is drawn: no trailing full stops / commas / colons (the reference video has none; ? and ! stay)."""
    w = w.strip("\"'(")
    w = re.sub(r"[.,;\"')\]]+$", "", w) if not w.endswith(("?", "!", ":")) else w      # a colon stays: "FOOD: OKAY"
    return w or "-"


def split_words(text):
    text = re.sub(r"[*_`#]+", "", text)
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("—", " - ").replace("–", "-")
    return [w for w in text.split() if re.search(r"[A-Za-z0-9]", w)]


def chunk(words, max_words=6, max_chars=30):
    """Greedy chunks that end at punctuation when they can; never an orphan single short word at the end."""
    out, cur, n = [], [], 0
    for i, w in enumerate(words):
        cur.append(w); n += len(w) + 1
        last = i == len(words) - 1
        soft = w.endswith((",", ";", ":", "-")) and len(cur) >= 2
        hard = w.endswith((".", "!", "?")) and len(cur) >= 2
        nxt = len(words[i + 1]) + 1 if not last else 0
        if last or hard or soft and n >= 12 or len(cur) >= max_words or n + nxt > max_chars + 6:
            out.append(cur); cur, n = [], 0
    if len(out) >= 2 and len(out[-1]) == 1 and len(out[-1][0]) < 9 and len(out[-2]) < max_words + 1:
        tail = out.pop()
        out[-1] += tail
    return out


def pick_highlight(words, starred, mode="auto"):
    """-> set of word indexes shown in yellow."""
    if mode == "off":
        return set()
    clean = [re.sub(r"[^A-Za-z0-9'\-]", "", w).lower() for w in words]
    hl = {i for i, c in enumerate(clean) if c and c in starred}
    hl |= {i for i, c in enumerate(clean) if re.search(r"\d", c)}          # numbers: "2-MINUTE", "1." ...
    if hl or mode == "starred":
        return hl
    for i in range(len(words) - 1, -1, -1):                               # last meaningful word
        c = clean[i]
        if len(c) >= 3 and c not in STOP:
            return {i}
    return set()


# ------------------------------------------------------------------ drawing
def _layout_lines(words, scale_px, width):
    """Split into 1-3 lines whose pixel width fits; -> list of lists of word indexes."""
    units_max = int(width * MAX_W / scale_px)
    w_units = [F.text_width(w.upper()) for w in words]
    def total(idxs):
        return sum(w_units[i] for i in idxs) + F.SPACE * (len(idxs) - 1)
    allw = list(range(len(words)))
    if total(allw) <= units_max and (len(words) <= 3 or total(allw) <= units_max * 0.6):
        return [allw]
    best = None
    for k in range(1, len(words)):                                        # best two-line split: most even widths
        a, b = allw[:k], allw[k:]
        if total(a) <= units_max and total(b) <= units_max:
            d = abs(total(a) - total(b))
            if best is None or d < best[0]:
                best = (d, [a, b])
    if best:
        return best[1]
    third = max(1, len(words) // 3)                                       # very long chunk: three lines
    return [allw[:third], allw[third:2 * third], allw[2 * third:]]


def render(words, hl, width, height):
    """-> (rgba uint8 [h, w, 4], x, y) caption image with its position on a width x height picture."""
    base = max(4, min(width, height) // 90)                               # 8 on a 720 px wide/high picture
    for scale in range(base, 3, -1):
        lines = _layout_lines(words, scale, width)
        wmax = max(sum(F.text_width(words[i].upper()) for i in ln) + F.SPACE * (len(ln) - 1) for ln in lines)
        if wmax * scale <= width * MAX_W or scale == 4:
            break
    row_h = F.ROWS - 3                                                    # 9 font pixels per line (Minecraft line height)
    gap_rows = 2
    H = (len(lines) * row_h + (len(lines) - 1) * gap_rows + 2)            # +shadow row
    Wu = wmax + 2
    white = np.zeros((H, Wu), bool); yel = np.zeros((H, Wu), bool)
    y = 0
    for ln in lines:
        lw = sum(F.text_width(words[i].upper()) for i in ln) + F.SPACE * (len(ln) - 1)
        x = (wmax - lw) // 2
        for i in ln:
            m = F.text_mask(words[i].upper())
            h = min(m.shape[0] - 1, H - y)
            tgt = yel if i in hl else white
            tgt[y:y + h, x:x + m.shape[1]] |= m[1:1 + h]                 # drop the empty top row of the glyph canvas
            x += m.shape[1] + F.SPACE
        y += row_h + gap_rows
    img = np.zeros((H, Wu, 4), np.uint8)
    def paint(mask, col, sh):
        shm = np.zeros_like(mask); shm[1:, 1:] = mask[:-1, :-1]           # shadow = one font pixel down and right
        for m, c in ((shm, sh), (mask, col)):
            img[m, :3] = c; img[m, 3] = 255
    paint(white, WHITE, WHITE_SH)
    paint(yel & ~white, YELLOW, YELLOW_SH)
    img = F.upscale(img, scale)
    h, w = img.shape[:2]
    return img, (width - w) // 2, int(height * Y_CENTER - h / 2)


# ------------------------------------------------------------------ timing
def build(sentences, starred=frozenset(), mode="auto"):
    """sentences: [{text, t0, t1}] -> [{t0, t1, words, hl}] in time order."""
    caps = []
    for s in sentences:
        words = split_words(s["text"])
        if not words:
            continue
        a, b = float(s["t0"]), float(s["t1"])
        wt = np.array([len(re.sub(r"\W", "", w)) + 2.0 for w in words]); wt /= wt.sum()
        edges = a + np.concatenate([[0], np.cumsum(wt)]) * (b - a)
        i = 0
        chunks = chunk(words)
        for k, ch in enumerate(chunks):
            t0 = float(edges[i]); i += len(ch)
            ch = [shown(w) for w in ch]
            t1 = float(edges[i]) if k < len(chunks) - 1 else b + 0.12
            caps.append(dict(t0=t0, t1=max(t1, t0 + 0.4), words=ch, hl=pick_highlight(ch, starred, mode), first_of_sentence=(k == 0)))
    for k in range(len(caps) - 1):                                         # never overlap the next caption
        caps[k]["t1"] = min(caps[k]["t1"], caps[k + 1]["t0"])
    return caps
