"""Pipeline charts publish correctly in a Threshold Effects issue (15 Dec 2026).

The fixtures in tests/fixtures/te_pipeline/ are the research pipeline's figure specs and rows files for the
2026-12-15 trust brief: derived results only (monthly changes, growth rates, revisions, flags), no raw FRED data.

The test builds a temporary, draft-free issue in a temporary content directory (nothing is added to content/, so no
live page changes), with both figures in its front matter, and renders it with the site's real functions:
load_issues() (which runs _process_figures) and the issue.html template.

    python -m pytest tests/test_te_pipeline_figures.py     (from the site root)
"""
import html
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "te_pipeline"
NOTICE = "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis."
ISSUE = 999


def _figures():
    """The pipeline's specs as front-matter figures, with the rows CSVs under their te-<issue>- names."""
    figs = []
    for name in ("1_PAYEMS", "2_GDPC1"):
        spec = json.loads((FIX / f"{name}_figure.json").read_text(encoding="utf-8"))
        spec["data"] = f"te-no-{ISSUE:03d}-{spec['data']}"
        spec["verified"] = True
        spec["data_public"] = True
        figs.append(spec)
    return figs


@pytest.fixture
def issue_page(tmp_path, monkeypatch):
    content = tmp_path / "content"
    (content / "threshold-effects").mkdir(parents=True)
    (content / "data").mkdir()
    figs = _figures()
    for name, fig in zip(("1_PAYEMS", "2_GDPC1"), figs):
        shutil.copy(FIX / f"{name}_figure_rows.csv", content / "data" / fig["data"])
    meta = {"number": ISSUE, "title": "Test issue for pipeline figures", "category": "Measurement",
            "date": "2026-12-21", "summary": "A temporary issue that only this test builds.", "figures": figs}
    body = "\n\n".join(["Before the first chart.", f"[figure:{figs[0]['id']}]", "Between the charts.",
                        f"[figure:{figs[1]['id']}]", "After."])
    (content / "threshold-effects" / f"no-{ISSUE:03d}.md").write_text(
        "---\n" + yaml.safe_dump(meta, allow_unicode=True, sort_keys=False) + "---\n\n" + body + "\n",
        encoding="utf-8")
    monkeypatch.setattr(build, "CONTENT", content)
    monkeypatch.setattr(build, "DATA_DIR", content / "data")
    monkeypatch.setattr(build, "_public_csvs", set())
    monkeypatch.setattr(build, "_unverified_figures", [])
    issues, drafts = build.load_issues()
    assert drafts == [] and len(issues) == 1
    issue = issues[0]
    page = build.env.get_template("issue.html").render(
        site=build.SITE, jsonld=build.jsonld_graph(build.article_node(issue, in_series=True)), issue=issue,
        newer=None, older=None, related=[], page_url=issue["url"], og_image=f"/static/img/og/{issue['slug']}.png")
    return {"page": page, "figs": figs, "issue": issue}


def _figure_block(page, fid):
    start = page.index(f'<figure class="chart" id="{fid}">')
    return page[start:page.index("</figure>", start) + len("</figure>")]


def test_both_charts_render_inline_with_their_data_tables(issue_page):
    page = issue_page["page"]
    for fig in issue_page["figs"]:
        block = _figure_block(page, fig["id"])
        assert "<svg " in block and "</svg>" in block                       # inline SVG, not an image
        assert '<details class="fig-data"><summary>View data table</summary>' in block
        assert "<table>" in block and ("<th>month</th>" in block or "<th>quarter</th>" in block)
        assert f"[figure:{fig['id']}]" not in page                           # the marker was replaced
    assert page.index("Before the first chart.") < page.index(issue_page["figs"][0]["id"]) \
        < page.index("Between the charts.") < page.index(issue_page["figs"][1]["id"]) < page.index("After.")


def test_every_row_is_in_the_data_table(issue_page):
    page = issue_page["page"]
    for name, fig in zip(("1_PAYEMS", "2_GDPC1"), issue_page["figs"]):
        rows = (FIX / f"{name}_figure_rows.csv").read_text(encoding="utf-8").strip().splitlines()[1:]
        table = _figure_block(page, fig["id"]).split("<tbody>")[1]
        assert table.count("<tr>") == len(rows)


def test_csvs_are_set_for_copying_to_static_data(issue_page):
    assert build._public_csvs == {f["data"] for f in issue_page["figs"]}
    assert all(name.startswith(f"te-no-{ISSUE:03d}-") for name in build._public_csvs)
    page = issue_page["page"]
    for fig in issue_page["figs"]:
        assert f'href="/static/data/{fig["data"]}" download' in _figure_block(page, fig["id"])


def test_source_line_shows_the_citation_and_the_fred_notice(issue_page):
    page = issue_page["page"]
    for fig, sid in zip(issue_page["figs"], ("PAYEMS", "GDPC1")):
        block = _figure_block(page, fig["id"])
        source = block.split('<span class="fig-source">')[1].split("</span>")[0]
        text = html.unescape(source)
        assert text.startswith("Source: ")
        assert NOTICE in text
        assert f"[{sid}], retrieved from FRED, Federal Reserve Bank of St. Louis" in text
        assert f"https://fred.stlouisfed.org/series/{sid}" in text


def test_payems_gridlines_follow_the_spec_step(issue_page):
    block = _figure_block(issue_page["page"], issue_page["figs"][0]["id"])
    svg = block[block.index("<svg"):block.index("</svg>")]
    assert issue_page["figs"][0]["tick_step"] == 100
    assert svg.count('stroke="#C9D1D8"') <= 10                             # a handful of gridlines, not ~100


def test_no_live_page_or_data_file_is_added():
    assert not (ROOT / "content" / "threshold-effects" / f"no-{ISSUE:03d}.md").exists()
    assert not list((ROOT / "content" / "data").glob(f"te-no-{ISSUE:03d}-*"))
