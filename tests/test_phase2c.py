"""Phase 2c (direction D, refined logo): the title, degree and service-area wording, the home page's six blocks,
the logo partial in the header, footer and share images, and the home form's hidden fields.

The site is built once into a temporary copy of the repository, so the working dist/ is never touched.
"""
import html
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import logo  # noqa: E402

BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py",
          "sample_pdf.py", "site.yaml", "templates", "static", "content", "pdf_fonts", "demos/results/osha_audit.json",
          "demos/docs/analysis_plan.md"]
SITE = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
TITLE = "Founder & Principal Data Scientist"
DEGREE = "PhD candidate (ABD) in Business Administration, Business Analytics concentration, University of South Alabama"


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    root = tmp_path_factory.mktemp("phase2c")
    for name in NEEDED:
        src = ROOT / name
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, root / name)
    r = subprocess.run([BUILD_PYTHON, "build.py"], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return root / "dist"


def text(dist: Path, page: str) -> str:
    """The page's visible text, tags removed and entities decoded."""
    raw = (dist / page).read_text(encoding="utf-8")
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)))


def test_title_and_degree_wording(dist):
    assert SITE["author"]["job_title"] == TITLE
    home, about = text(dist, "index.html"), text(dist, "about/index.html")
    assert f"Timothy D. Spivey · {TITLE}" in home
    assert TITLE in about and DEGREE in about
    for t in (home, about):
        assert "Doctoral candidate" not in t and "doctoral training" not in t and "emphasis" not in t
    jsonld = (dist / "about" / "index.html").read_text(encoding="utf-8")
    assert f'"jobTitle": "{TITLE}"' in jsonld


def test_service_area_on_home_and_about(dist):
    area = SITE["service_area"]
    assert area == "Based in Pensacola, Florida; working remotely"
    assert area in text(dist, "index.html") and area in text(dist, "about/index.html")


def test_home_has_exactly_six_blocks_and_no_chart(dist):
    page = (dist / "index.html").read_text(encoding="utf-8")
    main = page[page.index('<main id="main">'):page.index("</main>")]
    blocks = re.findall(r'<section[^>]*data-block="([^"]+)"', main)
    assert blocks == ["hero", "questions", "selected-work", "engagement", "contact"]
    assert len(re.findall(r"<section\b", main)) == 5                      # nothing else in main (press.yaml is empty)
    assert "<footer" in page[page.index("</main>"):]                       # the sixth block
    assert 'class="storm-line"' not in page and 'role="img"' not in main     # no chart on the home page
    for gone in ("output-strip", "latest-head", "standards", "who-head", "closing-band"):
        assert gone not in main, gone


def test_logo_partial_in_header_footer_and_share_images(dist):
    page = (dist / "index.html").read_text(encoding="utf-8")
    header = page[page.index('<header class="site-header">'):page.index("</header>")]
    footer = page[page.index('<footer class="site-footer">'):page.index("</footer>")]
    assert 'aria-label="Threshold Data Sciences, home"' in header
    assert 'class="lockup lockup-b"' in header and 'class="lockup lockup-c"' in header
    assert 'class="lockup lockup-b"' in footer
    rects = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}"' for _, x, y, w, h in logo.MARK)
    for part in (header, footer):                                          # the refined geometry, from logo.py
        assert re.sub(r' fill="[^"]+"/>', "", part).count(rects) >= 1
    assert f"letter-spacing:{logo.b_track_2()}em" in header
    # DATA SCIENCES at 0.42 of THRESHOLD's size, 0.38em, Plex Sans 500 (13 Dec; no width matching)
    size2 = re.search(r'<span class="w2" style="font-size:([\d.]+)px;letter-spacing:([\d.]+)em">', header)
    assert float(size2.group(1)) == round(30 * 0.42, 2) and float(size2.group(2)) == 0.38
    assert 12 <= float(size2.group(1)) <= 13
    assert (ROOT / "static" / "fonts" / "ibm-plex-sans-500.woff2").exists()
    css = (ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert re.search(r"\.lockup-b \.w2 \{[^}]*font-weight: 500", css) and re.search(r"\.lockup-c \.w2 \{[^}]*font-weight: 500", css)
    from PIL import Image
    with Image.open(dist / "static" / "img" / "og" / "page-home.png") as im:
        im = im.convert("RGB")
        assert im.getpixel((5, 5)) == (245, 243, 238)                      # Paper ground
        m = 40 * 1.7 / 64                                                   # draw_lockup_b at (80, 70), size 40
        _, x, y, w, h = logo.MARK[1]
        r, g, b = im.getpixel((int(80 + (x + w / 2) * m), int(70 + (y + h / 2) * m)))
        assert (r, g, b) == (199, 98, 27)                                   # the mark's rise, the only colour


def test_home_form_hidden_fields_match_the_contact_page(dist):
    def hidden(page):
        raw = (dist / page).read_text(encoding="utf-8")
        form = raw[raw.index("<form"):raw.index("</form>")]
        fields = sorted(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', form))
        honey = 'name="_honey"' in form
        action = re.search(r'<form[^>]*action="([^"]+)"', raw).group(1)
        return fields, honey, action
    assert hidden("index.html") == hidden("contact/index.html")
    fields, honey, action = hidden("index.html")
    assert {f for f, _ in fields} == {"_subject", "_captcha", "_next"} and honey
    assert action == SITE["contact_form_action"]
    home = (dist / "index.html").read_text(encoding="utf-8")
    form = home[home.index("<form"):home.index("</form>")]
    for label in ("Name", "Work email", "Organization", "Area of interest", "Project summary"):
        assert re.search(rf"<label>(<span>)?{re.escape(label)}", form), label


def test_services_anchors_including_the_old_predictive_retention_link(dist):
    """Forecasting & Planning replaced the retention service (14 Dec): its section is #forecasting, and old links to
    /services/#predictive-retention still land on it through an empty anchor at the section's start."""
    page = (dist / "services" / "index.html").read_text(encoding="utf-8")
    for anchor in ("impact-evaluation", "data-audit", "forecasting", "ways-in", "predictive-retention"):
        assert f'id="{anchor}"' in page, anchor
    section = page[page.index('id="forecasting"'):]
    assert section.index('id="predictive-retention"') < section.index("Forecasting &amp; Planning")
    assert "Engagement: Forecast Sprint, 3–5 weeks" in section
