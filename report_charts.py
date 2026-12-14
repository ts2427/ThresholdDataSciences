"""Story charts for the "When the Network Goes Dark" report (4.0.1), in one house style, as inline SVG and as PNG.

Each chart is drawn once, as a list of primitives (rect, line, polyline, circle, text) in a 680-pixel-wide frame, and
the same list is written to SVG (inline on the page) and to PNG with Pillow (a build dependency already), so the image
and the page can't disagree. The data come from static/data/hurricane-story-<name>.csv, written by the hurricane
project's step 11; the CSV link under each chart is that file.

Colour only for meaning (redesign prompt 7): cell sites blue, power amber (marks only, never text), context grey;
a highlight at full colour and the rest at a 40% tint, outlined in full colour so every mark keeps at least 3:1 against
the white background (WCAG 1.4.11). The prompt's grey #9A9A9A is 2.8:1 on white, so context marks use #8A8A8A (3.5:1).
"""
import csv
import html
import json
import re
import tempfile
from pathlib import Path

W = 680
BLUE, AMBER, GREY, DARK = "#1F5FAD", "#C77700", "#8A8A8A", "#4D4D4D"
INK, MUTED, RULE, PAPER = "#1A1A1A", "#51626F", "#E3E6E9", "#FFFFFF"
SANS = "IBM Plex Sans, Segoe UI, Arial, sans-serif"
SOURCES = {
    "causes": "FCC DIRS",
    "zones": "FCC DIRS; NOAA HURDAT2",
    "recovery": "FCC DIRS",
    "timing": "FCC DIRS; DOE/ORNL EAGLE-I",
    "peaks": "FCC DIRS",
}


def tint(hex_colour: str, strength: float = 0.4) -> str:
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    mix = [round(c * strength + 255 * (1 - strength)) for c in (r, g, b)]
    return "#" + "".join(f"{c:02X}" for c in mix)


def luminance(hex_colour: str) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def load(data_dir: Path, name: str) -> list:
    with open(data_dir / f"hurricane-story-{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def pct(x: float) -> str:
    return f"{x:.1f}%"


class Chart:
    def __init__(self, name: str, height: int, width: int = W):
        self.name, self.h, self.w, self.items = name, height, width, []

    def rect(self, x, y, w, h, fill, stroke=None):
        self.items.append(("rect", x, y, w, h, fill, stroke))

    def line(self, x1, y1, x2, y2, colour, width=1, dash=None):
        self.items.append(("line", x1, y1, x2, y2, colour, width, dash))

    def poly(self, pts, colour, width=1.5):
        self.items.append(("poly", pts, colour, width))

    def circle(self, x, y, r, fill, stroke=None):
        self.items.append(("circle", x, y, r, fill, stroke))

    def text(self, x, y, s, size=14, anchor="start", weight=400, fill=INK, halo=False):
        self.items.append(("text", x, y, s, size, anchor, weight, fill, halo))

    # ------------------------------------------------------------------- SVG
    def svg(self, title: str, desc: str, fid: str) -> str:
        kind = "narrow" if self.w < W else "wide"
        out = [f'<svg class="report-chart chart-{kind}" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
               f'height="{self.h}" role="img" '
               f'aria-labelledby="{fid}-t {fid}-d" xmlns="http://www.w3.org/2000/svg">',
               f'<title id="{fid}-t">{html.escape(title)}</title><desc id="{fid}-d">{html.escape(desc)}</desc>']
        for it in self.items:
            k = it[0]
            if k == "rect":
                _, x, y, w, h, fill, stroke = it
                s = f' stroke="{stroke}" stroke-width="1"' if stroke else ""
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"{s}/>')
            elif k == "line":
                _, x1, y1, x2, y2, c, wd, dash = it
                d = f' stroke-dasharray="{dash}"' if dash else ""
                out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" '
                           f'stroke-width="{wd}"{d}/>')
            elif k == "poly":
                _, pts, c, wd = it
                p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
                out.append(f'<polyline points="{p}" fill="none" stroke="{c}" stroke-width="{wd}"/>')
            elif k == "circle":
                _, x, y, r, fill, stroke = it
                s = f' stroke="{stroke}" stroke-width="1.5"' if stroke else ""
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"{s}/>')
            elif k == "text":
                _, x, y, s, size, anchor, weight, fill, halo = it
                w = ' font-weight="600"' if weight == 600 else ""
                h = ' stroke="#FFFFFF" stroke-width="4" paint-order="stroke"' if halo else ""
                out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"'
                           f' font-family="{SANS}"{w}{h}>{html.escape(s)}</text>')
        out.append("</svg>")
        return "".join(out)

    # ------------------------------------------------------------------- PNG
    def png(self, path: Path, scale: int = 2) -> None:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (self.w * scale, self.h * scale), PAPER)
        d = ImageDraw.Draw(img)
        for it in self.items:
            k = it[0]
            if k == "rect":
                _, x, y, w, h, fill, stroke = it
                d.rectangle([x * scale, y * scale, (x + w) * scale, (y + h) * scale], fill=fill,
                            outline=stroke, width=scale if stroke else 0)
            elif k == "line":
                _, x1, y1, x2, y2, c, wd, dash = it
                if dash:
                    on, off = (float(v) for v in dash.split())
                    n = int(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 // (on + off)) + 1
                    for i in range(n):
                        f0, f1 = i * (on + off), i * (on + off) + on
                        L = max(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5, 1e-9)
                        a, b = min(f0 / L, 1), min(f1 / L, 1)
                        d.line([(x1 + (x2 - x1) * a) * scale, (y1 + (y2 - y1) * a) * scale,
                                (x1 + (x2 - x1) * b) * scale, (y1 + (y2 - y1) * b) * scale], fill=c,
                               width=max(1, int(wd * scale)))
                else:
                    d.line([x1 * scale, y1 * scale, x2 * scale, y2 * scale], fill=c, width=max(1, int(wd * scale)))
            elif k == "poly":
                _, pts, c, wd = it
                d.line([(x * scale, y * scale) for x, y in pts], fill=c, width=max(1, int(wd * scale)), joint="curve")
            elif k == "circle":
                _, x, y, r, fill, stroke = it
                d.ellipse([(x - r) * scale, (y - r) * scale, (x + r) * scale, (y + r) * scale], fill=fill,
                          outline=stroke, width=scale if stroke else 0)
            elif k == "text":
                _, x, y, s, size, anchor, weight, fill, halo = it
                font = _font(weight, size * scale)
                tw = d.textlength(s, font=font)
                x0 = x * scale - (tw if anchor == "end" else tw / 2 if anchor == "middle" else 0)
                d.text((x0, y * scale), s, font=font, fill=fill, anchor="ls",
                       stroke_width=2 * scale if halo else 0, stroke_fill=PAPER)
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path, optimize=True)


