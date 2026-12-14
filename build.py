#!/usr/bin/env python3
"""Static site generator for Threshold Data Sciences.

    python build.py           # regenerates ./dist from content/, templates/, static/

Adding a Threshold Effects issue = drop one .md file in content/threshold-effects/
and rerun. The archive, homepage latest-issues block, RSS feed, and sitemap are
all derived from the content directory. Nothing is hand-indexed.

Front matter is YAML between --- fences; body is Markdown (footnotes, tables,
attr_list, toc enabled). `draft: true` excludes a file from all output.
"""

import html
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

import figures as figlib
import page_guard
import report
import logo
import report_charts
import site_extras

HERE = Path(__file__).parent
CONTENT = HERE / "content"
TEMPLATES = HERE / "templates"
STATIC = HERE / "static"
DIST = HERE / "dist"

MD_EXTENSIONS = ["footnotes", "attr_list", "toc", "tables", "md_in_html"]  # md_in_html: markdown inside <details markdown="1">

env = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html", "xml"]),
    trim_blocks=True,
    lstrip_blocks=True,
)
env.globals["logo"] = logo  # the mark and lockups (templates/_logo.html)


# ---------------------------------------------------------------- helpers ----

def load_yaml(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def parse_md(path):
    """Split YAML front matter from Markdown body; return (meta, html_body)."""
    # utf-8-sig: a stray BOM (e.g. from a Windows editor) must not silently
    # disable front-matter parsing.
    text = Path(path).read_text(encoding="utf-8-sig")
    # An author's note may sit above the front matter as a single HTML
    # comment line (e.g. "<!-- Have counsel review ... -->"). It is a
    # source-file note only and never reaches the output.
    text = re.sub(r"\A\s*<!--.*?-->[ \t]*\r?\n", "", text, count=1,
                  flags=re.S)
    meta, body = {}, text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            meta = yaml.safe_load(parts[1]) or {}
            body = parts[2]
    md = markdown.Markdown(extensions=MD_EXTENSIONS)
    html_body = md.convert(body.strip())
    # Wide tables scroll inside their own focusable region on small screens
    # instead of widening the page (no horizontal page scroll at 375px).
    # Each region gets a unique accessible name (landmarks must be unique).
    counter = iter(range(1, 10_000))
    html_body = re.sub(
        r"<table>", lambda _: '<div class="table-scroll" tabindex="0" role="region" '
                              f'aria-label="Table {next(counter)} (scrolls horizontally)"><table>',
        html_body)
    html_body = html_body.replace("</table>", "</table></div>")
    return meta, html_body


def fmt_date(d):
    """'August 24, 2026' — the one date format on the site (14 Dec, US style); no zero-padding, portable."""
    if isinstance(d, str):
        d = datetime.strptime(d, "%Y-%m-%d").date()
    return f"{d.strftime('%B')} {d.day}, {d.year}"


env.filters["display_date"] = fmt_date  # templates: {{ iso | display_date }}


def iso_date(d):
    if isinstance(d, str):
        return d
    return d.isoformat()


def rfc822(d):
    if isinstance(d, str):
        d = datetime.strptime(d, "%Y-%m-%d").date()
    dt = datetime(d.year, d.month, d.day, 12, 0, 0)
    return dt.strftime("%a, %d %b %Y %H:%M:%S GMT")


def write(relpath, content):
    out = DIST / relpath
    page_guard.check(relpath, content)  # 2026-11-28: the hurricane page names no AI, employer or provider
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    print("wrote", relpath)


def jsonld_graph(extra=None):
    """The page's JSON-LD, built as Python dicts and emitted with json.dumps
    so the serialization is always well-formed (malformed schema fails
    silently in the wild — nothing warns you)."""
    base = SITE["base_url"]
    author = SITE["author"]
    org = {
        "@type": "Organization",
        "@id": f"{base}/#organization",
        "name": SITE["name"],
        "url": f"{base}/",
        "logo": f"{base}/static/img/logo.svg",
        "founder": {"@id": f"{base}/#person"},
        "description": SITE["description"],
    }
    if SITE.get("contact_email"):
        org["email"] = SITE["contact_email"]
    person = {
        "@type": "Person",
        "@id": f"{base}/#person",
        "name": author["name"],
        "url": f"{base}/about/",
        "jobTitle": author["job_title"],
        "knowsAbout": author["knows_about"],
        "affiliation": {"@id": f"{base}/#organization"},
        "sameAs": [u for u in (author.get("linkedin"), author.get("scholar"),
                               author.get("orcid"), author.get("personal_site"))
                   if u],
    }
    if SITE.get("about_headshot"):  # the About page's photo (Phase 2)
        person["image"] = f"{base}{SITE['about_headshot']}"
    graph = [org, person]
    if extra:
        graph.extend(extra if isinstance(extra, list) else [extra])
    return json.dumps({"@context": "https://schema.org", "@graph": graph},
                      indent=2)


def article_node(view, in_series=False):
    base = SITE["base_url"]
    node = {
        "@type": "Article",
        "headline": view["title"],
        "description": view.get("summary", ""),
        "datePublished": view["iso_date"],
        "url": base + view["url"],
        "author": {"@id": f"{base}/#person"},
        "publisher": {"@id": f"{base}/#organization"},
    }
    if view.get("iso_updated"):
        node["dateModified"] = view["iso_updated"]
    if in_series:
        node["isPartOf"] = {
            "@type": "CreativeWorkSeries",
            "name": "Threshold Effects",
            "url": f"{base}/threshold-effects/",
        }
    return node


LCSH = {"@type": "DefinedTermSet", "name": "Library of Congress Subject Headings",
        "url": "http://id.loc.gov/authorities/subjects"}


def defined_terms(subjects):
    """Controlled subject headings (each {"name", "url"}, the URL an id.loc.gov authority) as schema.org DefinedTerms."""
    return [{"@type": "DefinedTerm", "@id": s["url"], "name": s["name"], "url": s["url"],
             "termCode": s["url"].rstrip("/").rsplit("/", 1)[-1], "inDefinedTermSet": LCSH} for s in subjects]


def dataset_node(view):
    """schema.org Dataset for a page whose front matter has a `dataset` block (data archived with a DOI). Keywords
    are listed one by one; controlled subject headings, if the block has them, are DefinedTerms in about and are
    added to keywords (5.0.0, the FAIR gaps)."""
    base, d = SITE["base_url"], view["dataset"]
    orcid = SITE["author"].get("orcid")
    terms = defined_terms(d.get("subjects") or [])
    return {
        "@type": "Dataset",
        "@id": f"{base}{view['url']}#dataset",
        "name": d["name"],
        "description": d["description"],
        "keywords": list(d["keywords"]) + terms,
        **({"about": terms} if terms else {}),
        "url": f"https://doi.org/{d['concept_doi']}",
        "sameAs": ([f"https://doi.org/{d['version_doi']}"] if d.get("version_doi") else []) + [d["repository"]],
        "identifier": ([{"@type": "PropertyValue", "propertyID": "DOI", "value": d["version_doi"],
                         "url": f"https://doi.org/{d['version_doi']}", "description": f"version {d['version_doi_version']}"}]
                       if d.get("version_doi") else []) + [
            {"@type": "PropertyValue", "propertyID": "DOI", "value": d["concept_doi"],
             "url": f"https://doi.org/{d['concept_doi']}", "description": "all versions"},
        ],
        "version": d["version"],
        "license": d["license"],
        "isAccessibleForFree": True,
        "creator": {"@type": "Person", "@id": f"{base}/#person", "name": SITE["author"]["name"],
                    **({"sameAs": orcid, "identifier": orcid} if orcid else {})},
        "temporalCoverage": d["temporal_coverage"],
        "spatialCoverage": [{"@type": "Place", "name": f"{s}, United States"} for s in d["spatial_coverage"]],
        "variableMeasured": [{"@type": "PropertyValue", "name": v["name"], "description": v["description"],
                              **({"unitText": v["unit"]} if v["unit"] else {})} for v in d["variables"]],
        "distribution": ([{"@type": "DataDownload", "encodingFormat": d["distribution"]["format"],
                           "contentUrl": d["distribution"]["url"],
                           "contentSize": f"{d['distribution']['bytes']} bytes"}] if d.get("distribution") else [])
                        + ([{"@type": "DataDownload", "name": d["panel_csv"]["name"],
                             "encodingFormat": d["panel_csv"]["format"],
                             "contentUrl": f"{base}{d['panel_csv']['path']}",
                             "contentSize": f"{d['panel_csv']['bytes']} bytes"}] if d.get("panel_csv") else []),
        "includedInDataCatalog": {"@type": "DataCatalog", "name": "Zenodo", "url": "https://zenodo.org"},
        "subjectOf": {"@id": f"{base}{view['url']}#article"},
    }


def faq_node(body_html, path):
    """schema.org FAQPage from a page's "Questions" list: each item is <li><strong>Question</strong> answer</li>."""
    m = re.search(r'<h2 id="questions">.*?</h2>\s*<ul>(.*?)</ul>', body_html, re.S)
    if not m:
        return None
    qa = []
    for item in re.findall(r"<li>(.*?)</li>", m.group(1), re.S):
        q = re.search(r"<strong>(.*?)</strong>(.*)", item, re.S)
        if q:
            text = lambda s: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s))).strip()
            qa.append({"@type": "Question", "name": text(q.group(1)),
                       "acceptedAnswer": {"@type": "Answer", "text": text(q.group(2))}})
    return {"@type": "FAQPage", "@id": f"{SITE['base_url']}{path}#faq", "url": f"{SITE['base_url']}{path}",
            "mainEntity": qa} if qa else None


