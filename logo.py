"""The refined step mark and the wordmark lockups (Phase 2c, mockups_v4/Logo2): one source of geometry and type
for the header and footer (templates/_logo.html), the share images (site_extras.og_card), the sample PDF
(sample_pdf.py) and the icons (tools/make_icons.py).

The mark sits on a 64 x 64 grid: left arm, orange rise, right arm, sharing exact edges (no gaps, overlaps or notches).
Below 32 px the small cut takes over: weight 10 instead of 7, thickened toward the inside of the step.
"""
from functools import lru_cache
from pathlib import Path

INK = "#0F2338"
SIGNAL = "#C7621B"
MUTED = "#51626F"

# (part, x, y, width, height) on the 64 x 64 grid
MARK = (("arm", 2, 41, 29, 7), ("rise", 31, 16, 7, 32), ("arm", 38, 16, 24, 7))
MARK_SMALL = (("arm", 2, 38, 29, 10), ("rise", 31, 16, 10, 32), ("arm", 41, 16, 21, 10))

# Lockup B: THRESHOLD (Source Serif 4 600, capitals, 0.10em) over DATA SCIENCES (IBM Plex Sans, capitals), the second
# line at the mockup's size ratio (12.5 px under 32 px) and tracked so both lines are the same width. The mockup asks
# for Plex Sans 500; the site ships 400 and 600, and the lighter 400 is used.
B_RATIO = 12.5 / 32
B_TRACK_1 = 0.10
C_TRACK_2 = 0.22
FONTS = Path(__file__).parent / "static" / "fonts"
SERIF_600 = "source-serif-4-600.woff2"
SANS_400 = "ibm-plex-sans-400.woff2"


def _advance(font_file: str, text: str) -> float:
    """Sum of advance widths, in em."""
    from fontTools.ttLib import TTFont
    f = TTFont(FONTS / font_file)
    cmap, hm, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hm[cmap[ord(c)]][0] for c in text) / upm


@lru_cache(maxsize=None)
def b_track_2() -> float:
    """Letter-spacing (em of the second line) that makes DATA SCIENCES as wide as THRESHOLD (visible width, without
    the spacing after the last letter)."""
    w1 = _advance(SERIF_600, "THRESHOLD") + B_TRACK_1 * 8            # in em of the first line
    base2 = _advance(SANS_400, "DATA SCIENCES") * B_RATIO              # in em of the first line
    return round((w1 - base2) / (B_RATIO * 12), 4)


def widths(size1: float) -> tuple:
    """Visible widths of lockup B's two lines at a first-line size (px): for the 2% check."""
    w1 = (_advance(SERIF_600, "THRESHOLD") + B_TRACK_1 * 8) * size1
    s2 = size1 * B_RATIO
    w2 = (_advance(SANS_400, "DATA SCIENCES") + b_track_2() * 12) * s2
    return w1, w2


def mark_svg(fg: str = INK, size: int = 32, small: bool = False, cls: str = "mark") -> str:
    rects = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{SIGNAL if part == "rise" else fg}"/>'
                    for part, x, y, w, h in (MARK_SMALL if small else MARK))
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true" '
            f'focusable="false">{rects}</svg>')


def _tracked(draw, xy, text, font, track_px, fill):
    """Draw text letter by letter with letter-spacing (no spacing after the last letter); return the right edge."""
    x, y = xy
    for i, ch in enumerate(text):
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + (track_px if i < len(text) - 1 else 0)
    return x


def draw_lockup_b(img, x: float, y: float, size1: float, ttf, fg=INK, fg2=MUTED) -> float:
    """Lockup B on a Pillow image at (x, y) (top left of the mark), THRESHOLD at size1 px. `ttf(name)` returns a TTF
    path for a shipped woff2 font. Returns the lockup's right edge."""
    from PIL import ImageDraw, ImageFont
    d = ImageDraw.Draw(img)
    m = size1 * 1.7                                    # the mark's box, as in the header (38 px beside 22 px)
    u = m / 64
    for part, mx, my, w, h in MARK:
        d.rectangle([x + mx * u, y + my * u, x + (mx + w) * u - 1, y + (my + h) * u - 1],
                    fill=SIGNAL if part == "rise" else fg)
    f1 = ImageFont.truetype(str(ttf(SERIF_600)), round(size1))
    s2 = size1 * B_RATIO
    f2 = ImageFont.truetype(str(ttf(SANS_400)), round(s2))
    tx = x + m + size1 * 0.55
    ty = y + m * 0.22
    right = _tracked(d, (tx, ty), "THRESHOLD", f1, B_TRACK_1 * size1, fg)
    _tracked(d, (tx, ty + size1 * 1.12), "DATA SCIENCES", f2, b_track_2() * s2, fg2)
    return right
