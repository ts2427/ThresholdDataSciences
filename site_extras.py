"""Phase 2b (direction C) build helpers, kept out of build.py so its changes stay small.

- recovery_chart(): the home hero's chart, an inline SVG drawn from static/data/hurricane-story-recovery.csv
  (read-only here; it is written by the hurricane report's release) and the storm years in
  static/data/hurricane-story-peaks.csv. A missing CSV stops the build: never an empty chart.
- latest_items(): the home page's "Latest" list, newest first, from issues, dated analysis pages and the dataset release.
- last_updated(): the latest commit date of a page's content files (None on a shallow clone, where git dates are wrong).
- plan_contents(): the sample analysis plan's own section headings, with their page numbers in the PDF.
- og_card(): a 1200x630 share image (Ink, white mark and name, the page title in Source Serif 4, an orange step).
"""
import csv
import re
import subprocess
from html import escape
from pathlib import Path

W, H = 560, 340
X0, X1, Y0, Y1 = 44, 544, 300, 16      # plot area: x for days 0..14, y for 0..100 %
DAYS = 14
LINE = "rgba(255,255,255,0.55)"
GRID = "rgba(255,255,255,0.12)"
LABEL = "rgba(255,255,255,0.7)"
SIGNAL = "#C7621B"
FONT = "IBM Plex Sans, sans-serif"


def _x(day: float) -> float:
    return X0 + (X1 - X0) * day / DAYS


def _y(pct: float) -> float:
    return Y0 - (Y0 - Y1) * pct / 100


def recovery_chart(recovery_csv: Path, peaks_csv: Path, study_url: str) -> dict:
    """Return {"svg", "caption_html", "n_storms", "n_lines", "years"} for the hero chart."""
    if not recovery_csv.exists():
        raise SystemExit(f"BUILD FAILED: the home chart's data is missing: {recovery_csv}. "
                         "It comes with the hurricane report's release (static/data/); the home page is not built "
                         "with an empty chart.")
    series: dict = {}
    with recovery_csv.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            series.setdefault(row["storm"], []).append((float(row["days_since_peak"]), float(row["restored_pct"])))
    years = {}
    if peaks_csv.exists():
        with peaks_csv.open(encoding="utf-8") as f:
            years = {row["storm"]: int(row["year"]) for row in csv.DictReader(f)}
    storm_years = [years[s] for s in series if s in years]
    if len(storm_years) != len(series):
        raise SystemExit("BUILD FAILED: hurricane-story-peaks.csv lacks a year for a storm in the recovery CSV.")
    y_lo, y_hi = min(storm_years), max(storm_years)

    parts = []
    for pct in (0, 25, 50, 75, 100):
        y = _y(pct)
        parts.append(f'<line x1="{X0}" x2="{X1}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{X0 - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="12" fill="{LABEL}" '
                     f'font-family="{FONT}">{pct}%</text>')
    y50 = _y(50)
    parts.append(f'<line x1="{X0}" x2="{X1}" y1="{y50:.1f}" y2="{y50:.1f}" stroke="{SIGNAL}" stroke-width="2" '
                 'stroke-dasharray="6 5"/>')
    parts.append(f'<text x="{X1}" y="{y50 - 8:.1f}" text-anchor="end" font-size="12" font-weight="600" fill="#FFFFFF" '
                 f'font-family="{FONT}">Half restored</text>')
    n_lines = 0
    for storm, pts in series.items():
        pts = sorted(p for p in pts if 0 <= p[0] <= DAYS)          # clipped to 0..14 days
        if len(pts) < 2:
            continue
        n_lines += 1
        coords = " ".join(f"{_x(d):.1f},{_y(max(0.0, min(100.0, v))):.1f}" for d, v in pts)
        parts.append(f'<polyline class="storm-line" data-storm="{escape(storm)}" points="{coords}" fill="none" '
                     f'stroke="{LINE}" stroke-width="1.6" stroke-linejoin="round"/>')
    for day in range(0, DAYS + 1, 2):
        parts.append(f'<text x="{_x(day):.1f}" y="320" text-anchor="middle" font-size="12" fill="{LABEL}" '
                     f'font-family="{FONT}">{day}</text>')
    parts.append(f'<text x="{(X0 + X1) / 2:.1f}" y="338" text-anchor="middle" font-size="12" fill="{LABEL}" '
                 f'font-family="{FONT}">Days after the peak</text>')
    n = len(series)
    label = (f"Line chart: share of peak cell-site outages restored in the days after the peak, one line for each "
             f"of {n} Gulf and Southeast hurricanes, {y_lo} to {y_hi}, from 0 to {DAYS} days. A dashed line marks "
             "half restored.")
    svg = (f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{escape(label)}">'
           + "".join(parts) + "</svg>")
    caption = (f"Share of peak cell-site outages restored, one line per hurricane: {n} Gulf and Southeast storms, "
               f"{y_lo}–{y_hi}. From <a href=\"{escape(study_url)}\">When the Network Goes Dark</a>, an open study "
               "and dataset.")
    return {"svg": svg, "caption_html": caption, "n_storms": n, "n_lines": n_lines, "years": (y_lo, y_hi)}


