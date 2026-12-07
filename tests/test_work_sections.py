"""Research items on /work/ and the per-service worked_example flag.

Research (work.yaml `section: research`) is listed under its own heading and is never a worked example for a service;
a service with `worked_example: false` (services.yaml) shows no "See a worked example" link on the home or services
pages. Each test builds the site into a temporary copy of the repository, so the working dist/ is never touched.
"""
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site.yaml", "templates", "static", "content",
          "demos/results/osha_audit.json"]
LINK = re.compile(r'See a worked example<span class="visually-hidden"> for “([^”]*)”')


def copy_repo(tmp_path: Path) -> Path:
    for name in NEEDED:
        src = ROOT / name
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, tmp_path / name)
    return tmp_path


def build(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([BUILD_PYTHON, "build.py"], cwd=root, capture_output=True, text=True)


def test_research_section_and_hidden_service_link(tmp_path):
    root = copy_repo(tmp_path)
    assert build(root).returncode == 0
    work = (root / "dist" / "work" / "index.html").read_text(encoding="utf-8")
    assert '<h2 id="research-head">Research</h2>' in work
    research = work[work.index('id="research-head"'):]
    assert "https://timothydspivey.com/retention-playbook" in research          # listed under Research
    finished = work[work.index('id="live-head"'):work.index('id="research-head"')]
    assert "retention-playbook" not in finished                                   # not among service examples
    services = {m for m in re.findall(r'^\s*question: "([^"]+)"', (root / "content" / "services.yaml").read_text(encoding="utf-8"), re.M)}
    hidden = "What happens next?"
    assert hidden in services
    for page in ("index.html", "services/index.html"):
        linked = set(LINK.findall((root / "dist" / page).read_text(encoding="utf-8")))
        assert hidden not in linked, page                                          # flag: no worked-example link
        assert linked, page                                                        # other services keep theirs


def test_research_item_cannot_claim_a_service(tmp_path):
    root = copy_repo(tmp_path)
    p = root / "content" / "work.yaml"
    s = p.read_text(encoding="utf-8")
    p.write_text(s.replace("  section: research", '  question: "What happens next?"\n  section: research', 1), encoding="utf-8")
    r = build(root)
    assert r.returncode != 0 and "research item" in (r.stdout + r.stderr)


def test_home_card_for_a_hidden_service_stops_the_build(tmp_path):
    root = copy_repo(tmp_path)
    p = root / "content" / "services.yaml"
    s = p.read_text(encoding="utf-8")
    # hide a service that has a home_card example ("Can you trust the number?")
    p.write_text(re.sub(r'(question: "Can you trust the number\?"\n)', r'\1    worked_example: false\n', s, count=1),
                 encoding="utf-8")
    w = root / "content" / "work.yaml"
    if "home_card: true" not in w.read_text(encoding="utf-8"):
        return                                                                     # nothing to guard yet
    r = build(root)
    assert r.returncode != 0 and "worked_example: false" in (r.stdout + r.stderr)