_FONTS = {}


def _ttf(woff2: Path) -> Path:
    from fontTools.ttLib import TTFont
    out = Path(tempfile.gettempdir()) / f"tds-{woff2.name}.ttf"
    if not out.exists():
        f = TTFont(woff2)
        f.flavor = None
        f.save(out)
    return out


FONT_DIR = Path(__file__).resolve().parent / "static" / "fonts"


def _font(weight: int, size: int):
    from PIL import ImageFont
    key = (weight, size)
    if key not in _FONTS:
        name = "ibm-plex-sans-600.woff2" if weight == 600 else "ibm-plex-sans-400.woff2"
        _FONTS[key] = ImageFont.truetype(str(_ttf(FONT_DIR / name)), size)
    return _FONTS[key]


# ------------------------------------------------------------------------------------------------- the charts ----

def causes(rows: list, width: int = W) -> tuple:
    vals = {r["cause"].split(" ")[0]: float(r["pct_of_sites_out"]) for r in rows}
    order = [("power", "Power", AMBER), ("transport", "Transport (backhaul)", BLUE), ("damage", "Damage", DARK),
             ("unattributed", "Unattributed", GREY)]
    over = next(float(r["pct_of_sites_out"]) for r in rows if r["cause"].startswith("overattributed"))
    desc = (f"One bar of site outages by the cause providers reported: power {pct(vals['power'])}, transport "
            f"(backhaul) {pct(vals['transport'])}, damage {pct(vals['damage'])}, unattributed "
            f"{pct(vals['unattributed'])}; over-attributed {pct(over)} shown apart.")
    if width < W:  # narrow: the bar, then a labelled list with a colour key beside each line
        c = Chart("causes", 40 + 4 * 24 + 60, width)
        total = sum(vals[k] for k, _, _ in order)
        x = 0
        for k, label, colour in order:
            w = width * vals[k] / total
            c.rect(x, 4, w, 28, colour)
            x += w
        for i, (k, label, colour) in enumerate(order):
            y = 56 + i * 24
            c.rect(0, y - 12, 14, 14, colour)
            c.text(22, y, label, 13, weight=600)
            c.text(width, y, pct(vals[k]), 13, "end")
        c.text(0, 56 + 4 * 24 + 8, f"Over-attributed: {pct(over)}, shown apart", 12, fill=MUTED)
        return c, desc
    c = Chart("causes", 236)
    x0, width, y = 0, W, 20
    total = sum(vals[k] for k, _, _ in order)
    x = x0
    marks = []
    for k, label, colour in order:
        w = width * vals[k] / total
        c.rect(x, y, w, 40, colour)
        marks.append((x + w / 2, x, w, label, vals[k], colour))
        x += w
    # direct labels below: the two large shares under their segments, the two small ones at the right
    big = [m for m in marks if m[2] > 120]
    small = [m for m in marks if m[2] <= 120]
    for mid, xs, w, label, v, colour in big:
        c.text(xs + 4, y + 66, label, 14, "start", 600)
        c.text(xs + 4, y + 86, pct(v), 14)
    # small segments: an elbow leader from each one's middle down to its own row, then left to its label; rows sit
    # below the large labels, and no leader crosses any text (Tim, 2026-12-01)
    elbow = min(m[1] for m in small) - 50 if small else W
    for i, (mid, xs, w, label, v, colour) in enumerate(small):
        ly = y + 122 + 28 * i
        c.line(mid, y + 40, mid, ly - 5, INK, 1)
        c.line(mid, ly - 5, elbow, ly - 5, INK, 1)
        c.text(elbow - 6, ly, f"{label} {pct(v)}", 14, "end", 600)
    c.text(0, y + 122 + 28 * len(small) + 20, f"Over-attributed (more causes given than sites out): {pct(over)}, shown apart and never "
                       "netted.", 13, fill=MUTED)
    return c, desc


