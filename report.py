"""The "When the Network Goes Dark" data report as three linked pages (4.0.1 redesign, Tim's prompts of 2026-11-29 and
2026-12-01). Replaces tabs.py's ARIA tabs, which no other page used.

  /analysis/when-the-network-goes-dark/           the story (the canonical URL, the one to cite)
  /analysis/when-the-network-goes-dark/explore/   the interactive map, the county lookup and the storm table
  /analysis/when-the-network-goes-dark/methods/   the evidence layer

The story page is new text written by the hurricane project's step 11 (content/data/hurricane-story.json, every number
with its source). The Explore and Methods pages are the page's existing rendered sections, moved, not rewritten: split()
cuts every section, chapter, detail and labelled paragraph out of the rendered body by its id or label, and fails if any
text is left over that has not been placed or listed in CUT (navigation scaffolding only). Every id of the 4.0.0 page
resolves: ids that moved to another page are listed in the anchor map (story-page redirect, and :target stubs without
JavaScript).
"""
import html as htmllib
import json
import re
from pathlib import Path

SLUG = "when-the-network-goes-dark"
BASE = f"/analysis/{SLUG}/"
PAGES = {"story": BASE, "explore": f"{BASE}explore/", "methods": f"{BASE}methods/", "services": "/services/"}
NAV = [("story", "The story"), ("explore", "Explore"), ("methods", "Data & methods")]
REPORT_PAGES = {SLUG}

DATA_REPO = "https://github.com/ts2427/when-the-network-goes-dark-data"
# The git ref the data-repository links point at: the release's tag, set before the tag exists (round 2, 2026-11-28;
# the links resolve once the release is tagged). tests/test_report.py fails on a branch ref.
DATA_REF = "v5.0.0"
DATA_VERSION_TAGGED = True
CITE_MARKER = "<!-- how-to-cite -->"

# Navigation scaffolding the redesign cuts (redesign prompt 11): the Part headings that only grouped chapters, the
# old Methods heading, the "Why this page exists" heading and the old section headings whose content moves whole.
CUT = {
    "part-i-what-happens-when-the-network-goes-dark": "Part heading (grouping only); its chapters move to Full results",
    "part-ii-why-it-goes-dark": "Part heading (grouping only); its chapters move to Full results",
    "part-iii-who-waits-longest": "Part heading (grouping only); its chapters move to Full results",
    "part-iv-what-the-public-record-can-and-cant-tell-us": "Part heading (grouping only); its chapters move to Full "
                                                            "results",
    "methods-data-and-licenses": "Old Methods heading; its parts move to the Methods page's sections",
}

# Methods page sections, in order (redesign prompt 8.2): id, title, open?
METHODS = [
    ("download-and-cite", "Download and cite", True),
    ("about-the-data", "About the data", True),
    ("how-it-was-checked", "How it was checked", True),
    ("limitations", "Limitations", True),
    ("confidence", "How confidence is rated", True),
    ("sensitivity-checks", "Sensitivity checks", True),
    ("full-results", "Full results by finding", True),
    ("why-it-happens", "Why it happens: sources and rule history", False),
    ("related-work", "Related work", True),
    ("coverage-and-gaps", "Coverage and gaps", True),
    ("analysis-plan", "Analysis plan and decision log", False),
    ("versions-and-corrections", "Versions and corrections", True),
    ("accessibility-statement", "Accessibility statement", False),
]

# Where each finding's full results come from (chapter anchors, and method details that are a chapter's model)
FINDING_DETAILS = {
    1: ["5-why-sites-go-dark", "11-sites-on-backup-power"],
    2: ["7-exposure", "detail:Exposure model (chapter 7), checked for calibration."],
    3: ["4-how-fast-it-comes-back", "10-what-the-public-record-misses"],
    4: ["6-the-power-coupling"],
    5: ["2-anatomy-of-a-storm-isaias-october-2026", "3-how-much-goes-dark"],
    6: ["8-who-waits-longest", "detail:Waiting-time model (chapter 8).",
        "13-do-counties-with-more-mobile-providers-recover-differently",
        "detail:Mobile and fixed providers (chapter 9).", "9-did-the-rules-help"],
}