def latest_items(issues, analysis, dataset_item, fmt_date, limit=4):
    """The newest dated items across the site: (iso date, type, title, url, display date), newest first."""
    items = [{"iso": i["iso_date"], "type": "Essay", "title": i["title"], "url": i["url"]} for i in issues]
    for p in analysis:
        if p.get("iso_date"):
            items.append({"iso": p["iso_date"], "type": "Study" if p.get("report") else "Analysis",
                          "title": p["title"], "url": p["url"]})
    if dataset_item:
        items.append(dataset_item)
    items.sort(key=lambda it: it["iso"], reverse=True)
    for it in items:
        it["display"] = fmt_date(it["iso"])
    return items[:limit]


def last_updated(repo: Path, paths) -> str | None:
    """ISO date of the latest commit touching any of `paths`; None when git is unavailable or the clone is shallow."""
    try:
        shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=repo, capture_output=True,
                                 text=True, check=True).stdout.strip()
        if shallow != "false":
            return None
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", *[str(p) for p in paths]], cwd=repo,
                             capture_output=True, text=True, check=True).stdout.strip()
        return out or None
    except (OSError, subprocess.CalledProcessError):
        return None


def plan_contents(plan_md: Path, sections) -> list:
    """The plan's own '##' headings in order, in its own words (Markdown emphasis removed, as in the PDF), each with
    the PDF page it starts on from `sections` [(text, page)] (sample_pdf.SECTIONS)."""
    heads, in_code = [], False
    for line in plan_md.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            heads.append({"text": re.sub(r"[*`]", "", m.group(1)), "page": None})
    pages = dict(sections or [])
    for h in heads:
        h["page"] = pages.get(h["text"])
    return heads


def og_card(out: Path, title: str, serif_ttf: Path, sans_ttf: Path) -> None:
    """A 1200x630 PNG: Ink ground, the mark and name in white, the title in Source Serif 4, an orange step."""
    from PIL import Image, ImageDraw, ImageFont
    ink, white, signal = (15, 35, 56), (255, 255, 255), (199, 98, 27)
    img = Image.new("RGB", (1200, 630), ink)
    d = ImageDraw.Draw(img)
    s = 72 / 64                                   # the mark: 64-unit viewBox at 72 px
    ox, oy = 80, 70
    d.rectangle([ox + 2 * s, oy + 41 * s, ox + 29 * s, oy + 48 * s], fill=white)
    d.rectangle([ox + 29 * s, oy + 16 * s, ox + 36 * s, oy + 48 * s], fill=signal)
    d.rectangle([ox + 36 * s, oy + 16 * s, ox + 62 * s, oy + 23 * s], fill=white)
    d.text((ox + 92, oy + 18), "Threshold Data Sciences", font=ImageFont.truetype(str(sans_ttf), 34), fill=white)
    font = ImageFont.truetype(str(serif_ttf), 68)
    words, lines, line = title.split(), [], ""
    for w in words:
        trial = f"{line} {w}".strip()
        if d.textlength(trial, font=font) <= 1040 or not line:
            line = trial
        else:
            lines.append(line)
            line = w
    lines.append(line)
    y = 230
    for ln in lines[:3]:
        d.text((80, y), ln, font=font, fill=white)
        y += 84
    # the step: a flat line, one orange rise, a flat line
    d.rectangle([80, 556, 700, 562], fill=white)
    d.rectangle([696, 520, 704, 562], fill=signal)
    d.rectangle([700, 520, 1120, 526], fill=white)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)


def engagement_steps(how_md: Path) -> list:
    """The five steps of "How an engagement runs" in how-i-work.md: [{"name", "line"}], in the file's own words.
    The line is the step's text with Markdown line wrapping undone and its first letter capitalised."""
    text = how_md.read_text(encoding="utf-8")
    sec = text.split("## How an engagement runs", 1)[1].split("\n## ", 1)[0]
    steps = []
    for m in re.finditer(r"^\d+\.\s+\*\*(.+?)\*\*\s+—\s+(.+?)(?=^\d+\.\s|\Z)", sec, re.M | re.S):
        line = re.sub(r"\s+", " ", m.group(2)).strip()
        steps.append({"name": m.group(1), "line": line[:1].upper() + line[1:]})
    if len(steps) != 5:
        raise SystemExit(f"BUILD FAILED: how-i-work.md lists {len(steps)} engagement steps; the diagram expects 5.")
    return steps