def zones(rows: list, width: int = W) -> tuple:
    names = {"inside 64 kt": "Inside the 64-kt radius", "50-64 kt": "50 to 64 kt", "34-50 kt": "34 to 50 kt",
             "outside 34 kt": "Outside the 34-kt radius"}
    narrow = width < W
    row_h = 58 if narrow else 44
    c = Chart("zones", 40 + row_h * len(rows), width)
    left, right, top = (4, width - 56, 30) if narrow else (200, W - 70, 24)
    vmax = 40
    sx = lambda v: left + (right - left) * v / vmax  # noqa: E731
    for t in range(0, vmax + 1, 10):
        c.line(sx(t), top - 8, sx(t), top + row_h * len(rows) - 8, RULE, 1)
        c.text(sx(t), top + row_h * len(rows) + 10, f"{t}%", 13, "middle", fill=MUTED)
    for i, r in enumerate(rows):
        y = top + i * row_h + 10
        v, lo, hi = float(r["peak_pct_out"]), float(r["ci95_low"]), float(r["ci95_high"])
        hl = r["wind_zone"] == "inside 64 kt"
        if narrow:
            c.text(0, y - 14, names.get(r["wind_zone"], r["wind_zone"]), 13, weight=600 if hl else 400)
        else:
            c.text(0, y + 5, names.get(r["wind_zone"], r["wind_zone"]), 14, weight=600 if hl else 400)
        c.line(sx(lo), y, sx(hi), y, BLUE, 2)
        c.line(sx(lo), y - 6, sx(lo), y + 6, BLUE, 2)
        c.line(sx(hi), y - 6, sx(hi), y + 6, BLUE, 2)
        c.circle(sx(v), y, 7, BLUE if hl else tint(BLUE), BLUE)
        c.text(sx(hi) + 8, y + 5, pct(v), 14, weight=600 if hl else 400)
    desc = "Peak share of sites served that were out, by wind zone, with 95% intervals: " + "; ".join(
        f"{names.get(r['wind_zone'], r['wind_zone'])} {pct(float(r['peak_pct_out']))} "
        f"({pct(float(r['ci95_low']))} to {pct(float(r['ci95_high']))})" for r in rows) + "."
    return c, desc


