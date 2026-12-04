# Threshold Data Sciences — site

Static site for [thresholddatasciences.com](https://thresholddatasciences.com):
the independent analytics practice of Timothy D. Spivey — services, worked
examples, the Threshold Effects series, and the practice's policies. Python generator, no CMS, no database, no JS framework.
The site works fully with JavaScript disabled. One exception, by design: the
"When the Network Goes Dark" report pages add an interactive county map and
lookup built on self-hosted d3 and topojson (`static/js/vendor/`); the rest of
each page, including every chart and data table, renders without them.

## Build

```
pip install -r requirements.txt
python build.py
```

Output goes to `dist/`. That's the entire toolchain.

## Tests

```
pip install -r requirements.txt pytest==9.2.0
python -m pytest -q tests          # site: build guards, figures, page guard, analytics tag
cd demos && pip install -r requirements.txt && python -m pytest -q   # analysis code behind the worked examples
```

`.github/workflows/tests.yml` runs both suites on every push and pull request.
The deploy workflow runs the site tests before it builds: a failing test
publishes nothing. `tests/test_report_browser.py` needs Selenium and Chrome and
skips itself without them. `tests/test_page_guard.py`'s check of the built page
needs `dist/` and also skips in CI, because the tests run before the build;
the build enforces the same guard on every page it writes (`build.py`, via
`page_guard.check`).

## Adding a Threshold Effects issue

Create one file — `content/threshold-effects/no-012.md`:

```yaml
---
number: 12
title: "The Title"
category: "Regulation"        # drives the archive's category filter
date: 2026-09-01
updated: 2026-09-01           # show an "Updated" line by setting this later
summary: "One or two sentences. Used on the archive index and in OG tags."
linkedin_url: ""              # optional
---

Body in plain Markdown. Cite primary sources as inline links with
descriptive labels. Footnotes, tables, and blockquotes are styled.
```

Run `python build.py`. The archive, the homepage latest-issues block, the RSS
feed, and the sitemap all regenerate from the content directory — there is
nothing else to edit.

`draft: true` in any front matter excludes that file from all output (pages,
feeds, sitemap). Use it for unfinished pieces and for backfill files whose
metadata isn't verified yet.

**Content integrity rules.** This site's entire claim is a citable record,
and issues cross-link to public posts anyone can verify:

- Every title, date, category, and summary comes from the published record —
  never from memory, never invented, never "close enough."
- The build **fails** if a non-draft issue has a title containing `TBC`, a
  summary containing `TODO`, or no date. Placeholder files sit in the repo as
  `draft: true` until their verified values are supplied.
- Tooling (including AI assistants) must never generate content for this
  site — structure, markup, and styling only.

## Services, work and prices

- `content/services.yaml` — the three services (one per buyer question:
  "Did it work?", "Can you trust the number?", "What happens next?") and the
  entry offers. Drives `/services/` and the home page question cards.
- `content/work.yaml` — worked examples for `/work/`. `status: live` or
  `in_progress`; in-progress items render under "In progress" and are never
  presented as finished; a `TODO` target date is hidden. Every published
  analysis page joins `/work/` automatically. The label is stated once, at
  the top of `/work/`: "Demonstrations built on public data. None is client
  work." (`WORK_LABEL` in `build.py`). A per-item tag appears on 4 pages:
  "Demonstration · Public data · Not client work" (`DEMO_TAG`) on `/analysis/`
  and the Medicaid and OSHA analysis pages, and its short form "Demonstration
  · Public data" (`FEATURED_LABEL`) on the home page's featured example. The
  home page features the live item marked `featured: true` (exactly one).
  The build fails on an unknown status, a
  question that matches no service, a live item without a URL, or TODO text
  in a rendered field.
- `site.yaml` — `show_prices` (false hides every price and shows "Priced in
  writing before work begins."); `price_range_low` / `price_range_high` (the
  range line stays hidden while either is TODO); `response_time`;
  `legal_line` (home hero, About, footer — switch to the registered LLC name
  only once Sunbiz shows it active); `about_headshot` (empty = no image).

Voice: first person singular. Never "we", "our team", "our clients",
"trusted", "proven". No client logos, testimonials or implied engagements.

## Adding an analysis piece

Create `content/analysis/<slug>.md`. Same front matter as an issue minus
`number`/`category`, plus:

```yaml
data_sources:                 # every source named and linkable
  - name: "FCC Form 477 deployment data"
    url: "https://..."
method: >-
  One-paragraph methods note, rendered visibly on the page.
download: "/static/data/<file>.csv"   # optional; put the CSV in static/data/
```

`content/analysis/example-analysis.md` demonstrates the full shape and is
marked `draft: true` so it never publishes.

## Figures (build-time SVG charts)

Charts are static SVG generated at build time by `figures.py` from CSVs in
`content/data/` — no JavaScript, no plotting library, no external service.
Types: `bar` (horizontal, optional `group` column), `column`, `line`, `dot`
(group means + annotation rows from the data), `timeline` (dated milestones
with the phase transition rendered as a step, riser in Signal).

Declare figures in front matter (see the commented blocks in `no-003.md`,
`no-007.md`, `no-011.md` for ready examples). Place a figure in the body
with a `[figure:fig-1]` marker on its own line, or it is appended after the
body. Every figure renders with a `<figcaption>` (title states the finding;
caption and sourced/retrieval line below), a "View data table" `<details>`
element, and — when `data_public: true` — a CSV download link; only CSVs
behind a verified public figure are copied into `dist/static/data/`.

**Verification guard: `verified: false` (the default) on any figure on a
published page FAILS the build.** Data sits in `content/data/` while it is
checked against the primary source; a figure ships only after `verified:
true` is set deliberately. Signal (`#C7621B`) appears at most once per
chart — named via `signal:` (annotation kind) or the timeline's transition
riser — and only to mark the threshold or point the argument turns on.
**No simulated data, ever**: an issue without a real dataset renders no
figure.

The three activation steps for a waiting figure: check the CSV against the
primary source, set `verified: true`, uncomment the `figures:` block.

## Methods page and corrections

`content/pages/how-i-work.md` is the published engagement page (process,
deliverables, standards, data handling, AI use).
`content/pages/methods.md` is a `draft: true` skeleton — the nav link and
page appear only when its TODO blocks are replaced with Tim's wording (the
build fails if a published page still contains TODO text). Corrections are
front-matter (`corrections:` list of `date` + `note`) rendered as a dated
block above the Sources and citation blocks; never generate an example.
Per-issue sources are front-matter (`sources:` list of `name`, `publisher`,
`date`, `url`) rendered at the foot of the page; empty list = no section.

