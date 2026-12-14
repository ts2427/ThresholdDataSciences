"""Re-running site_pages/render_pages.py reproduces the committed Medicaid and OSHA analysis pages and their figure
CSVs exactly, so a regeneration can never quietly undo a wording fix made on the site.

The pages render from the committed results/*.json and results/figures/*.csv. The one input that is not published,
data/interim/osha_resolved.csv, supplies only the OSHA page's two yearly report counts; the test passes the two
figures the page states (2019 and 2020) instead, and checks that they appear on the page.
"""
from pathlib import Path

import pytest

import site_pages.render_pages as rp

SITE = Path(__file__).resolve().parents[2]
PAGES = ["medicaid-expansion-uninsured.md", "osha-severe-injury-reports-audit.md"]
CSVS = ["medicaid-event-study.csv", "medicaid-naive-vs-careful.csv", "osha-employer-waterfall.csv"]
OSHA_YEARS = {2019: 11065, 2020: 8908}  # from the unpublished interim file, as the committed page states them


def text(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    out = tmp_path_factory.mktemp("render")
    (out / "analysis").mkdir()
    (out / "data").mkdir()
    saved = rp.ANALYSIS, rp.DATA
    rp.ANALYSIS, rp.DATA = out / "analysis", out / "data"
    try:
        rp.demo_a()
        rp.demo_b(year_counts=OSHA_YEARS)
        bad = rp.apply_verification()
    finally:
        rp.ANALYSIS, rp.DATA = saved
    assert not any(bad.values()), bad
    return out


@pytest.mark.parametrize("page", PAGES)
def test_rendered_page_matches_the_committed_page(rendered, page):
    assert text(rendered / "analysis" / page) == text(SITE / "content" / "analysis" / page)


@pytest.mark.parametrize("name", CSVS)
def test_rendered_figure_data_matches_the_committed_csv(rendered, name):
    assert text(rendered / "data" / name) == text(SITE / "content" / "data" / name)


def test_osha_year_counts_are_the_pages_own():
    page = text(SITE / "content" / "analysis" / "osha-severe-injury-reports-audit.md")
    assert "11,065 in 2019 to 8,908 in 2020" in page