def recovery(rows: list, marker: dict, width: int = W) -> tuple:
    by = {}
    for r in rows:
        by.setdefault(r["storm"], []).append((float(r["days_since_peak"]), float(r["restored_pct"])))
    xmax = 14
    narrow = width < W
    c = Chart("recovery", 330 if narrow else 300, width)
    left, right, top, bottom = (40, width - 8, 44, 290) if narrow else (44, W - 150, 16, 260)
    sx = lambda d: left + (right - left) * min(d, xmax) / xmax  # noqa: E731
    sy = lambda p: bottom - (bottom - top) * max(0, min(p, 100)) / 100  # noqa: E731
    for t in (0, 25, 50, 75, 100):
        c.text(left - 6, sy(t) + 4, f"{t}%", 13, "end", fill=MUTED)
    for t in range(0, xmax + 1, 4 if narrow else 2):
        c.text(sx(t), bottom + 18, str(t), 13, "middle", fill=MUTED)
    c.text((left + right) / 2, bottom + 36, "Days since the storm's peak report", 13, "middle", fill=MUTED)
    c.line(left, bottom, right, bottom, RULE, 1)
    for name, pts in by.items():
        pts = sorted(p for p in pts if p[0] <= xmax)
        if len(pts) > 1:
            c.poly([(sx(d), sy(p)) for d, p in pts], GREY, 1)
    for level, label in ((50, "Half back"), (90, "Nine in ten back")):
        c.line(left, sy(level), right, sy(level), INK, 1, "4 3")
        if narrow:
            c.text(right, sy(level) - 5, label, 12, "end")
        else:
            c.text(right + 6, sy(level) + 4, label, 13)
    md = float(marker["days"])
    c.circle(sx(md), sy(50), 7, BLUE, BLUE)
    if narrow:
        c.text(0, 16, f"Median storm: half back in {md:g} days", 13, weight=600)
    else:
        c.text(sx(md) + 10, sy(50) + 22, f"Median storm: half back in {md:g} days", 14, weight=600, halo=True)
    desc = (f"Share of each storm's peak cell sites out that were back, by day since the peak, one grey line per "
            f"storm ({len(by)} storms), with lines at half and nine in ten back; the median storm reached half back "
            f"in {md:g} days.")
    return c, desc


def timing(rows: list, width: int = W) -> tuple:
    v = {r["order"]: int(r["storm_counties"]) for r in rows}
    narrow = width < W
    c = Chart("timing", 190 if narrow else 150, width)
    left, right = (0, width - 50) if narrow else (250, W - 60)
    vmax = max(v["cell first"], v["power first"])
    sx = lambda n: (right - left) * n / vmax  # noqa: E731
    for i, (k, label, colour) in enumerate((("cell first", "Cell outages cleared first", BLUE),
                                            ("power first", "Power outages cleared first", AMBER))):
        if narrow:
            y = 24 + i * 62
            c.text(0, y - 6, label, 13, weight=600)
        else:
            y = 14 + i * 44
            c.text(0, y + 21, label, 14, weight=600)
        c.rect(left, y, sx(v[k]), 30, colour)
        c.text(left + sx(v[k]) + 8, y + 21, f"{v[k]:,}", 14, weight=600)
    if narrow:
        c.text(0, 158, f"Same report: {v['same report']:,}", 12, fill=MUTED)
        c.text(0, 176, f"Order not determined: {v['undetermined']:,}", 12, fill=MUTED)
    else:
        c.text(0, 128, f"Same report: {v['same report']:,} storm-counties · order could not be determined: "
                       f"{v['undetermined']:,}", 13, fill=MUTED)
    desc = (f"Storm-counties where cell outages fell below 5% of sites first: {v['cell first']:,}; where power "
            f"outages fell below 5% of customers first: {v['power first']:,}; in the same report: "
            f"{v['same report']:,}; order not determined: {v['undetermined']:,}.")
    return c, desc


def peaks(rows: list, most_sites_storm: str, width: int = W) -> tuple:
    rows = sorted(rows, key=lambda r: -float(r["peak_pct_out"]))
    narrow = width < W
    row_h = 36 if narrow else 22
    c = Chart("peaks", 16 + row_h * len(rows) + 10, width)
    left, right = (0, width - 110) if narrow else (210, W - 70)
    vmax = max(float(r["peak_pct_out"]) for r in rows)
    for i, r in enumerate(rows):
        y = 8 + i * row_h + (14 if narrow else 0)
        hl = r["storm"] == most_sites_storm
        v = float(r["peak_pct_out"])
        if narrow:
            c.text(0, y, f"{r['storm']} {r['year']} ({int(r['counties'])} counties)", 12, weight=600 if hl else 400)
        else:
            c.text(left - 8, y + 15, f"{r['storm']} {r['year']} ({int(r['counties'])} counties)", 13, "end",
                   weight=600 if hl else 400)
        w = max(1.0, (right - left) * v / vmax)
        c.rect(left, y + 3, w, 15, BLUE if hl else tint(BLUE), None if hl else BLUE)
        c.text(left + w + 6, y + 15, pct(v) + (" · most sites out" if hl else ""), 13, weight=600 if hl else 400)
    desc = ("Each storm's peak share of cell sites out, sorted from highest to lowest: " + "; ".join(
        f"{r['storm']} {r['year']} {pct(float(r['peak_pct_out']))} ({int(r['counties'])} counties)" for r in rows)
        + f". {most_sites_storm} had the most sites out.")
    return c, desc