# Ids of the 4.0.0 page that existed only as navigation (its tabs and their titles): where they lead now
OLD_NAV_IDS = {
    "overview": ("story", "top", "The story"),
    "overview-title": ("story", "top", "The story"),
    "findings": ("story", "finding-1", "Findings"),
    "findings-title": ("story", "finding-1", "Findings"),
    "why-it-happens-title": ("methods", "why-it-happens", "Why it happens"),
    "data-and-methods": ("methods", "", "Data & methods"),
    "data-and-methods-title": ("methods", "", "Data & methods"),
    "coverage-and-gaps-title": ("methods", "coverage-and-gaps", "Coverage and gaps"),
    "versions": ("methods", "versions-and-corrections", "Versions and corrections"),
    "versions-title": ("methods", "versions-and-corrections", "Versions and corrections"),
    "how-to-cite": ("story", "cite", "Download and cite"),
    "tab-overview": ("story", "top", "The story"),
    "tab-findings": ("story", "finding-1", "Findings"),
    "tab-why-it-happens": ("methods", "why-it-happens", "Why it happens"),
    "tab-data-and-methods": ("methods", "", "Data & methods"),
    "tab-coverage-and-gaps": ("methods", "coverage-and-gaps", "Coverage and gaps"),
    "tab-versions": ("methods", "versions-and-corrections", "Versions and corrections"),
    "if-this-were-your-data": ("services", "if-this-were-your-data", "If this were your data (Services)"),
}


