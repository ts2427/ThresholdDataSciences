"""The hurricane page's build guard (page_guard.py, 2026-11-28): every blocked term fails the build, ordinary words pass."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import page_guard  # noqa: E402

PAGE = "analysis/when-the-network-goes-dark/index.html"


def sample(text: str) -> str:
    return f"<html><body><article><p>Cell sites in a storm. {text} The views are the author's alone.</p></article></body></html>"


@pytest.mark.parametrize("term", [t for _, terms in page_guard.TERMS for t in terms])
def test_each_blocked_term_fails(term):
    with pytest.raises(SystemExit):
        page_guard.check(PAGE, sample(f"A sentence with {term} in it."))


@pytest.mark.parametrize("term", ["Claude", "employer", "Verizon"])
def test_attributes_and_case_are_checked(term):
    with pytest.raises(SystemExit):
        page_guard.check(PAGE, sample(f'<img alt="a {term.upper()} logo" src="x.png">'))


@pytest.mark.parametrize("word", ["maintain", "aid", "Haiti", "Assistance", "FEMA Individual Assistance", "said",
                                  "detail", "employment", "operators of cable systems", "work for public safety"])
def test_ordinary_words_pass(word):
    page_guard.check(PAGE, sample(f"A sentence about {word}."))  # does not raise


def test_other_pages_are_not_checked():
    page_guard.check("analysis/other/index.html", sample("an AI assistant"))  # does not raise


def test_the_built_page_passes():
    built = ROOT / "dist" / PAGE
    if not built.exists():
        pytest.skip("needs dist/ from python build.py")
    assert page_guard.hits(built.read_text(encoding="utf-8")) == []
