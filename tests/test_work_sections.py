"""Research items on /research/ (was /work/) and the per-service worked_example flag.

Research (work.yaml `section: research`) is listed under its own heading and is never a worked example for a service;
a service with `worked_example: false` (services.yaml) never links to an example: no worked-example box on /services/,
and on the home page no service column links to an example and no "Work in public" card is tied to it. Each test builds the site into a temporary copy of the repository, so the working dist/ is never touched.
"""
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py", "site.yaml", "templates", "static", "content",
          "demos/results/osha_audit.json"]


def copy_repo(tmp_path: Path) -> Path:
    for name in NEEDED:
        src = ROOT / name
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copyfile)(src, tmp_path / name)
    return tmp_path


def build(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([BUILD_PYTHON, "build.py"], cwd=root, capture_output=True, text=True)


def _live_examples(root: Path):
    """work.yaml's live, non-research items: {url: question}, plus the services_example item per question."""
    items = yaml.safe_load((root / "content" / "work.yaml").read_text(encoding="utf-8")) or []
    live = {w["url"]: w.get("question", "") for w in items
            if w.get("status") == "live" and w.get("section") != "research" and w.get("url")}
    boxed = {w["question"]: w["url"] for w in items if w.get("services_example") and w["url"] in live}
    return live, boxed


def _between(html: str, start: str, end: str) -> str:
    i = html.index(start)
    return html[i:html.index(end, i)]


def _check_service_links(root: Path, hidden_questions: set):
    """A service with a live example has its box on /services/ linking that example; a hidden service has no box and
    no link to any example, on /services/ or the home page; home columns link only their own question's example."""
    services = yaml.safe_load((root / "content" / "services.yaml").read_text(encoding="utf-8"))["services"]
    assert hidden_questions == {s["question"] for s in services if s.get("worked_example") is False}
    live, boxed = _live_examples(root)

    page = (root / "dist" / "services" / "index.html").read_text(encoding="utf-8")
    for s in services:
        section = _between(page, f'id="{s["slug"]}"', "</section>")
        if s["question"] in hidden_questions:
            assert 'class="example-box"' not in section, s["slug"]             # flag: no worked-example box
            assert not [u for u in live if f'href="{u}"' in section], s["slug"]  # and no link to any example
        elif s["question"] in boxed:
            box = _between(section, 'class="example-box"', "</div>")
            assert f'href="{boxed[s["question"]]}"' in box, s["slug"]
    assert boxed                                                                   # other services keep theirs

    # Home (Phase 2c): a question column links only to a live example for its own question, and a hidden service's
    # column links to none; "Also in the research" links only to live examples (or the newest essay), none tied to
    # a hidden service
    home = (root / "dist" / "index.html").read_text(encoding="utf-8")
    columns = _between(home, 'class="questions"', 'data-block="selected-work"')
    for item in re.findall(r"<li>(.*?)</li>", columns, re.S):
        question = re.search(r'<p class="area-question">(.*?)</p>', item).group(1).replace("&#39;", "'")
        examples = [u for u in live if f'href="{u}"' in item]
        if question in hidden_questions:
            assert not examples, question
        for url in examples:
            assert live[url] == question, (question, url)
    assert any(f'href="{u}"' in columns for u in live)                            # other questions keep theirs
    card = _between(home, 'class="also-list"', "</ul>")
    linked = re.findall(r'<a href="([^"]+)"', card)
    assert linked
    for url in linked:
        if url.startswith("/threshold-effects/"):
            continue                                                              # the newest essay
        assert url in live, url
        assert live[url] not in hidden_questions, url
    return services, boxed


def test_research_section_and_service_links(tmp_path):
    root = copy_repo(tmp_path)
    assert build(root).returncode == 0
    work = (root / "dist" / "research" / "index.html").read_text(encoding="utf-8")
    assert '<h2 id="research-head">Independent research</h2>' in work
    research = work[work.index('id="research-head"'):]
    assert "https://timothydspivey.com/retention-playbook" in research          # listed under Independent research
    finished = work[work.index('id="live-head"'):work.index('id="research-head"')]
    assert "retention-playbook" not in finished                                   # not among service examples
    # 14 Dec: every service, Forecasting & Planning included, has its own worked example
    services, boxed = _check_service_links(root, set())
    assert set(boxed) == {s["question"] for s in services}


def test_hidden_service_links_to_no_example(tmp_path):
    root = copy_repo(tmp_path)
    hidden = "What happens next?"
    s = root / "content" / "services.yaml"
    s.write_text(s.read_text(encoding="utf-8").replace(f'question: "{hidden}"\n', f'question: "{hidden}"\n    worked_example: false\n', 1),
                 encoding="utf-8")
    w = root / "content" / "work.yaml"
    items = w.read_text(encoding="utf-8")
    i = items.index(f'question: "{hidden}"')                                       # its example may not be a home card
    w.write_text(items[:i] + items[i:].replace("  home_card: true\n", "", 1), encoding="utf-8")
    r = build(root)
    assert r.returncode == 0, r.stdout + r.stderr
    _check_service_links(root, {hidden})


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