def _text(fragment: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _details_span(body: str, start: int) -> int:
    depth = 0
    for m in re.finditer(r"<(/?)details\b[^>]*>", body[start:]):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return start + m.end()
    raise ValueError("unbalanced <details>")


class Cutter:
    """Cuts named pieces out of the rendered body; what is left must be empty when done."""

    def __init__(self, body: str):
        self.b = body

    def _cut(self, start: int, end: int) -> str:
        piece = self.b[start:end]
        self.b = self.b[:start] + self.b[end:]
        return piece

    def _end(self, start: int, levels: tuple) -> int:
        ends = [m.start() for lv in levels for m in [re.compile(rf"<{lv}\b").search(self.b, start + 1)] if m]
        for marker in (CITE_MARKER, '<div class="footnote">'):
            i = self.b.find(marker, start + 1)
            if i >= 0:
                ends.append(i)
        return min(ends) if ends else len(self.b)

    def heading(self, hid: str, level: int) -> str:
        m = re.search(rf'<h{level} id="{re.escape(hid)}"', self.b)
        if not m:
            raise ValueError(f"report: heading not found: {hid}")
        levels = ("h2",) if level == 2 else ("h2", "h3")
        return self._cut(m.start(), self._end(m.start(), levels))

    def heading_only(self, hid: str) -> str:
        m = re.search(rf'<h2 id="{re.escape(hid)}"[^>]*>.*?</h2>', self.b, re.S)
        if not m:
            raise ValueError(f"report: heading not found: {hid}")
        return self._cut(m.start(), m.end())

    def details(self, name: str) -> str:
        m = re.search(r'<details class="method-detail"[^>]*>\s*<summary>(?:<span[^>]*></span>)?'
                      r'(?:<em>Exploratory\.</em> )?' + re.escape(name), self.b)
        if not m:
            raise ValueError(f"report: detail not found: {name}")
        return self._cut(m.start(), _details_span(self.b, m.start()))

    def para(self, label: str) -> str:
        m = re.search(r"<p><strong>" + re.escape(label) + r"</strong>.*?</p>", self.b, re.S)
        if not m:
            raise ValueError(f"report: paragraph not found: {label}")
        return self._cut(m.start(), m.end())

    def div(self, cls: str) -> str:
        i = self.b.find(f'<div class="{cls}">')
        if i < 0:
            raise ValueError(f"report: div not found: {cls}")
        depth, j = 0, i
        for m in re.finditer(r"<(/?)div\b[^>]*>", self.b[i:]):
            depth += -1 if m.group(1) else 1
            if depth == 0:
                j = i + m.end()
                break
        return self._cut(i, j)

    def marker(self, marker: str) -> None:
        i = self.b.find(marker)
        if i >= 0:
            self._cut(i, i + len(marker))

    def leftover(self) -> str:
        return _text(self.b)


def _limit_slug(text: str) -> str:
    return "limits-" + re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def keep_old_ids(body: str) -> str:
    """The ids tabs.py gave the 4.0.0 page, kept so its links still land: whybox-<chapter> on each "Why this happens"
    box, and limits-<name> on each method detail."""
    out, pos = [], 0
    for m in re.finditer(r'<div class="why-box">', body):
        h = None
        for h in re.finditer(r'<h3 id="([^"]+)">', body[:m.start()]):
            pass
        out.append(body[pos:m.start()] + (f'<div class="why-box" id="whybox-{h.group(1)}">' if h else m.group(0)))
        pos = m.end()
    body = "".join(out) + body[pos:]

    def detail(m):
        name = _text(re.sub(r"<em>Exploratory\.</em>", "", m.group(2)))
        return f'<details class="method-detail" id="{_limit_slug(name)}"{m.group(1)}><summary>{m.group(2)}</summary>'
    return re.sub(r'<details class="method-detail"([^>]*)>\s*<summary>(.*?)</summary>', detail, body, flags=re.S)


def split(body: str) -> dict:
    """Every piece of the rendered page body, by name. Fails if any text is left unplaced."""
    c, p = Cutter(keep_old_ids(body)), {}
    c.marker(CITE_MARKER)
    p["footnotes"] = c.div("footnote") if '<div class="footnote">' in body else ""
    # opening section: its two h3s, then the rest of it (the lede and the plan-timing paragraph's neighbours)
    p["what-i-found"] = c.heading("what-i-found", 3)
    p["how-to-read-it"] = c.heading("how-to-read-it", 3)
    p["why-this-page-exists"] = c.heading("why-this-page-exists", 2)
    p["map"] = c.heading("map-where-cell-sites-were-out-report-by-report", 2)
    p["the-data"] = c.heading("1-the-question-and-the-data", 2)
    p["why-backup-power-mandates-stalled"] = c.heading("why-backup-power-mandates-stalled", 3)
    p["audit-trail"] = c.heading("audit-trail", 3)
    for ids in FINDING_DETAILS.values():
        for name in ids:
            if name.startswith("detail:"):
                p[name] = c.details(name[len("detail:"):])
            else:
                p[name] = c.heading(name, 3)
    p["14-how-complete-are-the-fccs-public-reports"] = c.heading("14-how-complete-are-the-fccs-public-reports", 3)
    for name in ("Reading the reports.", "Times and censoring.", "Sensitivity displays.", "Intervals.",
                 "What the FCC's numbers measure.", "EAGLE-I denominators.", "Validation.",
                 "External check against the FCC's 2017 season report.",
                 "External checks added later: Michael, Helene, Irma and Ida.", "Excluded reports",
                 "Context tables.", "Cause-field limitations.", "Gap audit."):
        p[f"detail:{name}"] = c.details(name)
    for label in ("Analysis plan.", "Data and licenses.", "Reproduce it.", "Datasheet.", "Disclosure.",
                  "Also in the dataset."):
        p[f"para:{label}"] = c.para(label)
    for hid in ("what-it-adds-up-to", "look-up-a-county", "storm-coverage-and-known-gaps", "related-work", "sources",
                "references", "download-the-data", "if-this-were-your-data", "cable-and-wireline-by-storm"):
        p[hid] = c.heading(hid, 2)
    p["cut"] = {}
    for hid in CUT:
        p["cut"][hid] = _text(c.heading_only(hid))
    left = c.leftover()
    if left:
        raise ValueError(f"report: text left unplaced on the page: {left[:300]!r}")
    return p


def _strip_h2(block: str) -> str:
    """A section's content without its own h2 (the Methods page gives each section its own heading); the old h2's id
    is kept on an empty anchor so old links still land there."""
    m = re.match(r'\s*<h2 id="([^"]+)"[^>]*>.*?</h2>', block, re.S)
    if not m:
        return block
    return f'<span id="{m.group(1)}" class="anchor"></span>' + block[m.end():]


def _h3_to_h4(block: str) -> str:
    return re.sub(r"<(/?)h3\b", r"<\1h4", block)


def _h2_to_h3(block: str) -> str:
    return re.sub(r"<(/?)h2\b", r"<\1h3", block)


# ------------------------------------------------------------------------------------------------- methods page --

GLOSSARY = [
    ("glossary-dirs", "DIRS", "The FCC's Disaster Information Reporting System. When the FCC activates it for a storm, "
     "communications providers report their outages, and the FCC publishes a daily status report with a county table "
     "of cell sites served and out."),
    ("glossary-site-out", "Cell site out", "A cell site the provider reports as not working in that report. A site "
     "out is not the same as people without service: neighbouring sites can cover part of its area."),
    ("glossary-sites-served", "Sites served", "The cell sites in a county that the reporting providers serve it with; "
     "the denominator of the share of sites out."),
    ("glossary-cause", "Transport (backhaul), power, damage", "The cause a provider gives for a site being out: lost "
     "transport is a cut link between the site and the network (backhaul); lost power is a site without electricity "
     "once its batteries or generator run out; damage is damage to the site itself. Unattributed sites are out with "
     "no cause given; over-attributed sites are the excess when more causes are given than sites are out."),
    ("glossary-storm-county", "Storm-county", "One county in one storm. A county hit by two storms counts twice."),
    ("glossary-county-report", "County-report", "One county's row in one FCC report."),
    ("glossary-eaglei", "EAGLE-I customers out", "Electricity customers without power in DOE/ORNL's EAGLE-I records. "
     "A customer is a meter, not a person."),
    ("glossary-wind-radii", "Wind radii (34, 50, 64 kt)", "The farthest extent of a storm's tropical-storm-force "
     "(34-knot), 50-knot and hurricane-force (64-knot) winds in each quadrant, from NOAA's best track (HURDAT2). Inside "
     "the 64-kt radius means within hurricane-force winds at some point; outside the 34-kt radius means beyond "
     "tropical-storm-force winds."),
    ("glossary-svi", "SVI", "The CDC/ATSDR Social Vulnerability Index (2022), a county's percentile on 16 census "
     "measures in four themes: socioeconomic status, household characteristics, racial and ethnic minority status, "
     "and housing type and transportation."),
    ("glossary-time-to-half", "Time to half restored", "The days from a storm's peak report until half of the sites "
     "out at the peak are back, counted at the FCC's report times."),
    ("glossary-hazard-ratio", "Hazard ratio", "How much faster one group's outages fall below 5% of sites than "
     "another's, at any moment: above 1 is faster, below 1 slower."),
    ("glossary-interval", "Interval", "A 95% range for an estimate from resampling storms or counties (a bootstrap); "
     "it shows how much the estimate could move with a different sample, not every source of error."),
    ("glossary-sensitivity", "Sensitivity display", "The same result computed again with one choice changed (a storm "
     "left out, flagged reports left out, a different threshold), reported whatever it shows."),
    ("glossary-cow", "COW and COLT", "Cell on wheels and cell on light truck: portable cell sites providers bring in "
     "after a storm. The FCC's tables do not count them."),
    ("glossary-mdri", "MDRI", "The Mandatory Disaster Response Initiative (FCC 22-50), which requires mobile "
     "providers to share roaming, mutual aid and other recovery steps during disasters."),
]

ACCESSIBILITY = (
    "<p>These three pages aim to meet the Web Content Accessibility Guidelines (WCAG) 2.2 at level AA.</p>"
    "<p><strong>How they were tested ({tested}).</strong> Automated checks with axe-core (WCAG 2.0, 2.1 and 2.2 A "
    "and AA, and best practice) on every page, with every collapsible section open, at 1440 and 390 pixels wide; a "
    "keyboard-only walk-through of each page; and checks that nothing scrolls sideways at 320 pixels, that nothing "
    "sticky hides the keyboard focus, and that every control is at least 24 by 24 pixels.</p>"
    "<p><strong>Known issues.</strong> The storm map and the county lookup on Explore are drawn in the browser; "
    "without JavaScript, Explore shows a static grid of each storm's peak report and tables by state instead, and "
    "the same numbers are in the CSV files. Charts are images with a written description and a data table or CSV "
    "beside them.</p>"
    '<p><strong>Contact.</strong> To report a barrier, use the <a href="/contact/">contact page</a>.</p>')


def _section(sid: str, title: str, open_: bool, inner: str) -> str:
    head = f'<h2 id="{sid}">{htmllib.escape(title)}</h2>'
    back = '<p class="back-to-top"><a href="#top">Back to top</a></p>'
    if open_:
        body = inner
    else:
        body = (f'<details class="section-collapse"><summary>Show {htmllib.escape(title[0].lower() + title[1:])}'
                f'</summary>\n{inner}\n</details>')
    return f'<section class="methods-section" aria-labelledby="{sid}">\n{head}\n{body}\n{back}\n</section>'


def confidence_table(story: dict) -> str:
    rows = "".join(f'<tr><th scope="row">{lab}</th><td><span class="meter" aria-hidden="true">{meter}</span>'
                   f'<span class="visually-hidden">{lab}</span></td><td>{htmllib.escape(meaning)}</td></tr>'
                   for lab, meter, meaning in story["rubric"]["levels"])
    return (f"<p>{htmllib.escape(story['rubric']['note'])} Each finding's badge names its label and the basis: how "
            "many storms with data show the pattern, and in how many of the plan's sensitivity displays it holds.</p>"
            '<div class="table-scroll" tabindex="0" role="region" aria-label="Confidence rubric"><table>'
            "<caption>The four labels</caption><thead><tr><th scope=\"col\">Label</th><th scope=\"col\">Meter</th>"
            f"<th scope=\"col\">Meaning</th></tr></thead><tbody>{rows}</tbody></table></div>"
            "<p>A check holds when the pattern keeps its direction in that display (and, where a size is stated, the "
            "size stays within the range given). The ratings are proposals for the author's approval before "
            "release.</p>")


def sensitivity_html(story: dict) -> str:
    rows = "".join(f"<tr><td>{htmllib.escape(r['check'])}</td><td>{htmllib.escape(r['headline'])}</td>"
                   f"<td>{htmllib.escape(r['published'])}</td><td>{htmllib.escape(r['alternative'])}</td></tr>"
                   for r in story["sensitivity"])
    return ("<p>Every sensitivity display the plan names, against the published value, for each headline it "
            "affects; each is reported whatever it shows.</p>"
            '<div class="table-scroll" tabindex="0" role="region" aria-label="Table: every sensitivity check against the published value"><table>'
            '<caption>Published values and each check\'s alternative</caption><thead><tr><th scope="col">Check</th>'
            '<th scope="col">Headline</th><th scope="col">Published</th><th scope="col">With the check</th></tr>'
            f"</thead><tbody>{rows}</tbody></table></div>")


def methods_body(p: dict, story: dict, cite_html: str, version_lines: str, tested: str) -> str:
    md = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", htmllib.escape(s))  # noqa: E731
    gl = "".join(f'<dt id="{gid}">{htmllib.escape(term)}</dt><dd>{htmllib.escape(text)}</dd>'
                 for gid, term, text in GLOSSARY)
    findings = {f["n"]: f for f in story["findings"]}
    results = [_h2_to_h3(p["what-it-adds-up-to"]),
               '<h3 id="earlier-summary">Summary of results as published in 4.0.0</h3>',
               _h3_to_h4(p["what-i-found"])]
    for n, ids in FINDING_DETAILS.items():
        parts = "\n".join(_h3_to_h4(p[i]) for i in ids)
        f = findings[n]
        added = (' <span class="added-after-plan">Added after the plan</span>' if f.get("added_after_plan") else "")
        results.append(f'<details class="finding-details" id="finding-{n}-details"><summary>Finding {n}: '
                       f'{htmllib.escape(f["short"])}{added}</summary>\n'
                       f'<p class="xref"><a href="{PAGES["story"]}#finding-{n}">Back to Finding {n} on the story '
                       f'page</a></p>\n{parts}\n</details>')
    results.append(p["footnotes"])
    questions = "".join(f"<li>{md(q)}</li>" for q in story["plan_questions"])
    sec = {
        "download-and-cite": cite_html + _strip_h2(p["download-the-data"]) + p["para:Data and licenses."]
        + (f'<p>The file descriptions, the codebook and the license are in the data repository: '
           f'<a href="{DATA_REPO}/blob/{DATA_REF}/CODEBOOK.md">CODEBOOK.md</a>, '
           f'<a href="{DATA_REPO}/blob/{DATA_REF}/DATASHEET.md">DATASHEET.md</a> and '
           f'<a href="{DATA_REPO}/blob/{DATA_REF}/LICENSE-DATA.md">LICENSE-DATA.md</a>.</p>'),
        "about-the-data": (_h2_to_h3(p["why-this-page-exists"]) + _h2_to_h3(p["the-data"])
                           + p["para:Also in the dataset."]  # 5.0.0: the cable/wireline and PSAP module
                           + _h2_to_h3(p["sources"])
                           + f'<h3 id="glossary">Glossary</h3><dl class="glossary">{gl}</dl>'),
        "how-it-was-checked": (p["detail:Validation."] + p["detail:Reading the reports."]
                               + p["detail:External check against the FCC's 2017 season report."]
                               + p["detail:External checks added later: Michael, Helene, Irma and Ida."]
                               + p["14-how-complete-are-the-fccs-public-reports"]
                               + '<p class="xref">In the data repository: the reconciliation pass rates and the '
                               f'validation counts in <a href="{DATA_REPO}/blob/{DATA_REF}/DATASHEET.md">DATASHEET.md'
                               '</a>; the external headline check in <a href="'
                               f'{DATA_REPO}/blob/{DATA_REF}/data/derived/external_headline_check.csv">'
                               'data/derived/external_headline_check.csv</a>.</p>'),
        "limitations": (p["detail:What the FCC's numbers measure."] + p["detail:Cause-field limitations."]
                        + p["detail:Times and censoring."] + p["detail:EAGLE-I denominators."]
                        + p["detail:Intervals."] + p["detail:Context tables."]),
        "confidence": confidence_table(story),
        "sensitivity-checks": sensitivity_html(story) + p["detail:Sensitivity displays."],
        "full-results": "\n".join(results),
        "why-it-happens": (p["why-backup-power-mandates-stalled"] + _h2_to_h3(p["references"])),
        "related-work": _strip_h2(p["related-work"]),
        "coverage-and-gaps": (_strip_h2(p["storm-coverage-and-known-gaps"])
                              + '<p class="xref">In the data repository: the storm coverage summary in '
                              f'<a href="{DATA_REPO}/blob/{DATA_REF}/docs/STORM_COVERAGE.md">docs/STORM_COVERAGE.md'
                              '</a>, every event in <a href="'
                              f'{DATA_REPO}/blob/{DATA_REF}/docs/storm_inventory.csv">docs/storm_inventory.csv</a>, '
                              'and the search log in <a href="'
                              f'{DATA_REPO}/blob/{DATA_REF}/docs/gap_audit_2026-11-28.md">docs/gap_audit_2026-11-28.md'
                              '</a>.</p>' + p["detail:Gap audit."] + p["detail:Excluded reports"]),
        "analysis-plan": ('<h3 id="plan-questions">The plan\'s questions, as committed</h3>'
                          f'<ol class="plan-questions">{questions}</ol>'
                          + p["para:Analysis plan."] + _h3_to_h4(p["how-to-read-it"])
                          + '<p><span class="added-after-plan">Added after the plan</span> Two findings rest on '
                          'analyses added after the plan was committed: storm-to-storm variation (Finding 5) and the '
                          'mobile-provider count (Finding 6). Each addendum and deviation is listed in '
                          f'<a href="{DATA_REPO}/blob/{DATA_REF}/DEVIATIONS.md">DEVIATIONS.md</a>.</p>'
                          + _h3_to_h4(p["audit-trail"])
                          + f'<p class="xref">In the data repository: the plan, <a href="{DATA_REPO}/blob/{DATA_REF}/'
                          'docs/analysis_plan.md">docs/analysis_plan.md</a>; the deviations, <a href="'
                          f'{DATA_REPO}/blob/{DATA_REF}/DEVIATIONS.md">DEVIATIONS.md</a>; the decision log, <a href="'
                          f'{DATA_REPO}/blob/{DATA_REF}/docs/decisions.md">docs/decisions.md</a>; and the <a href="'
                          f'{DATA_REPO}/blob/{DATA_REF}/README.md">README</a>, which links to how the work was '
                          'done.</p>'),
        "versions-and-corrections": (
            version_lines + p["para:Reproduce it."] + p["para:Datasheet."] + p["para:Disclosure."]
            + '<p class="xref">In the data repository: the '
            f'<a href="{DATA_REPO}/blob/{DATA_REF}/CHANGELOG.md">changelog</a>, the '
            f'<a href="{DATA_REPO}/blob/{DATA_REF}/ERRATA.md">errata</a>, the '
            f'<a href="{DATA_REPO}/blob/{DATA_REF}/docs/changes_4_0_0_results.csv">changes table</a> and the '
            f'versioning rules in <a href="{DATA_REPO}/blob/{DATA_REF}/docs/update_procedure.md">'
            'docs/update_procedure.md</a>.</p>'
            "<p><strong>Corrections policy.</strong> Errors are corrected in a new version; every changed value is "
            "listed in ERRATA.md.</p>"),
        "accessibility-statement": ACCESSIBILITY.format(tested=tested),
    }
    out = []
    for sid, title, open_ in METHODS:
        out.append(_section(sid, title, open_, sec[sid]))
    return "\n".join(out)


def methods_toc() -> list:
    return [{"id": sid, "text": title} for sid, title, _ in METHODS]


# ------------------------------------------------------------------------------------------------- explore page --

def explore_body(p: dict, grid_svg: str, state_tables: str, peaks_table: str) -> str:
    map_block = p["map"]
    how = ('<p class="how-to-read"><strong>How to read this map:</strong> pick a storm, then move through its reports; '
           "darker counties had a larger share of their cell sites out, and hatched counties were not in that "
           "report.</p>")
    noscript = ('<noscript><figure class="storm-grid"><img src="/static/img/report/storm-peaks-grid.svg" '
                'alt="Small maps of each storm\'s peak FCC report: counties shaded by the share of cell sites out, '
                'in the same fixed steps as the interactive map; the values are in the CSV linked below." '
                'width="680" loading="lazy"><figcaption>Each storm\'s peak report, the same steps as the map: from '
                'lightest to darkest, 0%, under 5%, 5–15%, 15–30%, 30–50% and 50% or more of sites out. '
                'Data: <a href="/static/data/hurricane-dirs-county-day.csv">county-report panel (CSV)</a>.'
                '</figcaption></figure></noscript>')
    # 4.0.1 review (Tim): one "How to read this map" line, and the long explanation, moved whole, in a collapsed section
    m = re.search(r"</h2>", map_block)
    i = map_block.index('<div class="storm-map"')
    more = map_block[m.end():i].strip()
    map_block = (map_block[:m.end()] + how
                 + f'<details class="map-more"><summary>More about this map</summary>{more}</details>'
                 + map_block[i:])
    map_block = map_block.replace('<script src="/static/js/hurricane-map.js" defer></script>',
                                  '<script src="/static/js/hurricane-map.js" defer></script>\n' + noscript)
    lookup = p["look-up-a-county"].replace(
        '<script src="/static/js/hurricane-county-lookup.js" defer></script>',
        '<script src="/static/js/hurricane-county-lookup.js" defer></script>\n' + state_tables)
    return "\n".join([
        '<p class="sites-note">Sites out are not people without service. '
        f'<a href="{PAGES["methods"]}#limitations">Limitations →</a></p>',
        map_block, lookup,
        '<h2 id="peak-by-storm">Peak by storm</h2>' + peaks_table,
        p["cable-and-wireline-by-storm"]])  # 5.0.0: the module's per-storm table, with its source line


# --------------------------------------------------------------------------------------------------- anchors ----

def anchor_map(old_ids: list, pages: dict) -> dict:
    """Every id of the 4.0.0 page -> (page key, anchor, title). An id still present on a page maps to it; the old
    navigation ids map by OLD_NAV_IDS; cut headings map to the section their content went to."""
    found = {}
    for key, html in pages.items():
        for m in re.finditer(r'\bid="([^"]+)"', html):
            found.setdefault(m.group(1), key)
    out = {}
    for oid in old_ids:
        if oid in OLD_NAV_IDS:
            out[oid] = OLD_NAV_IDS[oid]
        elif oid in found:
            out[oid] = (found[oid], oid, oid)
        elif oid in CUT:
            out[oid] = ("methods", "full-results" if oid.startswith("part-") else "", "Full results by finding")
    missing = [o for o in old_ids if o not in out]
    if missing:
        raise ValueError(f"report: old anchors with no new home: {missing}")
    return out


def moved_stubs(amap: dict, story_html: str) -> str:
    """No-JS: an element for each old id that moved off the story page; :target shows where it went."""
    on_story = set(re.findall(r'\bid="([^"]+)"', story_html))
    items = []
    for oid, (page, anchor, title) in sorted(amap.items()):
        if page == "story" and anchor in on_story and oid in on_story:
            continue
        if oid in on_story:
            continue
        url = PAGES[page] + (f"#{anchor}" if anchor else "")
        items.append(f'<p class="moved" id="{htmllib.escape(oid)}">This section has moved: '
                     f'<a href="{url}">{htmllib.escape(_title(title))} →</a></p>')
    return '<div class="moved-stubs">' + "\n".join(items) + "</div>"


def _title(t: str) -> str:
    return t if not re.fullmatch(r"[a-z0-9-]+", t) else t.replace("-", " ").capitalize()


def redirect_map_json(amap: dict, story_html: str) -> str:
    on_story = set(re.findall(r'\bid="([^"]+)"', story_html))
    m = {oid: PAGES[page] + (f"#{anchor}" if anchor else "") for oid, (page, anchor, _) in amap.items()
         if oid not in on_story}
    return json.dumps(m, sort_keys=True, separators=(",", ":"))


def load_story(content_dir: Path) -> dict:
    return json.loads((content_dir / "data" / "hurricane-story.json").read_text(encoding="utf-8"))