def collection_node(name, path, description):
    base = SITE["base_url"]
    return {
        "@type": "CollectionPage",
        "name": name,
        "url": base + path,
        "description": description,
        "isPartOf": {"@id": f"{base}/#organization"},
        "author": {"@id": f"{base}/#person"},
    }


def render(template, relpath, schema_extra=None, **ctx):
    tpl = env.get_template(template)
    write(relpath, tpl.render(site=SITE, jsonld=jsonld_graph(schema_extra),
                              **ctx))


# ------------------------------------------------------------------ report ----

def _long(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%B %d, %Y").replace(" 0", " ")


def _short(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%b %d, %Y").replace(" 0", " ")


def _state_tables(lookup_path: Path) -> str:
    """No-JS fallback for the county lookup: one table per state, inside <details>; the lookup's JavaScript adds a
    filter over the same tables."""
    data = json.loads(lookup_path.read_text(encoding="utf-8"))
    names = {s["key"]: f'{s["name"]} {s["key"].split("_")[1][:4]}' for s in data["storms"]}
    by_state = {}
    for c in data["counties"]:
        best = max(((names[k], pt) for k, pts in c["series"].items() for pt in pts), key=lambda x: x[1][1],
                   default=None)
        by_state.setdefault(c["state"], []).append((c["county"], len(c["series"]), best))
    out = ['<div class="state-tables"><p class="state-tables-intro">Every county in the FCC\'s reports, by state: how '
           'many storms listed it and its highest share of cell sites out. Each report\'s numbers are in the '
           '<a href="/static/data/hurricane-dirs-county-day.csv">county-report panel (CSV)</a>.</p>'
           '<p class="state-filter" hidden><label for="state-filter-input">Filter counties</label> '
           '<input id="state-filter-input" type="search" autocomplete="off"></p>']
    for state in sorted(by_state):
        rows = "".join(
            f"<tr><th scope=\"row\">{html.escape(n)}</th><td>{k}</td><td>"
            + (f"{b[1][1]:.1f}% ({html.escape(b[0])}, {_short(b[1][4])})" if b else "") + "</td></tr>"
            for n, k, b in sorted(by_state[state]))
        out.append(f'<details class="state-table"><summary>{html.escape(state)} ({len(by_state[state])} counties)'
                   f'</summary><div class="table-scroll" tabindex="0" role="region" aria-label="Counties in '
                   f'{html.escape(state)}"><table><thead><tr><th scope="col">County</th><th scope="col">Storms</th>'
                   f'<th scope="col">Highest share of sites out (storm, report)</th></tr></thead><tbody>{rows}'
                   "</tbody></table></div></details>")
    out.append("</div>")
    return "".join(out)


def _peaks_table(rows: list) -> str:
    body = "".join(f"<tr><th scope=\"row\">{html.escape(r['storm'])}</th><td>{r['year']}</td>"
                   f"<td data-v=\"{float(r['peak_pct_out'])}\">{float(r['peak_pct_out']):.1f}%</td>"
                   f"<td data-v=\"{float(r['peak_sites_out'])}\">{int(float(r['peak_sites_out'])):,}</td>"
                   f"<td data-v=\"{int(r['counties'])}\">{int(r['counties']):,}</td></tr>" for r in rows)
    head = "".join(f'<th scope="col"{" aria-sort=\"descending\"" if i == 2 else ""}>{h}</th>' for i, h in
                   enumerate(["Storm", "Year", "Peak share of sites out", "Peak sites out", "Counties in the report"]))
    return ('<div class="table-scroll" tabindex="0" role="region" aria-label="Peak by storm"><table class="sortable">'
            f"<caption>Each storm's peak FCC report (with JavaScript, select a column heading to sort)</caption>"
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
            '<p>Data: <a href="/static/data/hurricane-story-peaks.csv">peak by storm (CSV)</a>.</p>')


def render_report(piece, deferred):
    """The three report pages, the finding share pages, and (after the static copy) their images."""
    story = report.load_story(CONTENT)
    parts = piece["report_parts"]
    d = piece["dataset"]
    v = story["values"]
    pages = report.PAGES
    data_dir = STATIC / "data"
    charts = report_charts.build_all(data_dir, story)
    chart_html, chart_csvs = {}, []
    labels = {"causes": "Causes of site outages", "zones": "Peak share out by wind zone",
              "recovery": "Recovery by day since the peak", "timing": "Which fell below 5% first",
              "peaks": "Peak by storm"}
    for f in story["findings"]:
        if not f.get("chart"):
            continue
        name, n = f["chart"], f["n"]
        (wide, desc), (narrow, ndesc) = charts[name]["wide"], charts[name]["narrow"]
        png = f"/static/img/report/hurricane-story-{name}.png"
        chart_html[name] = (
            f'<figure class="report-figure"><p class="chart-title">{html.escape(f["chart_title"])}</p>'
            + wide.svg(f["chart_title"], desc, f"f{n}") + narrow.svg(f["chart_title"], ndesc, f"f{n}n")
            + f'<figcaption>Source: {report_charts.SOURCES[name]} (as used), with processing by Timothy D. Spivey. '
              f'Data: <a href="/static/data/hurricane-story-{name}.csv">CSV</a> · <a href="{png}">PNG</a>'
              "</figcaption></figure>")
        chart_csvs.append((name, labels[name]))
        deferred.append(lambda w=wide, nm=name: w.png(DIST / "static" / "img" / "report" / f"hurricane-story-{nm}.png"))
    cite_doi = d.get("version_doi") or d["concept_doi"]
    r = {
        "version": story["version"], "published": story["published"], "updated": story["updated"],
        "published_long": _long(story["published"]), "updated_long": _long(story["updated"]),
        "published_short": _short(story["published"]), "updated_short": _short(story["updated"]),
        "subtitle": (f"Cell-site outages in {v['n_storms']['display']} Gulf and Southeast hurricanes, "
                     f"{v['year_first']['display']}–{v['year_last']['display']}, from FCC reports linked to power, "
                     "wind and social-vulnerability data."),
        "pages": pages, "nav": report.NAV, "base_url": SITE["base_url"],
        "cite_doi": cite_doi, "cite_doi_version": d.get("version_doi_version", d["version"]),
        "concept_doi": d["concept_doi"],
        "cite_version": d["citations"]["version"], "cite_all": d["citations"]["general"],
        "cite_page": f"{piece['citation']} Last updated {_long(story['updated'])}.",
        "changelog": f"{report.DATA_REPO}/blob/{report.DATA_REF}/CHANGELOG.md",
        "errata": f"{report.DATA_REPO}/blob/{report.DATA_REF}/ERRATA.md",
        "chart_csvs": chart_csvs,
    }
    meters = {lab: meter for lab, meter, _ in story["rubric"]["levels"]}
    citation_meta = [("citation_title", d["name"]), ("citation_author", "Spivey, Timothy D."),
                     ("citation_publication_date", story["published"].replace("-", "/")),
                     ("citation_doi", cite_doi)]
    # the three bodies
    cite_html = env.get_template("_report_cite.html").render(r=r, cite_suffix="-m")
    version_lines = ('<h3 id="what-changed-4-0-0">What changed in 4.0.0</h3><ul>'
                     "<li>Reports this project's own checker had wrongly excluded are restored, and a parser gap is "
                     "closed; published values changed, and each changed value is listed in ERRATA.md.</li>"
                     "<li>The median time to half restored gained an upper end to its interval.</li>"
                     "<li>The page gained the \"Why this happens\" layer, the storm inventory, the gap audit and the "
                     "external headline check.</li>"
                     "<li>Version " + html.escape(story["version"]) + " changes only how the report is presented: "
                     "it is restructured into three pages, and no data value changes.</li></ul>")
    methods_html = report.methods_body(parts, story, cite_html, version_lines, _long(story["updated"]))
    explore_html = report.explore_body(parts, "", _state_tables(STATIC / "data" / "hurricane-county-lookup.json"),
                                       _peaks_table(report_charts.load(data_dir, "peaks")))
    story_html = env.get_template("report_story.html").render(
        site=SITE, r=r, s=story, charts=chart_html, meters=meters, current="story", page_url=pages["story"],
        moved_stubs="", redirect_json="{}", cite_suffix="", citation_meta=[], page_title="", page_desc="",
        jsonld="{}")
    amap = report.anchor_map(OLD_IDS, {"story": story_html, "explore": explore_html, "methods": methods_html,
                                       "services": f'<span id="{"if-this-were-your-data"}"></span>'})
    stubs = report.moved_stubs(amap, story_html)
    redirect = report.redirect_map_json(amap, story_html)
    base = SITE["base_url"]
    article = {**article_node(piece), "@id": f"{base}{piece['url']}#article",
               "isBasedOn": {"@id": f"{base}{piece['url']}#dataset"}}
    common = dict(r=r, meters=meters, citation_meta=[], og_image_width=1200, og_image_height=630)
    render("report_story.html", f"analysis/{report.SLUG}/index.html", s=story, charts=chart_html, current="story",
           page_url=pages["story"], moved_stubs=stubs, redirect_json=redirect, cite_suffix="",
           page_title=f"{piece['title']}: cell-site outages in Gulf and Southeast hurricanes | {SITE['name']}",
           page_desc=piece["summary"], og_image=piece.get("og_image"), og_image_alt=piece.get("og_image_alt"),
           schema_extra=[article, dataset_node(piece)], **{**common, "citation_meta": citation_meta})
    page_node = lambda u, name: {"@type": "WebPage", "name": name, "url": base + u,  # noqa: E731
                                 "isPartOf": {"@id": f"{base}{piece['url']}#article"}}
    render("report_explore.html", f"analysis/{report.SLUG}/explore/index.html", body=explore_html,
           current="explore", page_url=pages["explore"],
           page_title=f"Explore the data | {piece['title']} | {SITE['name']}",
           page_desc=("An interactive storm map, a county lookup and a peak-by-storm table for FCC cell-site outage "
                      "reports in 22 Gulf and Southeast hurricanes, 2017–2026."),
           og_image=f"/static/img/og/{report.SLUG}-explore.png",
           og_image_alt="When the Network Goes Dark: explore the storm map and county lookup.",
           schema_extra=page_node(pages["explore"], "Explore the data"), **common)
    render("report_methods.html", f"analysis/{report.SLUG}/methods/index.html", body=methods_html,
           toc=report.methods_toc(), current="methods", page_url=pages["methods"],
           page_title=f"Data & methods | {piece['title']} | {SITE['name']}",
           page_desc=("How the FCC's cell-site outage reports were compiled and checked: limitations, sensitivity "
                      "checks, full results by finding, sources, coverage and versions."),
           og_image=f"/static/img/og/{report.SLUG}-methods.png",
           og_image_alt="When the Network Goes Dark: data and methods.",
           schema_extra=page_node(pages["methods"], "Data & methods"), **common)
    # finding share pages: their own og tags; they redirect to the finding and are not in the sitemap
    for f in story["findings"]:
        url = f"{pages['story']}finding-{f['n']}/"
        img = f"/static/img/og/{report.SLUG}-finding-{f['n']}.png"
        write(f"analysis/{report.SLUG}/finding-{f['n']}/index.html",
              env.get_template("report_share.html").render(
                  site=SITE, title=f"Finding {f['n']}: {f['headline']}", desc=f"{f['headline']} {piece['title']}.",
                  canonical=pages["story"], url=url, image=img, target=f"{pages['story']}#finding-{f['n']}",
                  image_alt=f"Finding {f['n']}: {f['headline']}"))
        png = DIST / "static" / "img" / "report" / f"hurricane-story-{f['chart']}.png" if f.get("chart") else None
        if f.get("chart") == "peaks":  # 22 bars: a two-column version keeps the labels legible on the card
            png = DIST / "static" / "img" / "report" / "hurricane-story-peaks-share.png"
            most = re.search(r"\b([A-Z][a-z]+) had the most sites out", f["lead"]).group(1)
            deferred.append(lambda png=png, most=most: report_charts.peaks_share(
                report_charts.load(data_dir, "peaks"), most).png(png))
        body = "" if f.get("chart") else f"Confidence: {f['confidence']} · {f['basis']}."
        deferred.append(lambda f=f, png=png, img=img, body=body: report_charts.share_card(
            DIST / img.lstrip("/"), f"WHEN THE NETWORK GOES DARK · FINDING {f['n']}", f["headline"], png,
            f"Source: FCC DIRS, with processing by Timothy D. Spivey · doi:{cite_doi}", body))
    for key, title in (("explore", "Explore the data: storm map, county lookup, peak by storm"),
                       ("methods", "Data & methods: how the reports were compiled and checked")):
        deferred.append(lambda key=key, title=title: report_charts.share_card(
            DIST / "static" / "img" / "og" / f"{report.SLUG}-{key}.png", "WHEN THE NETWORK GOES DARK · DATA REPORT",
            title, None, f"Threshold Data Sciences · doi:{d['concept_doi']}"))
    deferred.append(lambda: (DIST / "static" / "img" / "report").mkdir(parents=True, exist_ok=True) or
                    (DIST / "static" / "img" / "report" / "storm-peaks-grid.svg").write_text(
                        report_charts.storm_grid_svg(STATIC / "data" / "hurricane-map.json",
                                                     STATIC / "data" / "hurricane-counties.topo.json"),
                        encoding="utf-8"))
    return [pages["story"], pages["explore"], pages["methods"]]


OLD_IDS = [ln.strip() for ln in (CONTENT / "data" / "hurricane-anchors-4.0.0.txt")
           .read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


# ----------------------------------------------------------------- config ----

SITE = load_yaml(HERE / "site.yaml")
SITE["year"] = date.today().year
# Production only: the deploy workflow sets SITE_ENV=production. Local builds, previews, audits and tests leave
# the Google Analytics tag out (templates/_analytics.html), so they never send hits to the live property.
SITE["production"] = os.environ.get("SITE_ENV") == "production"
# Dates on pages (site.yaml show_dates; absent = shown). When false, no page shows a date or "Last updated" line
# except the policy pages (their own text) and the hurricane report's pages (report.py). Ordering, the RSS feed, the
# sitemap and the JSON-LD still use the dates.
SITE["show_dates"] = bool(SITE.get("show_dates", True))

if not SITE.get("contact_email") and not SITE.get("contact_form_action"):
    print("=" * 70)
    print("WARNING: neither contact_email nor contact_form_action is set in")
    print("site.yaml — the contact page has no working contact channel.")
    print("DO NOT SHIP THIS BUILD.")
    print("=" * 70)


def _is_placeholder(v):
    return not str(v or "").strip() or "TODO" in str(v)


# Prices: shown only when show_prices is true; the range line additionally
# needs both ends filled in (never renders a TODO).
SITE["show_prices"] = bool(SITE.get("show_prices"))
SITE["show_price_range"] = (
    SITE["show_prices"]
    and not _is_placeholder(SITE.get("price_range_low"))
    and not _is_placeholder(SITE.get("price_range_high")))

DEMO_TAG = "Demonstration · public data · not client work"  # the one label for demonstrations (cards, eyebrows, headers)
WORK_LABEL = "Demonstrations built on public data. None is client work."  # said once, on /research/
WORK_MARKERS = ("Open dataset", "DOI", "Reproducible code", "Datasheet")  # shown only where true
SITE["demo_tag"] = DEMO_TAG

if "pensacolastate" in SITE.get("contact_form_action", ""):
    print("NOTE: contact box delivers to the PSC address (interim). Swap")
    print("site.yaml contact_form_action to the Threshold Data Sciences")
    print("address once it exists.")


# ---------------------------------------------------------------- content ----

def _reject_placeholders(meta, path):
    """A non-draft issue with placeholder metadata must never publish.

    This site's claim is a citable record cross-linked to public posts;
    plausible-looking wrong metadata is worse than an obvious gap. Files with
    placeholders may sit in the repo, but only as draft: true.
    """
    problems = []
    if "TBC" in str(meta.get("title", "")):
        problems.append("title contains TBC")
    if "TODO" in str(meta.get("summary", "")):
        problems.append("summary contains TODO")
    if not meta.get("date"):
        problems.append("date is missing")
    if problems:
        sys.exit(
            f"BUILD FAILED: {path.name} is published (not draft: true) but "
            f"still has placeholder metadata: {'; '.join(problems)}.\n"
            "Fill in verified values from the published record, or mark the "
            "file draft: true."
        )


DATA_DIR = CONTENT / "data"
_unverified_figures = []   # (file, fig id) on non-draft pages — fails build
_figure_count = 0
_public_csvs = set()       # data_public CSVs to copy into dist/static/data/


def _focusable_table(html_block, title):
    """M26 (review, 2026-11-28): a figure's data table scrolls inside a region keyboard users can reach, named after
    the figure, as the body tables are. Added here, not in figures.py, so every chart renders byte for byte as before
    (tests/test_existing_figures_unchanged.py)."""
    old = '<details class="fig-data"><summary>View data table</summary><div class="table-scroll">'
    new = ('<details class="fig-data"><summary>View data table</summary><div class="table-scroll" tabindex="0" '
           f'role="region" aria-label="Data table: {html.escape(title)}">')
    return html_block.replace(old, new)


def _process_figures(meta, body, path):
    """Render each front-matter figure to inline SVG and place it in the
    body — at its [figure:fig-id] marker if present, else appended.

    Verification guard: figures carry a stronger claim than prose, so a
    figure on a published (non-draft) page with verified: false FAILS the
    build. Data may sit in content/data/ while it is checked against the
    primary source; it cannot ship unverified by accident."""
    global _figure_count
    for fig in meta.get("figures", []) or []:
        if not fig.get("verified"):
            _unverified_figures.append(f"{path.name}: {fig.get('id', '?')}")
            continue
        html_block = _focusable_table(figlib.render_figure(fig, DATA_DIR), fig.get("title", ""))
        _figure_count += 1
        if fig.get("data_public"):
            _public_csvs.add(fig["data"])
        marker = f'<p>[figure:{fig["id"]}]</p>'
        if marker in body:
            body = body.replace(marker, html_block)
        else:
            body += html_block
    return body


def _citation(meta, container):
    """APA-style citation string, generated from front matter only."""
    title = str(meta["title"]).rstrip()
    if title[-1:] not in ".?!":
        title += "."
    year = meta["iso_date"][:4]
    return (f"{SITE['author']['citation_name']} ({year}). {title} "
            f"{container}{SITE['name']}. {SITE['base_url']}{meta['url']}")


def load_issues():
    """Returns (published issues, draft slugs). Drafts appear in NO output;
    the slugs are kept so the build can verify they never leak."""
    issues, draft_slugs = [], []
    for path in sorted((CONTENT / "threshold-effects").glob("*.md")):
        meta, body = parse_md(path)
        n = int(meta["number"])
        if meta.get("draft"):
            draft_slugs.append(f"no-{n:03d}")
            continue
        _reject_placeholders(meta, path)
        meta["number_label"] = f"No. {n:03d}"
        meta["slug"] = f"no-{n:03d}"
        meta["url"] = f"/threshold-effects/{meta['slug']}/"
        meta["body"] = _process_figures(meta, body, path)
        meta["display_date"] = fmt_date(meta["date"])
        meta["iso_date"] = iso_date(meta["date"])
        if meta.get("updated") and iso_date(meta["updated"]) != meta["iso_date"]:
            meta["display_updated"] = fmt_date(meta["updated"])
            meta["iso_updated"] = iso_date(meta["updated"])
        meta["citation"] = _citation(
            meta, f"Threshold Effects, {meta['number_label']}. ")
        issues.append(meta)
    issues.sort(key=lambda m: m["number"], reverse=True)
    return issues, draft_slugs


TOC_CHAPTER = re.compile(r"\d+\.\s")  # numbered chapters ("1. Anatomy of a storm") are listed under their part


def page_toc(body: str) -> list:
    """"On this page" entries for a page with `toc: true`: every h2, with the numbered h3 chapters under it, and How to
    cite where the template places it (the cite_inline marker). Built from the rendered headings, so it can't drift."""
    body = body.replace("<!-- how-to-cite -->", '<h2 id="how-to-cite">How to cite</h2>')
    toc = []
    for level, hid, inner in re.findall(r'<h([23]) id="([^"]+)">(.*?)</h\1>', body, flags=re.S):
        text = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        if level == "2":
            toc.append({"id": hid, "text": text, "children": []})
        elif TOC_CHAPTER.match(text) and toc:
            toc[-1]["children"].append({"id": hid, "text": text})
    return toc


VERSION_DOI_TOKEN = "@@VERSIONDOI@@"  # written by the hurricane project's step 11 where the version DOI belongs


def _version_doi(meta):
    """Round 2 (2026-11-28): a data release's version DOI is minted by Zenodo only when the release is published, so
    it lives here (site.yaml: hurricane_version_doi), never in the data repository. When it is set the page shows it;
    otherwise the page cites the concept DOI with the version number, as the archive does."""
    d = meta["dataset"]
    doi = (SITE.get("hurricane_version_doi") or "").strip() or None
    d["version_doi"] = doi
    # 4.0.1 (2026-12-01): the version the DOI was minted for; it differs from the page's data version between a
    # presentation-only release and its own DOI, and then the citation names the DOI's version, never the page's.
    d["version_doi_version"] = (str(SITE.get("hurricane_version_doi_version") or "").strip() or d["version"]) \
        if doi else d["version"]
    if doi:
        concept = f"https://doi.org/{d['concept_doi']}"
        d["citations"]["version"] = d["citations"]["version"].replace(concept, f"https://doi.org/{doi}")
        if d["version_doi_version"] != d["version"]:
            d["citations"]["version"] = d["citations"]["version"].replace(
                f"(Version {d['version']})", f"(Version {d['version_doi_version']})")
            sentence = (f' Version {html.escape(d["version_doi_version"])}\'s own DOI is <a href="https://doi.org/'
                        f'{html.escape(doi)}">doi:{html.escape(doi)}</a>; version {html.escape(d["version"])} changes '
                        "no data value.")
        else:
            sentence = (f' Its own DOI is <a href="https://doi.org/{html.escape(doi)}">doi:{html.escape(doi)}</a>.')
    else:
        sentence = ""
    meta["body"] = meta["body"].replace(VERSION_DOI_TOKEN, sentence)
    if VERSION_DOI_TOKEN in meta["body"]:
        raise SystemExit("version DOI token left on the page")


def load_analysis():
    pieces, draft_slugs = [], []
    for path in sorted((CONTENT / "analysis").glob("*.md")):
        meta, body = parse_md(path)
        if meta.get("draft"):
            draft_slugs.append(path.stem)
            continue
        meta["slug"] = path.stem
        meta["url"] = f"/analysis/{meta['slug']}/"
        meta["body"] = _process_figures(meta, body, path)
        if meta.get("dataset"):
            _version_doi(meta)
        if meta["slug"] in report.REPORT_PAGES:  # 4.0.1: three report pages (report.py), rendered in main()
            meta["report"] = True
            meta["toc"] = None
            meta["report_parts"] = report.split(meta["body"])
        elif meta.get("toc"):
            meta["toc"] = page_toc(meta["body"])
        meta["display_date"] = fmt_date(meta["date"])
        meta["iso_date"] = iso_date(meta["date"])
        if meta.get("updated") and iso_date(meta["updated"]) != meta["iso_date"]:
            meta["display_updated"] = fmt_date(meta["updated"])
            meta["iso_updated"] = iso_date(meta["updated"])
        meta["citation"] = _citation(meta, "")
        pieces.append(meta)
    pieces.sort(key=lambda m: m["iso_date"], reverse=True)
    return pieces, draft_slugs


def load_pages():
    pages = {}
    for path in sorted((CONTENT / "pages").glob("*.md")):
        meta, body = parse_md(path)
        if meta.get("draft"):
            continue
        if "TODO" in body:
            sys.exit(
                f"BUILD FAILED: pages/{path.name} is published (not "
                "draft: true) but its body still contains TODO text. "
                "Replace the TODO blocks or mark the page draft: true."
            )
        meta["body"] = body
        pages[path.stem] = meta
    return pages


def load_services():
    data = load_yaml(CONTENT / "services.yaml")
    services = data.get("services", [])
    for svc in services:
        svc["url"] = f"/services/#{svc['slug']}"
    return services, data.get("entry_offers", [])


def audit_numbers(path):
    """The OSHA audit's own output (demos/results/osha_audit.json): the counts its Work card states."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    strata = d["step3d_estimate"]["main"]["y_counts"].values()
    return {"raw_names": d["step2_naive"]["distinct_raw_employer_names"],
            "final_employers": d["step3c_final"]["final_counts"]["by_name"],
            "labeled_pairs": sum(n for _, n in strata)}


def fill_what(text, path):
    """A Work card's "what it is" line with its numbers taken from the example's output file, never typed."""
    nums = {k: f"{v:,}" for k, v in audit_numbers(path).items()}
    out = text.format(**nums)
    if "{" in out or "}" in out:
        sys.exit(f"BUILD FAILED: unfilled number in work.yaml what line: {out!r}")
    return out


def load_work(services, analysis):
    """Worked examples from work.yaml plus every published analysis page.
    in_progress items are kept apart and never presented as finished; a
    TODO target date is simply not shown."""
    by_question = {s["question"]: s for s in services}
    live, in_progress, research = [], [], []
    for item in load_yaml(CONTENT / "work.yaml") or []:
        if item.get("draft"):                       # hidden while its page is a draft
            continue
        status = item.get("status")
        if item.get("section") == "research":       # hosted elsewhere; never a service's worked example
            if status != "live" or not item.get("url"):
                sys.exit(f"BUILD FAILED: research item {item.get('title')!r} must be live and have a url.")
            if item.get("question") or item.get("home_card") or item.get("featured"):
                sys.exit(f"BUILD FAILED: research item {item.get('title')!r} cannot have a question, "
                         "home_card or featured: it is not a worked example for any service.")
            for field in ("title", "summary", "data_note", "url", "what"):
                if "TODO" in str(item.get(field) or ""):
                    sys.exit(f"BUILD FAILED: work.yaml item {item.get('title')!r} has TODO in {field}.")
            bad = [m for m in item.get("markers") or [] if m not in WORK_MARKERS]
            if bad:
                sys.exit(f"BUILD FAILED: work.yaml item {item.get('title')!r} has unknown markers {bad}; "
                         f"use only {WORK_MARKERS}.")
            item.update(question="", service=None, methods=item.get("methods") or [],
                        markers=item.get("markers") or [], target_date="")
            research.append(item)
            continue
        if status not in ("live", "in_progress"):
            sys.exit(f"BUILD FAILED: work.yaml item {item.get('title')!r} has "
                     f"status {status!r}; use live or in_progress.")
        q = item.get("question")
        if q not in by_question:
            sys.exit(f"BUILD FAILED: work.yaml item {item.get('title')!r} "
                     f"question {q!r} matches no service in services.yaml.")
        for field in ("title", "summary", "data_note", "url", "what"):
            if "TODO" in str(item.get(field) or ""):
                sys.exit(f"BUILD FAILED: work.yaml item {item.get('title')!r} "
                         f"has TODO in {field}.")
        if status == "live" and not item.get("url"):
            sys.exit(f"BUILD FAILED: live work item {item.get('title')!r} "
                     "has no url.")
        item["service"] = by_question[q]
        if _is_placeholder(item.get("target_date")):
            item["target_date"] = ""
        item["methods"] = item.get("methods") or []
        if item.get("what_numbers"):
            item["what"] = fill_what(item["what"], HERE / item["what_numbers"])
        item["markers"] = item.get("markers") or []
        bad = [m for m in item["markers"] if m not in WORK_MARKERS]
        if bad:
            sys.exit(f"BUILD FAILED: work.yaml item {item.get('title')!r} has unknown markers {bad}; "
                     f"use only {WORK_MARKERS}.")
        (live if status == "live" else in_progress).append(item)
    listed = {w.get("url") for w in live + in_progress + research}
    for piece in analysis:
        if piece["url"] in listed:      # already in work.yaml (with its question)
            continue
        live.append({
            "title": piece["title"], "url": piece["url"],
            "question": piece.get("question", ""),
            "service": by_question.get(piece.get("question")),
            "summary": piece.get("summary", ""),
            "methods": piece.get("methods_list", []) or [],
            "data_note": "", "status": "live", "target_date": "",
        })
    return live, in_progress, research


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ------------------------------------------------------------------ feeds ----

def build_rss(issues):
    base = SITE["base_url"]
    items = []
    for i in issues:
        items.append(
            "<item>"
            f"<title>{html.escape(i['number_label'] + ' — ' + i['title'])}</title>"
            f"<link>{base}{i['url']}</link>"
            f'<guid isPermaLink="true">{base}{i["url"]}</guid>'
            f"<pubDate>{rfc822(i['date'])}</pubDate>"
            f"<description>{html.escape(i.get('summary', ''))}</description>"
            "</item>"
        )
    last_build = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S GMT")
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        f"<title>Threshold Effects</title>"
        f"<link>{base}/threshold-effects/</link>"
        f'<atom:link href="{base}/threshold-effects/feed.xml" rel="self" '
        'type="application/rss+xml"/>'
        f"<description>{html.escape(SITE['series_description'])}</description>"
        "<language>en-us</language>"
        f"<lastBuildDate>{last_build}</lastBuildDate>"
        + "".join(items)
        + "</channel></rss>\n"
    )
    write("threshold-effects/feed.xml", rss)


def build_sitemap(urls):
    base = SITE["base_url"]
    lastmod = datetime.now(timezone.utc).strftime("%Y-%m-%d")  # the build date, for every URL (14 Dec)
    entries = "".join(f"<url><loc>{base}{u}</loc><lastmod>{lastmod}</lastmod></url>" for u in urls)
    write(
        "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + entries
        + "</urlset>\n",
    )


def build_robots():
    write(
        "robots.txt",
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE['base_url']}/sitemap.xml\n",
    )


# --------------------------------------------------- per-issue social cards --

INK_RGB = (15, 35, 56)
CARD_MUTED = (184, 190, 195)   # 72% white over Ink
CARD_W, CARD_H = 1200, 630


def _ttf(woff2_name):
    """Convert a shipped woff2 to a cached TTF Pillow can load (fonttools +
    brotli — pure pip wheels, no system packages)."""
    from fontTools.ttLib import TTFont
    out = Path(tempfile.gettempdir()) / f"tds-{woff2_name}.ttf"
    if not out.exists():
        f = TTFont(STATIC / "fonts" / woff2_name)
        f.flavor = None
        f.save(out)
    return out


def _wrap(draw, text, font, max_width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def issue_card(issue):
    """1200x630 share card: Ink field, mono issue number, serif title."""
    from PIL import Image, ImageDraw, ImageFont
    serif = ImageFont.truetype(str(_ttf("source-serif-4-600.woff2")), 76)
    mono = ImageFont.truetype(str(_ttf("ibm-plex-mono-500.woff2")), 34)

    img = Image.new("RGB", (CARD_W, CARD_H), INK_RGB)
    d = ImageDraw.Draw(img)
    margin = 90
    d.text((margin, 110), f"{issue['number_label'].upper()}  ·  THRESHOLD EFFECTS",
           font=mono, fill=CARD_MUTED)
    lines = _wrap(d, issue["title"], serif, CARD_W - 2 * margin)
    if len(lines) > 3:
        serif = ImageFont.truetype(str(_ttf("source-serif-4-600.woff2")), 58)
        lines = _wrap(d, issue["title"], serif, CARD_W - 2 * margin)
    y = 210
    for line in lines:
        d.text((margin, y), line, font=serif, fill=(255, 255, 255))
        y += int(serif.size * 1.22)
    out = DIST / "static" / "img" / "og" / f"{issue['slug']}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return f"/static/img/og/{issue['slug']}.png"


# ------------------------------------------------------------------ build ----

def _verify_drafts_excluded(draft_slugs):
    """Regression check: draft slugs must appear nowhere in the output."""
    if not draft_slugs:
        print("draft check: no drafts in content/")
        return
    haystacks = [DIST / "sitemap.xml", DIST / "threshold-effects" / "feed.xml",
                 DIST / "index.html", DIST / "threshold-effects" / "index.html"]
    # Category pages and issue pages (related-issue blocks) are also surfaces
    # a draft could leak into.
    haystacks += list((DIST / "threshold-effects").rglob("index.html"))
    haystacks += [DIST / "work" / "index.html", DIST / "analysis" / "index.html"]
    leaks = []
    for slug in draft_slugs:
        for hay in haystacks:
            if hay.exists() and f"/{slug}/" in hay.read_text(encoding="utf-8"):
                leaks.append(f"{slug} referenced in {hay.relative_to(DIST)}")
        if (DIST / "threshold-effects" / slug).exists() or \
                (DIST / "analysis" / slug).exists():
            leaks.append(f"{slug} has a rendered page in dist/")
    if leaks:
        sys.exit("BUILD FAILED: draft content leaked into output:\n  "
                 + "\n  ".join(leaks))
    print(f"draft check: {len(draft_slugs)} draft file(s) verified absent "
          "from sitemap, feed, homepage, archive, and rendered pages")


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()

    issues, issue_drafts = load_issues()
    analysis, analysis_drafts = load_analysis()

    # Figure verification guard (see _process_figures).
    if _unverified_figures:
        sys.exit(
            "BUILD FAILED: figures with verified: false on published "
            "(non-draft) pages:\n  " + "\n  ".join(_unverified_figures)
            + "\nCheck each dataset against its primary source, then set "
            "verified: true — or mark the page draft: true."
        )
    print(f"figure check: {_figure_count} verified figure(s) rendered, "
          "0 unverified on published pages")

    # The sample deliverable (Phase 2): the Medicaid analysis plan, word for word, as a PDF (sample_pdf.py). Rendered
    # first so its page count can go in the link text; copied into dist/static/samples/ after the static assets.
    plan_md = HERE / "demos" / "docs" / "analysis_plan.md"
    sample_tmp = Path(tempfile.gettempdir()) / "tds-sample-analysis-plan.pdf"
    SITE["sample_pdf"] = None
    if plan_md.exists():
        import sample_pdf
        SITE["sample_pdf"] = {"url": "/static/samples/sample-analysis-plan.pdf",
                              "pages": sample_pdf.render(plan_md, sample_tmp, _ttf)}
    else:  # only in partial copies of the repository (some tests); tests/test_phase2.py checks the real build has it
        print("sample PDF: skipped (demos/docs/analysis_plan.md not in this copy); its links are left out")

    pages = load_pages()
    SITE["has_methods"] = "methods" in pages
    sample_link = ""
    if SITE["sample_pdf"]:
        sample_link = ('<p><a class="text-link" href="/sample-analysis-plan/">See a sample analysis plan'
                       '<span aria-hidden="true">&nbsp;&rarr;</span></a></p>')
    research = load_yaml(CONTENT / "research.yaml") or []
    research_html = env.get_template("_research_list.html").render(
        research=research, site=SITE)
    for page in pages.values():
        page["body"] = page["body"].replace("<p>[research-list]</p>",
                                            research_html).replace("<p>[sample-pdf]</p>", sample_link)
        if "<p>[dataset-doi]</p>" in page["body"]:  # About (Phase 2b): the dataset's DOI, as a link and copyable text
            hd = next((p["dataset"] for p in analysis if p.get("report")), None)
            doi_html = (f'<p class="doi-line">Dataset DOI (all versions): <a href="https://doi.org/{html.escape(hd["concept_doi"])}">'
                        f'<code>{html.escape(hd["concept_doi"])}</code></a></p>') if hd else ""
            page["body"] = page["body"].replace("<p>[dataset-doi]</p>", doi_html)
    services, entry_offers = load_services()
    work_live, work_in_progress, work_research = load_work(services, analysis)
    # A service card links to a worked example only if the service allows it (services.yaml worked_example)
    hidden = {s["question"] for s in services if s.get("worked_example") is False}
    questions_with_work = {w["question"] for w in work_live} - hidden
    featured = [w for w in work_live if w.get("featured")]
    if len(featured) != 1:
        sys.exit(f"BUILD FAILED: work.yaml must mark exactly one live item featured (found {len(featured)}).")
    question_examples = {}  # the home page's question cards link to their own example
    for w in work_live:
        if w.get("home_card"):
            if w["question"] in hidden:
                sys.exit(f"BUILD FAILED: home_card example for {w['question']!r}, whose service has "
                         "worked_example: false.")
            if w["question"] in question_examples:
                sys.exit(f"BUILD FAILED: two home_card examples for {w['question']!r}.")
            question_examples[w["question"]] = w["url"]
    press = load_yaml(CONTENT / "press.yaml") or []

    # Category cross-links (from content, never hardcoded).
    for i in issues:
        if i.get("category"):
            i["category_url"] = (f"/threshold-effects/category/"
                                 f"{slugify(i['category'])}/")

    urls = ["/"]

    # Phase 2b/2c: share images for the main pages (drawn after the static copy), the recovery chart (Research page),
    # the last-updated dates and the sample deliverable page.
    og_jobs = []

    def og(slug, title):
        og_jobs.append((slug, title))
        return {"og_image": f"/static/img/og/page-{slug}.png", "og_image_width": 1200, "og_image_height": 630,
                "og_image_alt": f"Threshold Data Sciences: {title}"}

    study = next((piece for piece in analysis if piece.get("report")), None)  # the open study
    chart = site_extras.recovery_chart(STATIC / "data" / "hurricane-story-recovery.csv",
                                       STATIC / "data" / "hurricane-story-peaks.csv",
                                       study["url"] if study else "/analysis/when-the-network-goes-dark/")
    print(f"restoration chart: {chart['n_lines']} lines drawn for {chart['n_storms']} storms in the recovery CSV "
          f"({chart['years'][0]}–{chart['years'][1]})")
    story = json.loads((CONTENT / "data" / "hurricane-story.json").read_text(encoding="utf-8"))
    SITE["sample_page"] = "/sample-analysis-plan/" if SITE["sample_pdf"] else None
    env.globals["engagement_steps"] = site_extras.engagement_steps(CONTENT / "pages" / "how-i-work.md")

    # Home
    # Phase 2c (mockups_v4/HomeD): each question's related item is its home_card example (never one for a service
    # with worked_example: false; checked above); "Also in the research" shows the featured essay (site.yaml
    # home_featured_issue; the newest issue if unset or not published) and a link to all research (14 Dec).
    home_related = {w["question"]: w for w in work_live if w.get("home_card") and w["question"] not in hidden}
    featured_issue = next((i for i in issues if i.get("number") == SITE.get("home_featured_issue")),
                          issues[0] if issues else None)
    render("home.html", "index.html", **og("home", "Analysis you can defend."),
           press=press, services=services, home_related=home_related,
           featured_issue=featured_issue, study=study,
           n_storms=story["values"]["n_storms"]["value"], storm_years=chart["years"], page_url="/")

    # Services
    report_reuse = next((piece["report_parts"]["if-this-were-your-data"] for piece in analysis
                         if piece.get("report")), "")
    services_examples = {}  # the worked-example box under each service (work.yaml services_example)
    for w in work_live:
        if w.get("services_example"):
            if w["question"] in services_examples:
                sys.exit(f"BUILD FAILED: two services_example items for {w['question']!r}.")
            services_examples[w["question"]] = w
    render("services.html", "services/index.html",
           services=services, entry_offers=entry_offers, report_reuse=report_reuse,
           services_examples=services_examples, **og("services", "Three practice areas. Fixed scope, agreed in writing."),
           updated=site_extras.last_updated(HERE, ["content/services.yaml"]),
           questions_with_work=questions_with_work, page_url="/services/",
           schema_extra=collection_node(
               "Services", "/services/",
               "Impact Evaluation, Data & Measurement Audit, and "
               "Forecasting & Planning from Threshold Data Sciences."))
    urls.append("/services/")

    # Research (Phase 2: was /work/, which now redirects here)
    render("work.html", "research/index.html", **og("research", "Research: open studies, data audits and essays"),
           updated=site_extras.last_updated(HERE, ["content/work.yaml", "content/analysis", "content/threshold-effects"]),
           live=[{**w, "iso_date": next((p["iso_date"] for p in analysis if p["url"] == w.get("url")), None),
                  "display_date": next((p["display_date"] for p in analysis if p["url"] == w.get("url")), None)}
                 for w in work_live if not study or w.get("url") != study["url"]],
           in_progress=work_in_progress, research=work_research, work_label=WORK_LABEL,
           study=study, chart=chart, issues=issues, publications=sorted(research, key=lambda r: -int(r["year"])),
           page_url="/research/",
           schema_extra=collection_node(
               "Research", "/research/",
               "Studies, analyses and writing on public data from Threshold Data Sciences."))
    urls.append("/research/")

    # Threshold Effects archive + issues
    categories = sorted({i["category"] for i in issues if i.get("category")})
    render("te_index.html", "threshold-effects/index.html",
           issues=issues, categories=categories,
           page_url="/threshold-effects/",
           schema_extra=collection_node(
               "Threshold Effects", "/threshold-effects/",
               SITE["series_description"]))
    urls.append("/threshold-effects/")
    for idx, issue in enumerate(issues):
        newer = issues[idx - 1] if idx > 0 else None
        older = issues[idx + 1] if idx + 1 < len(issues) else None
        related = [i for i in issues
                   if i.get("category") == issue.get("category")
                   and i["slug"] != issue["slug"]][:3] \
            if issue.get("category") else []
        render("issue.html", f"threshold-effects/{issue['slug']}/index.html",
               issue=issue, newer=newer, older=older, related=related,
               page_url=issue["url"],
               og_image=f"/static/img/og/{issue['slug']}.png",
               schema_extra=article_node(issue, in_series=True))
        urls.append(issue["url"])

    # Category pages — only categories with published issues.
    for cat in categories:
        cat_issues = [i for i in issues if i.get("category") == cat]
        cat_url = f"/threshold-effects/category/{slugify(cat)}/"
        render("category.html",
               f"threshold-effects/category/{slugify(cat)}/index.html",
               category=cat, issues=cat_issues, page_url=cat_url,
               schema_extra=collection_node(
                   f"Threshold Effects — {cat}", cat_url,
                   f"Threshold Effects issues in the {cat} category."))
        urls.append(cat_url)

    # Analysis
    render("analysis_index.html", "analysis/index.html",
           pieces=analysis, page_url="/analysis/",
           schema_extra=collection_node(
               "Analysis", "/analysis/",
               "Longer data work from Threshold Data Sciences: named "
               "sources and visible methods notes."))
    urls.append("/analysis/")
    deferred = []
    for piece in analysis:
        if piece.get("report"):
            urls += render_report(piece, deferred)
            continue
        extra = article_node(piece)
        if piece.get("dataset"):
            extra = [{**extra, "@id": f"{SITE['base_url']}{piece['url']}#article",
                      "isBasedOn": {"@id": f"{SITE['base_url']}{piece['url']}#dataset"}}, dataset_node(piece)]
        render("analysis.html", f"analysis/{piece['slug']}/index.html",
               piece=piece, page_url=piece["url"],
               # a page-specific link preview when the front matter has one (og_image, its alt text and size)
               og_image=piece.get("og_image"), og_image_alt=piece.get("og_image_alt"),
               og_image_width=piece.get("og_image_width"), og_image_height=piece.get("og_image_height"),
               schema_extra=extra)
        urls.append(piece["url"])

    # Retired URLs: meta-refresh + canonical stubs (GitHub Pages has no
    # server-side redirects). Not in the sitemap.
    for old, new, label in (("/advisory/", "/services/", "Services"),
                            ("/work/", "/research/", "Research"),
                            # renamed category (14 Dec): AI Governance -> Technology Governance
                            ("/threshold-effects/category/ai-governance/",
                             "/threshold-effects/category/technology-governance/", "Technology Governance")):
        tpl = env.get_template("redirect.html")
        write(old.strip("/") + "/index.html",
              tpl.render(site=SITE, target=new, label=label))

    # Markdown-driven pages
    page_og = {"about": f"Timothy D. Spivey, {SITE['author']['job_title']}", "how-i-work": "How an engagement runs"}
    for slug, page in pages.items():
        tpl = page.get("template", "page.html")
        extra = og(slug, page_og[slug]) if slug in page_og else {}
        if tpl == "how_i_work.html":  # the first section is drawn as the diagram (_process.html) from the same list
            first = page["body"].index('<h2 id="how-an-engagement-runs">')
            page["body_rest"] = page["body"][page["body"].index("<h2", first + 3):]
            faq = faq_node(page["body"], f"/{slug}/")
            if faq:
                extra["schema_extra"] = faq
        render(tpl, f"{slug}/index.html", page=page, page_url=f"/{slug}/", **extra)
        urls.append(f"/{slug}/")

    # The sample deliverable page (Phase 2b): the plan's own headings, with the PDF's page numbers
    if SITE["sample_page"]:
        render("sample.html", "sample-analysis-plan/index.html", page_url="/sample-analysis-plan/",
               contents=site_extras.plan_contents(plan_md, sample_pdf.SECTIONS),
               **og("sample-analysis-plan", "Sample deliverable: an analysis plan"))
        urls.append("/sample-analysis-plan/")

    # Contact-form landing page (noindex, excluded from sitemap)
    if SITE.get("contact_form_action"):
        render("thanks.html", "contact/thanks/index.html", latest_issue=issues[0] if issues else None,
               page_url="/contact/thanks/")

    # 404
    render("404.html", "404.html", page_url="/404.html")

    build_rss(issues)
    build_sitemap(urls)
    build_robots()

    # Static assets. CNAME is copied to the output root separately (GitHub
    # Pages requires it there to keep the custom domain across deploys).
    shutil.copytree(STATIC, DIST / "static",
                    ignore=shutil.ignore_patterns("CNAME"))
    for fav in ("favicon.svg", "favicon-32.png", "apple-touch-icon.png", "favicon.ico"):
        src = STATIC / "img" / fav
        if src.exists():
            shutil.copy(src, DIST / fav)
    cname = STATIC / "CNAME"
    if cname.exists():
        shutil.copy(cname, DIST / "CNAME")
    # .nojekyll stops GitHub Pages running Jekyll over the output (Jekyll
    # would drop files and directories that begin with an underscore).
    (DIST / ".nojekyll").write_text("")

    if SITE["sample_pdf"]:
        (DIST / "static" / "samples").mkdir(parents=True, exist_ok=True)
        shutil.copy(sample_tmp, DIST / "static" / "samples" / "sample-analysis-plan.pdf")
        print(f"wrote static/samples/sample-analysis-plan.pdf ({SITE['sample_pdf']['pages']} pages)")

    for slug, title in og_jobs:  # the main pages' share images (Phase 2b)
        site_extras.og_card(DIST / "static" / "img" / "og" / f"page-{slug}.png", title, _ttf)

    # Per-issue share cards (after copytree so dist/static exists).
    for issue in issues:
        issue_card(issue)
    for job in deferred:  # the report's chart PNGs, share images and static storm grid
        job()

    # Public datasets: only CSVs behind a verified, data_public figure.
    for name in sorted(_public_csvs):
        (DIST / "static" / "data").mkdir(parents=True, exist_ok=True)
        shutil.copy(DATA_DIR / name, DIST / "static" / "data" / name)
        print("wrote static/data/" + name)

    _verify_drafts_excluded(issue_drafts + analysis_drafts)

    print("Google Analytics tag: " + ("included (SITE_ENV=production)" if SITE["production"]
                                      else "left out (not a production build)"))
    print(f"\nBuilt {len(urls)} pages, {len(issues)} issues, "
          f"{len(analysis)} analysis pieces -> dist/")


if __name__ == "__main__":
    main()
