"""Phase 2 practice details: the sample PDF, the About headshot (set and empty) and the hidden newsletter form.

Each test builds the site into a temporary copy of the repository, so the working dist/ is never touched.
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py", "sample_pdf.py", "site.yaml",
          "templates", "static", "content", "pdf_fonts", "demos/results/osha_audit.json", "demos/docs/analysis_plan.md"]


def build(tmp_path: Path, edit=None) -> Path:
    for name in NEEDED:
        src = ROOT / name
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, tmp_path / name)
    if edit:
        p = tmp_path / "site.yaml"
        p.write_text(edit(p.read_text(encoding="utf-8")), encoding="utf-8")
    r = subprocess.run([BUILD_PYTHON, "build.py"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return tmp_path / "dist"


def setting(text: str, key: str, value: str) -> str:
    return re.sub(rf'^{key}:.*$', f'{key}: "{value}"', text, count=1, flags=re.M)


def person(html: str) -> dict:
    graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))["@graph"]
    return next(n for n in graph if n["@type"] == "Person")


def test_sample_pdf_and_headshot_set(tmp_path):
    dist = build(tmp_path)
    pdf = dist / "static" / "samples" / "sample-analysis-plan.pdf"
    assert pdf.exists() and pdf.read_bytes().startswith(b"%PDF") and pdf.stat().st_size < 1_000_000
    pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
    sample = (dist / "sample-analysis-plan" / "index.html").read_text(encoding="utf-8")
    assert f"Download the sample analysis plan (PDF, {pages} pages)" in sample
    assert 'href="/static/samples/sample-analysis-plan.pdf"' in sample
    for page in ("services/index.html", "how-i-work/index.html", "research/index.html"):   # each links the sample page
        assert 'href="/sample-analysis-plan/"' in (dist / page).read_text(encoding="utf-8"), page
    about = (dist / "about" / "index.html").read_text(encoding="utf-8")
    assert 'alt="Timothy D. Spivey"' in about and "headshot-400.jpg 400w" in about and 'width="800" height="800"' in about
    assert person(about)["image"].endswith("/static/img/headshot-800.jpg")
    for page in dist.rglob("*.html"):                                            # /about/ only
        if page.parent.name != "about":
            assert "headshot-800.jpg\"" not in page.read_text(encoding="utf-8").split("application/ld+json")[0], page


def test_headshot_empty_and_newsletter(tmp_path):
    dist = build(tmp_path, lambda t: setting(t, "about_headshot", ""))
    about = (dist / "about" / "index.html").read_text(encoding="utf-8")
    assert "<img" not in about.split("<main", 1)[1] and "no-photo" in about
    assert "image" not in person(about)
    for page in dist.rglob("*.html"):                                            # newsletter_action is empty
        assert 'class="newsletter"' not in page.read_text(encoding="utf-8"), page


def test_newsletter_shows_when_configured(tmp_path):
    dist = build(tmp_path, lambda t: setting(t, "newsletter_action", "https://example.invalid/subscribe"))
    for page in (dist / "threshold-effects" / "index.html", next((dist / "threshold-effects").glob("no-*/index.html"))):
        html = page.read_text(encoding="utf-8")
        assert 'action="https://example.invalid/subscribe"' in html
        assert '<label for="nl-email">Get new issues of Threshold Effects by email</label>' in html
