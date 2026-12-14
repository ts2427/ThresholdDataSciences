"""The "When the Network Goes Dark" report as three pages (4.0.1 redesign, Tim's prompts of 2026-11-29 and 2026-12-01).

Builds the site into a temporary copy (the working dist/ is never touched) and checks: the three pages and their
metadata; the local nav; every 4.0.0 anchor; that every number on the story page is one of the values step 11 recorded
(content/data/hurricane-story.json, each with its results.json or data/derived/ source; the hurricane project's
tests recompute each from its source); every chart's title, description, CSV and PNG, and that the CSV matches what
is drawn; the confidence badges against the rubric; the length limits; the guard terms on all three pages; the
sitemap; and the site-wide button left out on the report pages only. Browser checks (JS on and off, 320 px, focus,
target sizes) are in tests/test_report_browser.py.
"""
import csv
import html as htmllib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import page_guard  # noqa: E402
import report  # noqa: E402

BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py", "site.yaml", "templates", "static",
          "content", "demos/results/osha_audit.json"]
STORY = json.loads((ROOT / "content" / "data" / "hurricane-story.json").read_text(encoding="utf-8"))
OLD_IDS = [ln.strip() for ln in (ROOT / "content" / "data" / "hurricane-anchors-4.0.0.txt").read_text(
    encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
REL = {k: f"analysis/{report.SLUG}/" + ("" if k == "story" else f"{k}/") + "index.html"
       for k in ("story", "explore", "methods")}

# Numbers on the story page that are not data values, each with its reason
CONSTANTS = {
    "5": "the plan's 5% recovery threshold (definition)",
    "34": "wind radius threshold, knots (definition)", "50": "wind radius threshold, knots (definition)",
    "64": "wind radius threshold, knots (definition)",
    "95": "interval level (definition)",
    "0": "P0, the plan's first rule period (label)", "1": "P1 (label)", "2": "P2 (label)", "3": "P3 (label)",
    "2022": "the plan's Question 5, verbatim, and results.json v2_5 page_text ('storms from 2022 on'), stored text",
    "2025": "the plan's Question 5 (2022–2025), chapter_9's headline and the story's question 6 (2024–2025: the rules "
            "that took effect then, MDRI from May 1, 2024 and mandatory DIRS from February 20, 2025), stored text",
    "2024": "chapter_9's headline (the 2024–2025 rules) and the story's question 6, stored text",
    "26": "FCC 26-34, the order's number (a name, not a value)",
    "6": "Finding 6 (label)", "4": "Finding 4 (label)",
}


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    work = tmp_path_factory.mktemp("site")
    for name in NEEDED:
        src, dst = ROOT / name, work / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    subprocess.run([BUILD_PYTHON, "build.py"], cwd=work, check=True, capture_output=True)
    return work / "dist"


@pytest.fixture(scope="module")
def pages(site):
    return {k: (site / rel).read_text(encoding="utf-8") for k, rel in REL.items()}


def text_of(fragment: str) -> str:
    fragment = re.sub(r"(?s)<(script|style|svg)\b.*?</\1>", " ", fragment)
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def numbers(text: str) -> list:
    return [m.group(0).replace(",", "") for m in re.finditer(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text)]


# -------------------------------------------------------------------------------------------------- the pages ----

def test_three_pages_with_unique_titles_and_canonicals(pages):
    titles = {k: re.search(r"<title>(.*?)</title>", p, re.S).group(1).strip() for k, p in pages.items()}
    canon = {k: re.search(r'<link rel="canonical" href="([^"]+)"', p).group(1) for k, p in pages.items()}
    assert len(set(titles.values())) == 3 and len(set(canon.values())) == 3
    for k, p in pages.items():
        assert canon[k].endswith(report.PAGES[k])
        assert '<html lang="en">' in p
        for tag in ('name="description"', 'property="og:title"', 'property="og:description"', 'property="og:image"'):
            assert tag in p, (k, tag)


def test_local_nav_marks_the_current_page(pages):
    for k, p in pages.items():
        nav = re.search(r'<nav class="report-nav" aria-label="Report sections">(.*?)</nav>', p, re.S).group(1)
        assert 'role="tablist"' not in p and 'role="tab"' not in p
        current = re.findall(r'<a href="([^"]+)" aria-current="page">', nav)
        assert current == [report.PAGES[k]], (k, current)
        assert len(re.findall(r"<a ", nav)) == 3


def test_the_site_button_is_left_out_on_the_report_pages_only(site, pages):
    for p in pages.values():
        assert "Request an introductory call" not in p.split("<main", 1)[0]
    services = (site / "services" / "index.html").read_text(encoding="utf-8")
    assert "Request an introductory call" in services.split("<main", 1)[0]
    assert 'id="if-this-were-your-data"' in services  # moved there from the report


def test_sitemap_lists_the_three_pages_and_no_share_page(site):
    xml = (site / "sitemap.xml").read_text(encoding="utf-8")
    for url in report.PAGES.values():
        if url.startswith("/analysis/"):
            assert f"{url}</loc>" in xml, url
    assert "/finding-" not in xml


def test_every_old_anchor_resolves(pages):
    """Without a browser: each 4.0.0 id is on the story page, or the story page sends it (redirect map and a :target
    stub) to an id that exists on its new page."""
    story = pages["story"]
    moved = json.loads(htmllib.unescape(re.search(r'data-moved="([^"]*)"', story).group(1)))
    ids = {k: set(re.findall(r'\bid="([^"]+)"', p)) for k, p in pages.items()}
    for oid in OLD_IDS:
        if oid in ids["story"] and oid not in moved:
            continue
        assert oid in moved, oid
        url = moved[oid]
        page = next((k for k, u in report.PAGES.items() if url.split("#")[0] == u), None)
        assert page, (oid, url)
        if "#" in url and page != "services":
            assert url.split("#")[1] in ids[page], (oid, url)
        assert re.search(rf'<p class="moved" id="{re.escape(oid)}">', story), oid


# ---------------------------------------------------------------------------------------------- the numbers ----

def story_body(story_html: str) -> str:
    """The story page's own text: from the summary to the related-work line, without the moved stubs, the finding
    labels, the mechanism lines (verified quotations, checked in the hurricane project), and the citations."""
    body = story_html.split('class="report-col report-story"', 1)[1].split('<footer class="report-footer"', 1)[0]
    body = body.split(">", 1)[1]  # past the rest of the opening tag (its data-moved map is not text)
    body = re.sub(r'(?s)<div class="moved-stubs">.*?</div>', " ", body)
    body = re.sub(r'(?s)<p class="finding-label">.*?</p>', " ", body)
    body = re.sub(r'(?s)<p class="mechanism">.*?</p>', " ", body)
    body = re.sub(r'(?s)<section class="cite-box".*?</section>', " ", body)
    body = re.sub(r'(?s)<p class="chart-title">.*?</p>', lambda m: m.group(0), body)
    return body


def test_every_story_number_is_a_recorded_value(pages):
    allowed = set(CONSTANTS)
    for v in STORY["values"].values():
        allowed.update(numbers(v["display"]))
    bad = [n for n in numbers(text_of(story_body(pages["story"]))) if n not in allowed]
    assert bad == [], f"numbers on the story page with no recorded source: {sorted(set(bad))}"


def test_every_recorded_value_names_its_source():
    for key, v in STORY["values"].items():
        src = v["source"] if isinstance(v["source"], list) else [v["source"]]
        assert src and all(s.startswith(("results.json:", "data/derived/", "docs/", "story.py:", "denominator"))
                           for s in src), key


def test_header_and_footer_dates_come_from_the_switches(pages):
    for p in pages.values():
        eyebrow = text_of(re.search(r'(?s)<p class="report-eyebrow">.*?</p>', p).group(0))
        assert f"Version {STORY['version']}" in eyebrow
        assert re.search(rf'datetime="{STORY["published"]}"', p) and re.search(rf'datetime="{STORY["updated"]}"', p)


# ----------------------------------------------------------------------------------------------- the charts ----

def charts(story_html: str) -> list:
    return re.findall(r'(?s)<figure class="report-figure">.*?</figure>', story_html)


def test_every_chart_has_title_desc_csv_and_png(site, pages):
    figs = charts(pages["story"])
    assert len(figs) == sum(1 for f in STORY["findings"] if f.get("chart"))
    for fig in figs:
        assert re.search(r'<p class="chart-title">[^<]+</p>', fig)
        for svg in re.findall(r"(?s)<svg\b.*?</svg>", fig):
            assert 'role="img"' in svg
            t = re.search(r'<title id="([^"]+)">([^<]+)</title>', svg)
            d = re.search(r'<desc id="([^"]+)">([^<]+)</desc>', svg)
            assert t and d and f'aria-labelledby="{t.group(1)} {d.group(1)}"' in svg
            assert re.search(r"\d", d.group(2)), "the description states the key values"
        csv_href = re.search(r'<a href="(/static/data/hurricane-story-[a-z]+\.csv)">CSV</a>', fig).group(1)
        png_href = re.search(r'<a href="(/static/img/report/hurricane-story-[a-z]+\.png)">PNG</a>', fig).group(1)
        assert (site / csv_href.lstrip("/")).stat().st_size > 0
        assert (site / png_href.lstrip("/")).stat().st_size > 1000


def test_each_chart_draws_its_csv(site, pages):
    """Every percentage or count drawn as a label is a value of the chart's CSV (to the shown precision)."""
    for fig in charts(pages["story"]):
        name = re.search(r"hurricane-story-([a-z]+)\.csv", fig).group(1)
        with open(site / "static" / "data" / f"hurricane-story-{name}.csv", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        vals = set()
        for r in rows:
            for k, v in r.items():
                try:
                    x = float(v)
                except ValueError:
                    continue
                vals.update({f"{x:.1f}", f"{x:,.0f}", f"{x:g}", f"{int(x):,}" if x == int(x) else ""})
        svg = re.findall(r"(?s)<svg\b.*?</svg>", fig)[0]
        labels = [htmllib.unescape(t) for t in re.findall(r"<text[^>]*>([^<]+)</text>", svg)]
        drawn = [m for t in labels for m in re.findall(r"\d[\d,]*\.\d%|\b\d{2,3}(?:,\d{3})?\b(?!%)", t)]
        ticks = {"10", "20", "30", "40", "25", "50", "75", "100", "12", "14", "34", "64"}  # axes; wind thresholds
        bad = [d for d in drawn if d.rstrip("%") not in vals and d not in ticks]
        assert bad == [], (name, bad)


def test_chart_colours_keep_three_to_one():
    import report_charts as rc
    for colour in (rc.BLUE, rc.AMBER, rc.GREY, rc.DARK):
        assert rc.contrast(colour, rc.PAPER) >= 3, colour
    assert rc.contrast(rc.INK, rc.PAPER) >= 4.5 and rc.contrast(rc.MUTED, rc.PAPER) >= 4.5


# ------------------------------------------------------------------------------------------ badges and limits ----

def test_confidence_badges_match_the_rubric(pages):
    levels = {lab: meter for lab, meter, _ in STORY["rubric"]["levels"]}
    badges = re.findall(r'(?s)<p class="confidence">Confidence: <strong>(\w+)</strong>\s*<span aria-hidden="true" '
                        r'class="meter">([^<]+)</span>\s*·\s*(.*?)·\s*<a href="[^"]+#confidence">', pages["story"])
    assert len(badges) == len(STORY["findings"])
    for label, meter, basis in badges:
        assert label in levels and meter == levels[label]
        assert text_of(basis), "every badge shows its basis"
    methods = pages["methods"]
    assert 'id="confidence"' in methods and STORY["rubric"]["note"] in htmllib.unescape(methods)


def test_lengths():
    words = lambda s: len(s.split())  # noqa: E731
    assert words(STORY["summary"]) <= 60
    assert words(STORY["how_made"]) <= 80
    assert words(STORY["asks"]["question"]) + sum(words(q) for q, _ in STORY["asks"]["items"]) <= 70
    for t in STORY["tiles"]:
        assert len(t["heading"]) <= 45 and len(t["figure"]) <= 14 and len(t["label"]) <= 50, t
    for f in STORY["findings"]:
        assert words(f["headline"]) <= 20, f["headline"]


def test_subtitle_length(pages):
    sub = text_of(re.search(r'(?s)<p class="report-subtitle">.*?</p>', pages["story"]).group(0))
    assert len(sub) <= 140


# ----------------------------------------------------------------------------------------------- the guard ----

SIZE_PHRASES = re.compile(r"\b(largest|biggest|top (two|three|four)|big (three|four)|leading|dominant)\b"
                          r"[^.]{0,30}\b(providers?|carriers?|compan(y|ies)|operators?|networks?)\b", re.I)


def test_no_guarded_terms_on_any_report_page(pages):
    for k, p in pages.items():
        assert page_guard.hits(p) == [], k
        assert not SIZE_PHRASES.search(page_guard.page_text(p)), k


def test_every_report_page_is_guarded():
    for rel in REL.values():
        assert rel in page_guard.GUARDED


# --------------------------------------------------------------------------------------- version and links ----

def test_no_data_repository_link_targets_a_branch(pages):
    for p in pages.values():
        refs = set(re.findall(r"when-the-network-goes-dark-data/(?:tree|blob)/([^/\"#]+)", p))
        assert report.DATA_REF in refs and all(re.fullmatch(r"v\d+\.\d+\.\d+", r) for r in refs), refs
    assert report.DATA_VERSION_TAGGED is True


# Data repository links that may target a tag other than the current one (DATA_REF): (tag, path) -> reason. Every
# other repository link on the three pages must target DATA_REF. Added in 5.0.0 (docs/open_items.md, item 1): the 4.0.0
# and 4.0.1 checks looked for the current tag and for branches, not for other tags, and missed a v3.2.0 link.
OTHER_VERSION_LINKS = {
    # the context tables as added: the link text says "the version that added the context tables" (step 11)
    ("v3.2.0", "data/analysis/context"): "the version that added the context tables",
}


def test_every_repository_link_targets_the_current_version_or_is_allowlisted(pages):
    seen = set()
    for name, p in pages.items():
        for ref, path in re.findall(r"when-the-network-goes-dark-data/(?:tree|blob)/([^/\"#]+)/?([^\"#]*)", p):
            if ref != report.DATA_REF:
                assert (ref, path.rstrip("/")) in OTHER_VERSION_LINKS, f"{name}: {ref}/{path} is not {report.DATA_REF}"
                seen.add((ref, path.rstrip("/")))
    assert seen == set(OTHER_VERSION_LINKS), f"allowlist entries no longer on any page: {set(OTHER_VERSION_LINKS) - seen}"


def test_the_cited_doi_names_its_own_version(pages):
    """4.0.1 is cited by 4.0.0's DOI until Zenodo mints 4.0.1's: the citation names 4.0.0, never 4.0.1, with it."""
    import yaml
    y = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
    doi, v = y.get("hurricane_version_doi"), str(y.get("hurricane_version_doi_version") or "")
    if not doi:
        pytest.skip("no version DOI set")
    t = htmllib.unescape(pages["story"])
    for m in re.finditer(r"\(Version ([\d.]+)\) \[Data set\]\. Zenodo\. https://doi\.org/([\w./]+)", t):
        if m.group(2) == doi:
            assert m.group(1) == (v or STORY["version"])


def test_methods_sections_in_order(pages):
    ids = re.findall(r'<section class="methods-section" aria-labelledby="([^"]+)">', pages["methods"])
    assert ids == [sid for sid, _, _ in report.METHODS]
    for n in range(1, 7):
        assert f'id="finding-{n}-details"' in pages["methods"]
    for q in STORY["plan_questions"]:
        assert re.sub(r"\*\*(.+?)\*\*", r"\1", q) in text_of(pages["methods"])


def test_added_after_plan_marks(pages):
    for n in (5, 6):
        block = re.search(rf'(?s)<details class="finding-details" id="finding-{n}-details"><summary>.*?</summary>',
                          pages["methods"]).group(0)
        assert "Added after the plan" in block, n


def test_the_coverage_text_names_the_pacific_basin(pages):
    t = text_of(pages["methods"])
    assert "Pacific basin, out of scope for region" in t
    assert "Guam governor's request" in t
    assert "20 are other hazards" not in t