def peaks_share(rows: list, most_sites_storm: str) -> "Chart":
    """Finding 5's share image: the same bars in two columns of 11, so the labels stay legible at 1200 x 630. Each
    label carries the storm's county count, as on the page (5.0.0), so a high share over few counties (Beryl's 28.7%
    over 6) is not read as a large outage."""
    rows = sorted(rows, key=lambda r: -float(r["peak_pct_out"]))
    half = (len(rows) + 1) // 2
    row_h, col_w, label_w = 17, W // 2, 172
    c = Chart("peaks-share", 10 + row_h * half)
    vmax = max(float(r["peak_pct_out"]) for r in rows)
    for i, r in enumerate(rows):
        x0, y = (i // half) * col_w, 4 + (i % half) * row_h
        hl = r["storm"] == most_sites_storm
        v = float(r["peak_pct_out"])
        c.text(x0 + label_w, y + 11, f"{r['storm']} {r['year']} ({int(r['counties'])} counties)", 11, "end",
               weight=600 if hl else 400)
        w = max(1.0, (col_w - label_w - 52) * v / vmax)
        c.rect(x0 + label_w + 6, y + 3, w, 10, BLUE if hl else tint(BLUE), None if hl else BLUE)
        c.text(x0 + label_w + 10 + w, y + 11, pct(v), 11, weight=600 if hl else 400)
    return c


NARROW = 340


def build_all(data_dir: Path, story: dict) -> dict:
    """name -> {"wide": (Chart, desc), "narrow": (Chart, desc)}."""
    most_storm = re.search(r"\b([A-Z][a-z]+) had the most sites out", story["findings"][4]["lead"]).group(1)
    out = {}
    for w, key in ((W, "wide"), (NARROW, "narrow")):
        for name, made in (("causes", causes(load(data_dir, "causes"), w)),
                           ("zones", zones(load(data_dir, "zones"), w)),
                           ("recovery", recovery(load(data_dir, "recovery"), story["charts"]["recovery_marker"], w)),
                           ("timing", timing(load(data_dir, "timing"), w)),
                           ("peaks", peaks(load(data_dir, "peaks"), most_storm, w))):
            out.setdefault(name, {})[key] = made
    return out


# ----------------------------------------------------------------------------------------------- share images ----

def share_card(path: Path, eyebrow: str, headline: str, chart_png: Path = None, footer: str = "",
               body: str = "") -> None:
    """1200 x 630: the headline, the chart (if any), the source and the DOI."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1200, 630), PAPER)
    d = ImageDraw.Draw(img)
    m = 60
    d.text((m, 70), eyebrow, font=_font(600, 26), fill=MUTED, anchor="ls")
    font = _font(600, 40)
    lines, line = [], ""
    for word in headline.split():
        trial = f"{line} {word}".strip()
        if d.textlength(trial, font=font) <= 1200 - 2 * m or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    y = 130
    for ln in lines[:4]:
        d.text((m, y), ln, font=font, fill=INK, anchor="ls")
        y += 50
    if body:
        bfont = _font(400, 30)
        line = ""
        y += 20
        for word in body.split():
            trial = f"{line} {word}".strip()
            if d.textlength(trial, font=bfont) <= 1200 - 2 * m or not line:
                line = trial
            else:
                d.text((m, y), line, font=bfont, fill=INK, anchor="ls")
                y += 42
                line = word
        d.text((m, y), line, font=bfont, fill=INK, anchor="ls")
    if chart_png and chart_png.exists():
        ch = Image.open(chart_png).convert("RGB")
        box_w, box_h = 1200 - 2 * m, 560 - y - 10
        ratio = min(box_w / ch.width, box_h / ch.height)
        ch = ch.resize((max(1, int(ch.width * ratio)), max(1, int(ch.height * ratio))))
        img.paste(ch, (m, y))
    d.line([m, 572, 1200 - m, 572], fill=RULE, width=2)
    d.text((m, 604), footer, font=_font(400, 22), fill=MUTED, anchor="ls")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)


# ------------------------------------------------------------------------------------- static storm grid (no JS) --

def _arcs(topo: dict) -> list:
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    out = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        out.append(pts)
    return out


def _ring(arcs: list, idx: list) -> list:
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else list(reversed(arcs[~i]))
        pts.extend(a if not pts else a[1:])
    return pts


def storm_grid_svg(map_json: Path, topo_json: Path) -> str:
    """A small-multiples SVG of each storm's peak report (the report with the most sites out), in the interactive
    map's fixed steps; each county's shape is defined once and reused."""
    data = json.loads(map_json.read_text(encoding="utf-8"))
    topo = json.loads(topo_json.read_text(encoding="utf-8"))
    arcs = _arcs(topo)
    geoms = {g["id"]: g for g in topo["objects"]["counties"]["geometries"]}
    bins = [(5, 0.26), (15, 0.44), (30, 0.62), (50, 0.80), (float("inf"), 1.0)]

    def opacity(v):
        if v <= 0:
            return 0.12
        return next(o for b, o in bins if v < b)
    peaks = []
    for s in data["storms"]:
        rep = max(s["reports"], key=lambda r: sum(v[1] or 0 for v in r["counties"].values()))
        peaks.append((s["name"], rep["date"], rep["counties"]))
    used = sorted({f for _, _, cs in peaks for f in cs if f in geoms})
    lon0, lat0, lon1, lat1 = -100.0, 24.0, -75.0, 40.0
    cw, chh = 160, 110

    def proj(x, y):
        return (x - lon0) / (lon1 - lon0) * cw, (lat1 - y) / (lat1 - lat0) * chh
    defs, boxes = [], {}
    for f in used:
        g = geoms[f]
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        d = ""
        for poly in polys:
            for ring in poly:
                pts = [proj(x, y) for x, y in _ring(arcs, ring)]
                simp = []
                for p in pts:
                    q = (round(p[0], 1), round(p[1], 1))
                    if not simp or q != simp[-1]:
                        simp.append(q)
                if len(simp) > 2:
                    d += "M" + "L".join(f"{x:g},{y:g}" for x, y in simp) + "Z"
                    xs, ys = [q[0] for q in simp], [q[1] for q in simp]
                    b0 = boxes.get(f, (1e9, 1e9, -1e9, -1e9))
                    boxes[f] = (min(b0[0], min(xs)), min(b0[1], min(ys)), max(b0[2], max(xs)), max(b0[3], max(ys)))
        defs.append(f'<path id="c{f}" d="{d}"/>')
    cols = 4
    rows = (len(peaks) + cols - 1) // cols
    cell_h = chh + 26
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'viewBox="0 0 {cols * (cw + 10)} {rows * cell_h}" width="680" font-family="{SANS}">',
           "<defs>" + "".join(defs) + "</defs>"]
    for i, (name, date, cs) in enumerate(peaks):
        x0, y0 = (i % cols) * (cw + 10), (i // cols) * cell_h
        # each small map is zoomed to its own report's counties (same shapes, own scale)
        bb = [boxes[f] for f in cs if f in boxes]
        bx0, by0 = min(b[0] for b in bb), min(b[1] for b in bb)
        bx1, by1 = max(b[2] for b in bb), max(b[3] for b in bb)
        k = min(cw / max(bx1 - bx0, 1e-6), (chh - 4) / max(by1 - by0, 1e-6))
        out.append(f'<g transform="translate({x0},{y0 + 18})">'
                   f'<text x="0" y="-5" font-size="11" fill="{INK}">{html.escape(name)} · {date}</text>'
                   f'<g transform="scale({k:.4f}) translate({-bx0:.2f},{-by0:.2f})">')
        for f, v in cs.items():
            if f in geoms:
                out.append(f'<use href="#c{f}" xlink:href="#c{f}" fill="#0F2338" fill-opacity="{opacity(v[0] or 0)}" '
                           'stroke="#FFFFFF" stroke-width="0.3" vector-effect="non-scaling-stroke"/>')
        out.append("</g></g>")
    out.append("</svg>")
    return "".join(out)
