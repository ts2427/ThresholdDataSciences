"""site.yaml show_dates (13 Dec): with false, no page shows a date or "Last updated" line except the policy pages
and the hurricane report's pages; ordering, the RSS feed, the sitemap and the JSON-LD keep the dates. With true,
every date shows as before. Each setting is built into its own temporary copy of the repository.
"""
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py",
          "sample_pdf.py", "site.yaml", "templates", "static", "content", "pdf_fonts", "demos/results/osha_audit.json",
          "demos/docs/analysis_plan.md"]
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\b({MONTHS}) \d{{1,2}}, \d{{4}}\b")  # the site's one date format, "December 14, 2026" (14 Dec)
POLICY = ["privacy", "terms", "disclaimer", "accessibility"]


def build(root: Path, show: bool) -> Path:
    for name in NEEDED:
        src = ROOT / name
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, root / name)
    p = root / "site.yaml"
    p.write_text(re.sub(r"^show_dates:.*$", f"show_dates: {'true' if show else 'false'}", p.read_text(encoding="utf-8"),
                        count=1, flags=re.M), encoding="utf-8")
    r = subprocess.run([BUILD_PYTHON, "build.py"], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return root / "dist"


@pytest.fixture(scope="module")
def off(tmp_path_factory):
    return build(tmp_path_factory.mktemp("dates_off"), False)


@pytest.fixture(scope="module")
def on(tmp_path_factory):
    return build(tmp_path_factory.mktemp("dates_on"), True)


def visible(dist: Path, page: str) -> str:
    raw = (dist / page).read_text(encoding="utf-8")
    raw = re.sub(r"<head>.*?</head>|<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw))


def test_dates_off(off):
    for page in ("services/index.html", "research/index.html"):
        assert "Last updated" not in visible(off, page), page
    home = visible(off, "index.html")
    assert not DATE.search(home)
    issue = (off / "threshold-effects" / "no-011" / "index.html").read_text(encoding="utf-8")
    byline = re.search(r'<p class="byline">(.*?)</p>', issue, re.S).group(1)
    assert byline.strip() == "By Timothy D. Spivey"
    analysis = (off / "analysis" / "medicaid-expansion-uninsured" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<p class="byline">(.*?)</p>', analysis, re.S).group(1).strip() == "By Timothy D. Spivey"
    for page in ("threshold-effects/index.html", "research/index.html", "analysis/index.html", "index.html",
                 "about/index.html"):
        main = visible(off, page)
        assert not DATE.search(main), (page, DATE.search(main))
    # kept: the policy pages' own "Last updated" lines and the hurricane report's dates
    for slug in POLICY:
        assert "Last updated" in visible(off, f"{slug}/index.html"), slug
    assert DATE.search(visible(off, "analysis/when-the-network-goes-dark/methods/index.html")) or \
        DATE.search(visible(off, "analysis/when-the-network-goes-dark/index.html"))
    # kept for feeds and search engines
    assert "<pubDate>" in (off / "threshold-effects" / "feed.xml").read_text(encoding="utf-8")
    assert '"datePublished"' in issue
    assert "/threshold-effects/no-011/" in (off / "sitemap.xml").read_text(encoding="utf-8")
    # newest-first ordering still holds without the dates shown
    te = (off / "threshold-effects" / "index.html").read_text(encoding="utf-8")
    numbers = [int(n) for n in re.findall(r'<span class="issue-no">No\. (\d+)</span>', te)]
    assert numbers == sorted(numbers, reverse=True)


def test_dates_on(on):
    # ("Last updated" needs git history, which the temporary copy lacks; the working build shows it on Services
    # and Research when show_dates is true.)
    assert re.search(r'<span class="type-label">Report</span> · <time datetime=',
                     (on / "research" / "index.html").read_text(encoding="utf-8"))
    issue = (on / "threshold-effects" / "no-011" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<p class="byline">By Timothy D\. Spivey ·\s*<time datetime="\d{4}-\d{2}-\d{2}">', issue)
    assert DATE.search(visible(on, "threshold-effects/index.html"))
    assert DATE.search(visible(on, "research/index.html"))
    assert re.search(r'Article · No\. \d{3} · <time datetime=', (on / "index.html").read_text(encoding="utf-8"))
    assert re.search(r", <time datetime=\"\d{4}\">\d{4}</time>", (on / "about" / "index.html").read_text(encoding="utf-8"))