## Research and press

- `content/research.yaml` — Published work only. No unpublished results.
  Rendered in the Writing section of `/about/` (`[research-list]` marker in
  `about.md`).
- `content/press.yaml` — press mentions. While empty, the homepage's
  "In the press" section is omitted entirely.

## The logo

The step-function mark **is** the logo — it encodes the firm's name, doubles
as the site's structural device (the section rules), and scales cleanly. It
is not a placeholder awaiting a commissioned design.

- `static/img/logo.svg` — the mark as shown on the Ink site header (white
  segments, Signal riser). Sized via CSS, never inlined into templates.
- `static/img/favicon.svg`, `favicon-32.png`, `apple-touch-icon.png` — the
  mark on white for browser tabs.
- `static/img/og-image.png` (1200×630) — Ink field, mark and wordmark
  centered.
- `python tools/make_placeholders.py` regenerates the three PNGs from the
  mark's geometry (needs `pillow`, `fonttools`, `brotli` for the wordmark
  type).

The wordmark beside the mark is HTML text in the display face; if a single
SVG lockup is ever wanted, only the `.brand` block in `templates/base.html`
changes. To replace the mark entirely: swap the files, rerun the build,
nothing else.

**Per-issue share cards.** The build also generates a 1200×630 card for
every published issue at `dist/static/img/og/no-0XX.png` (Ink field, mono
issue number, title in the display serif) and points that issue's
`og:image`/`twitter:image` at it, so shared links don't all look identical.
Drawn directly with Pillow — pinned pip wheels, no system packages, no SVG
rasterizer. Non-issue pages keep the global `og-image.png`.

**Citations.** Every issue and analysis page carries a "Cite this" block
generated from front matter (`citation_name` in `site.yaml` + title, year,
number, canonical URL) — never hand-written.

## Design system (for future edits)

