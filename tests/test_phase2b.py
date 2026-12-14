"""Phase 2b (direction C): the hero chart, "Latest", the sample page's contents, the JSON-LD and the share images.

The site is built once into a temporary copy of the repository, so the working dist/ is never touched.
"""
import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py", "sample_pdf.py",
          "site.yaml", "templates", "static", "content", "pdf_fonts", "demos/results/osha_audit.json",
          "demos/docs/analysis_plan.md"]
MAIN_PAGES = ["index.html", "services/index.html", "about/index.html", "research/index.html", "how-i-work/index.html",
              "sample-analysis-plan/index.html"]


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("phase2b")
    for name in NEEDED:
        src = ROOT / name
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, root / name)
    r = subprocess.run([BUILD_PYTHON, "build.py"], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return root / "dist"


def read(dist: Path, page: str) -> str:
    return (dist / page).read_text(encoding="utf-8")


def graph(html: str) -> list:
    block = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
    return json.loads(block)["@graph"]                                         # raises if the JSON is invalid


def test_chart_draws_one_line_per_storm_with_enough_points(dist):
    series = {}
    with (ROOT / "static" / "data" / "hurricane-story-recovery.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if 0 <= float(row["days_since_peak"]) <= 14:
                series.setdefault(row["storm"], []).append(row)
    expected = sorted(s for s, pts in series.items() if len(pts) >= 2)
    page = read(dist, "research/index.html")                                    # Phase 2c: Research, not home
    drawn = sorted(re.findall(r'class="storm-line" data-storm="([^"]+)"', page))
    assert drawn == expected
    storms = {row["storm"] for row in csv.DictReader((ROOT / "static" / "data" / "hurricane-story-recovery.csv")
                                                       .open(encoding="utf-8"))}
    assert (f"one line for each of the {len(expected)} storms with at least two reports in that window, out of "
            f"{len(storms)} Gulf and Southeast hurricanes") in page
    assert 'role="img"' in page and "Half restored" in page and "Days after the peak" in page
    assert 'class="storm-line"' not in read(dist, "index.html")


def test_chart_fails_the_build_without_its_csv(tmp_path):
    for name in NEEDED:
        src = ROOT / name
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, tmp_path / name)
    (tmp_path / "static" / "data" / "hurricane-story-recovery.csv").unlink()
    r = subprocess.run([BUILD_PYTHON, "build.py"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode != 0 and "restoration chart's data is missing" in (r.stdout + r.stderr)


def test_also_in_the_research_lists_the_briefs_and_the_newest_issue(dist):
    """Phase 2c: the home page's "Also in the research" card replaces "Latest": the briefs from work.yaml, then the
    newest non-draft Threshold Effects issue as "Article · <date>"."""
    items = yaml.safe_load((ROOT / "content" / "work.yaml").read_text(encoding="utf-8"))
    briefs = [w["url"] for w in items if w.get("format") == "Brief" and w.get("status") == "live"
              and not w.get("draft")]                      # draft items are hidden (build.py load_work)
    issues = []
    for p in (ROOT / "content" / "threshold-effects").glob("*.md"):
        meta = yaml.safe_load(p.read_text(encoding="utf-8-sig").split("---", 2)[1])
        if not meta.get("draft"):
            issues.append((int(meta["number"]), meta))
    newest = max(issues, key=lambda x: x[0])[1]
    card = read(dist, "index.html")
    card = card[card.index('class="also-list"'):]
    card = card[:card.index("</ul>")]
    links = re.findall(r'<a href="([^"]+)">', card)
    assert links == briefs + [f"/threshold-effects/no-{int(newest['number']):03d}/"]
    site = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
    if site.get("show_dates", True):                                       # the date shows only when dates are on
        assert re.search(r'Article · <time datetime="\d{4}-\d{2}-\d{2}">\d{1,2} [A-Z][a-z]+ \d{4}</time>', card)
    else:
        assert '<span class="m">Article</span>' in card and "<time" not in card


def test_sample_page_contents_match_the_plan_headings(dist):
    plan = (ROOT / "demos" / "docs" / "analysis_plan.md").read_text(encoding="utf-8")
    headings = [re.sub(r"[*`]", "", h) for h in re.findall(r"^##\s+(.+?)\s*$", plan, re.M)]
    page = read(dist, "sample-analysis-plan/index.html")
    import html
    listed = [html.unescape(t) for t in re.findall(r'<span class="sc-title">(.*?)</span>', page)]
    assert listed == headings
    pages = [int(p) for p in re.findall(r'<span class="pg">page (\d+)</span>', page)]
    assert len(pages) == len(headings) and pages == sorted(pages)
    assert "Demonstration · public data · not client work" in page


def test_jsonld_is_valid_and_profiles_match_site_yaml(dist):
    site = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
    profiles = {site["author"][k] for k in ("linkedin", "orcid", "scholar", "personal_site")}
    for page in ("index.html", "about/index.html", "how-i-work/index.html"):
        nodes = graph(read(dist, page))
        org = next(n for n in nodes if n["@type"] == "Organization")
        person = next(n for n in nodes if n["@type"] == "Person")
        assert org["name"] and org["url"] and org["logo"] and org["email"] and org["founder"]["@id"] == person["@id"]
        assert person["name"] and person["jobTitle"] and set(person["sameAs"]) == profiles
        if site.get("about_headshot"):
            assert person["image"].endswith(site["about_headshot"])
    faq = next(n for n in graph(read(dist, "how-i-work/index.html")) if n["@type"] == "FAQPage")
    assert len(faq["mainEntity"]) >= 3 and all(q["acceptedAnswer"]["text"] for q in faq["mainEntity"])


def test_each_main_page_has_its_own_share_image(dist):
    from PIL import Image
    seen = set()
    for page in MAIN_PAGES:
        html = read(dist, page)
        img = re.search(r'<meta property="og:image" content="[^"]*?(/static/img/og/[^"]+)"', html).group(1)
        assert img not in seen, page
        seen.add(img)
        assert '<meta property="og:image:width" content="1200">' in html
        assert '<meta property="og:image:height" content="630">' in html
        assert re.search(r'<meta property="og:image:alt" content="[^"]+">', html)
        with Image.open(dist / img.lstrip("/")) as im:
            assert im.size == (1200, 630)
