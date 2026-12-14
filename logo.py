"""The refined step mark and the wordmark lockups (Phase 2c, mockups_v4/Logo2): one source of geometry and type
for the header and footer (templates/_logo.html), the share images (site_extras.og_card), the sample PDF
(sample_pdf.py) and the icons (tools/make_icons.py).

The mark sits on a 64 x 64 grid: left arm, orange rise, right arm, sharing exact edges (no gaps, overlaps or notches).
Below 32 px the small cut takes over: weight 10 instead of 7, thickened toward the inside of the step.
"""

INK = "#0F2338"
SIGNAL = "#C7621B"
MUTED = "#51626F"

# (part, x, y, width, height) on the 64 x 64 grid
MARK = (("arm", 2, 41, 29, 7), ("rise", 31, 16, 7, 32), ("arm", 38, 16, 24, 7))
MARK_SMALL = (("arm", 2, 38, 29, 10), ("rise", 31, 16, 10, 32), ("arm", 41, 16, 21, 10))

# Lockup B: THRESHOLD (Source Serif 4 600, capitals, 0.10em) over DATA SCIENCES (IBM Plex Sans 500, capitals) at
# 0.42 of THRESHOLD's size and 0.38em letter-spacing, so it reads as words at a glance; it does not match THRESHOLD's
# width (13 Dec). Lockup C: "Threshold" (Source Serif 4 700) with DATA SCIENCES in Plex Sans 500 at 0.22em.
B_RATIO = 0.42
B_TRACK_1 = 0.10
B_TRACK_2 = 0.38
C_TRACK_2 = 0.22
SERIF_600 = "source-serif-4-600.woff2"
SANS_500 = "ibm-plex-sans-500.woff2"


def b_track_2() -> float:
    """Letter-spacing of lockup B's second line, in em of that line."""
    return B_TRACK_2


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
    f2 = ImageFont.truetype(str(ttf(SANS_500)), round(s2))
    tx = x + m + size1 * 0.55
    ty = y + m * 0.22
    right = _tracked(d, (tx, ty), "THRESHOLD", f1, B_TRACK_1 * size1, fg)
    _tracked(d, (tx, ty + size1 * 1.12), "DATA SCIENCES", f2, b_track_2() * s2, fg2)
    return right