- Palette: Ink `#0F2338`, Slate `#2E5A88`, Field `#F2F4F6`, Rule `#C9D1D8`,
  Signal `#C7621B`. **Signal is restricted** to the step-function riser (logo
  and section rules) and threshold lines in data charts. Never links,
  buttons, labels, or hover states.
- Type, all self-hosted in `static/fonts/` (SIL OFL licensed): Source Serif 4
  (display), IBM Plex Sans (body), IBM Plex Mono (issue numbers, dates,
  methods notes). No font CDN. The only third-party asset is the Google
  Analytics 4 script (see Analytics below).
- Buttons: primary = Ink field, white text; secondary = Ink outline, Ink
  text; in the Ink header the button inverts (white field, Ink text).
- Flat surfaces, square corners (2px max — currently 0), hairline rules, no
  shadows, no gradients, no motion, no photography (single exception: the
  optional `about_headshot`, on `/about/` only). The only images the site
  admits are charts generated from real data, each needing a text alternative
  or adjacent data table.

## Licensing

Split, deliberately:

- **Root `LICENSE` (MIT)** covers the software only: `build.py`,
  `templates/`, `static/css/`, `static/js/`, `tools/`, and the GitHub
  workflows and config in `.github/` (`deploy.yml`, `tests.yml`,
  `dependabot.yml`).
- **`content/LICENSE` (all rights reserved)** covers the written work in
  `content/` and the visual identity assets in `static/img/`. Quotation with
  attribution is welcome under normal fair use; anything more requires
  permission via the contact page. The About page's "Permissions" section
  states the same in plain language.

**Do not apply a Creative Commons license to the content.** CC licenses are
irrevocable, and future publishers may require transferable rights.
`/terms/` states the same split in plain language (its source carries a
"Have counsel review before taking paid work" comment).

## Deploy — GitHub Pages

Deployment is automatic: `.github/workflows/deploy.yml` builds on every push
to `main` (Python 3.12, pinned requirements) and publishes `dist/` via
`actions/deploy-pages`. Two output files GitHub Pages depends on, both
produced by `build.py`:

- `dist/CNAME` (sourced from `static/CNAME`) — keeps the custom domain
  `thresholddatasciences.com` from resetting on each deploy.
- `dist/.nojekyll` — stops GitHub running Jekyll over the output, which
  would drop files and directories beginning with an underscore.

One-time setup in the GitHub repo: **Settings → Pages → Source: GitHub
Actions**, then set the custom domain and enable **Enforce HTTPS** once the
certificate issues. DNS (wherever the domain is managed): apex A records to
GitHub Pages (185.199.108.153, .109.153, .110.153, .111.153) and a `www`
CNAME to `ts2427.github.io`. Both are in place, and the Squarespace forward is
gone: as of 2026-12-04, `http://` and `www.` each 301 to
`https://thresholddatasciences.com/`.

**Contact is a form** posting via FormSubmit (formsubmit.co) to the address
in `site.yaml` `contact_form_action` — timothy@thresholddatasciences.com as
of 2026-08-25. **FormSubmit activation**: after the first submission, click
the link in the activation email that arrives in that inbox, or nothing is
delivered. `contact_email` (same address) shows on the page and joins the
JSON-LD Organization schema. The privacy policy describes the form and
FormSubmit; keep it in sync with any change here.

Analytics: Google Analytics 4 (added 2026-11-23). The Measurement ID is
`ga4_measurement_id` in `site.yaml`; `templates/_analytics.html` adds the tag
to every page through `base.html`, `redirect.html` and `report_share.html` (empty the ID to remove
it). **Production builds only:** the tag is included only when `SITE_ENV=production`,
which the deploy workflow sets on its build step. A plain `python build.py`
(local builds, previews, the audit and the tests) leaves it out, and the build
prints which it did. `tests/test_analytics_tag.py` checks that a default build
has no tag and a production build has it exactly once, in `<head>`, on every
page. As a second safeguard, `tools/a11y_audit.py` resolves Google's analytics
hosts to nowhere, so a test browser can never send a hit. To check the
production output locally: `SITE_ENV=production python build.py`. It sets the `_ga` and `_ga_<ID>` cookies; data retention is 2 months;
Google signals and ads personalization are off and no Google Ads account is
linked. There is no consent banner, by the author's decision, to revisit if
EU/UK traffic becomes meaningful. `/privacy/` describes all of this: change
it in the same commit as any change to the analytics setup.

## Accessibility audit

`python tools/a11y_audit.py` serves `dist/` locally and runs **axe-core
4.10.2** (WCAG 2.0/2.1/2.2 A+AA + best-practice rulesets) in headless Chrome
against every page in `dist/sitemap.xml` (redirect stubs are not in the sitemap). (axe via Selenium is used because the build
machine has Python and Chrome but not Node; the ruleset is the same engine
pa11y uses.)

**Result, 2026-12-04: PASS — 0 violations across all 34 pages in the
sitemap at 1280 px** (home, services, work, the archive and its six category
pages, issues No. 001–011, the analysis index, the three analysis pieces and
the hurricane report's Explore and Methods pages, about, accessibility,
contact, disclaimer, how-i-work, privacy, terms). The Methods page takes axe
about 40 s, over Selenium's 30 s default script timeout, so this run raised
that timeout; the script as committed stops there with a `TimeoutException`.

Manual checks in the 2026-08-25 pass (after revision pass 2, when 10 pages
were audited, also with 0 violations): skip-to-content link, visible focus states,
logical tab order, `prefers-reduced-motion` honored (no motion exists), no
horizontal scroll at 360px, all color token pairs ≥ 4.5:1 for text.

Re-run the audit after any template or CSS change.

**Manual pre-launch checklist** — automated tools catch roughly a third to a
half of real accessibility problems. Before launch, and after any redesign,
a human verifies:

- [ ] Tab through every page: focus always visible, order logical, the
      skip-to-content link appears on first Tab and works.
- [ ] Zoom to 200% in the browser: no clipped text, no horizontal scroll.
- [ ] Look at the muted white text on the Ink header and footer: readable by
      eye, not just by the computed ratios (~8.8:1 body, ~6.5:1 fine print).
- [ ] Read each page by its headings alone (screen-reader rotor or an
      outline extension): the outline should make sense on its own.
- [ ] Open the site at 360px width on an actual phone, not just a resized
      desktop window.
- [ ] Print an issue page to PDF: nav and step rules gone, link URLs shown,
      citation block present.

## Redirects — handled outside this repo

Hosting is GitHub Pages, which has no server-side redirects, so **there is
no redirects file here and the URLs in this repo are permanent — do not
restructure `/threshold-effects/no-0XX/` after launch.** Retired URLs on
this site get meta-refresh + canonical stubs generated by `build.py`
(`templates/redirect.html`): `/advisory/` → `/services/`, `/research/` →
`/about/#writing`. `/analysis/` still builds but is out of the nav.

The `timothydspivey.com` → `thresholddatasciences.com` redirects — the old
`/threshold/` page and the old blog post URLs — are configured wherever the
personal site is hosted, not in this repo. The personal site is also GitHub
Pages, so its old pages get canonical/meta-refresh stubs (`<link
rel="canonical">` to the new URL plus `<meta http-equiv="refresh">`) in the
personal site's repo. The blog-post stubs are done: all 11 old posts are
canonical to `/threshold-effects/no-001/` … `/no-011/`, each target
returning 200 (verified 2026-12-04 from the personal-site side).

**The issue numbers in this table are verified** against the blog record at
timothydspivey.com/blog, whose post footers carry the series numbering (the
2026-08-25 archive restore; see below). They match the published issues'
`number` fields: No. 009 is "Say Something vs. Build Something" and No. 010
is "A Fair Fight with SOX 404". No. 011's personal-site title, "Gulf Coast:
Who the Money Moves Through", is the same piece as "Five Years to Fiber"
here (same summary).

| Old URL (timothydspivey.com) | New URL (this site) |
|---|---|
| `/blog/the-faster-is-better-assumption.html` | `/threshold-effects/no-001/` |
| `/blog/cover-yourself-8-ks.html` | `/threshold-effects/no-002/` |
| `/blog/paper-trails-and-shadow-ai.html` | `/threshold-effects/no-003/` |
| `/blog/shadow-it-was-the-rehearsal.html` | `/threshold-effects/no-004/` |
| `/blog/three-rules-same-outcome.html` | `/threshold-effects/no-005/` |
| `/blog/wanted-the-best-counterexample.html` | `/threshold-effects/no-006/` |
| `/blog/what-the-broadband-labels-revealed.html` | `/threshold-effects/no-007/` |
| `/blog/the-dashboard-is-green.html` | `/threshold-effects/no-008/` |
| `/blog/say-something-vs-build-something.html` | `/threshold-effects/no-009/` |
| `/blog/a-fair-fight-with-sox-404.html` | `/threshold-effects/no-010/` |
| `/blog/gulf-coast-who-the-money-moves-through.html` | `/threshold-effects/no-011/` |
| `/blog/why-threshold-effects.html` | `/threshold-effects/` |
| `/blog/` | `/threshold-effects/` |

## Launch blockers and open TODOs

Done (2026-08-25 go-live pass):

- [x] License split (MIT for software, all-rights-reserved for content) with
      an About-page Permissions section.
- [x] GitHub Pages deployment workflow, `dist/CNAME`, `dist/.nojekyll`,
      pinned `requirements.txt`.
- [x] Netlify/Cloudflare remnants removed (`_redirects`, form backend); the
      contact page was then a plain `mailto:` link. It is now the FormSubmit
      form (see Deploy above), and the privacy policy describes the form.
- [x] Contact address single-sourced in `site.yaml` with a loud build
      warning while unset.
- [x] Verification pass: clean build, axe audit, checks below.

Remaining:

- [x] **DNS cutover.** Done: the site is live at
      https://thresholddatasciences.com on the four apex A records, with
      HTTPS enforced (checked 2026-12-04; see Deploy above).
- [x] **Swap the contact form target** to the Threshold email. Done:
      `contact_form_action` in `site.yaml` posts to
      timothy@thresholddatasciences.com. The FormSubmit activation click in
      that inbox is not recorded here; send a test submission to confirm
      delivery.
- [ ] Inline source links in issue bodies (all 11 carry the published text;
      citations are not yet hyperlinked inline).
- [ ] Now that DNS is cut over: validate the live feed with the W3C Feed
      Validator; reconcile the personal site (consulting section shrinks to
      a pointer here, `/threshold/` redirects here). The old blog posts'
      canonical stubs are done (see Redirects above).
- [ ] When the retention playbook adds KKBox chapters (research/education-only licence), remove home_card from its work.yaml entry so it no longer sits behind the paid Retention Model Sprint card, and update its data_note.

Resolved 2026-08-25 (archive restore): all 11 issues are published,
restored verbatim from the blog record at timothydspivey.com/blog — whose
post footers carry the series numbering — so the redirect mapping table
above is now verified against that record. The axe audit re-run after the
restore and the contact form: PASS, 0 violations.

Resolved in the design revision pass (2026-08-25): both ISACA Journal
entries now link to their isaca.org pages; the publication record is two
articles (security culture; shadow IT governance) — consistent across the
About page, Research page, and the revised brief; the step-function mark is
the final logo (see "The logo" above).

Reconciliation with the personal site (from the build brief §11 — Tim's to
action, listed here so they aren't lost):

- [ ] **Service-line conflict.** The personal site's consulting section and
      `/threshold/` page describe three service lines; this site has three
      (`content/services.yaml`). Shrink the personal site's consulting section to a pointer
      at this domain, and redirect `/threshold/` here.
- [ ] **Email routing.** The personal site's contact form (including its
      "Consulting Engagement" topic) posts to a Pensacola State address via
      formsubmit.co. Move business inquiries to the Threshold address.
- [ ] **Publication count.** Two ISACA Journal articles, both published —
      the count is accurate on both sites, no discrepancy to fix. The
      personal site's stat counter should still come off (a two-item counter
      undersells rather than sells).
- [ ] **Personal-site accessibility defects** (scanner-findable): gold
      `#b8970a` small text on white ≈ 2.7:1 (below 4.5:1), and
      `.nav-links { display:none }` under 768px removes all navigation on
      mobile.
- [ ] **Personal-site hotlinked assets:** Wikimedia `Special:FilePath` and
      Unsplash URLs are fragile, and institution logos imply endorsement.

Domain cutover note: `thresholddatasciences.com` used to 301-redirect (via
Squarespace forwarding) to `www.timothydspivey.com`. That forward is gone and
the domain's DNS points at GitHub Pages (checked 2026-12-04; see Deploy
above).
