# Publishing a research-pipeline chart in a Threshold Effects issue

The research pipeline (`threshold-effects-pipeline`, a separate private repository) writes draft files for each
candidate in its weekly brief, under `publication/<brief name>/`:

- `<n>_<SERIES>_figure.json`: a figure spec in this site's format (`figures.py`, type `interval`);
- `<n>_<SERIES>_figure_rows.csv`: the rows that spec draws (derived results only);
- `<n>_<SERIES>_figure_rows.SOURCE.txt`: the rows file's source, citation, retrieval time and FRED notice;
- a CSV of all periods, SVG and PNG drafts and a LinkedIn image, which are for Tim and are not copied here.

Issues already render front-matter `figures:` exactly as the analysis pages do (`load_issues()` runs
`_process_figures`), and a `data_public` figure's CSV is copied to `/static/data/` at build. Nothing new is needed
on the site for a pipeline chart; `tests/test_te_pipeline_figures.py` checks this with the 15 Dec 2026 drafts.

## 1. Move a candidate into an issue

1. Copy the rows file into `content/data/`, prefixed with the issue: for issue No. 012,
   `publication/2026-12-15_trust/1_PAYEMS_figure_rows.csv` becomes
   `content/data/te-no-012-1_PAYEMS_figure_rows.csv`. Copy it unchanged.
2. Paste the spec from `<n>_<SERIES>_figure.json` into the issue's front matter under `figures:` (JSON is valid
   YAML, or convert it), and change:
   - `data:` to the prefixed file name from step 1;
   - `id:` if you want a shorter one (it must stay unique on the page);
   - add `verified: false` for now (step 2) and `data_public: true` if the CSV should be downloadable.

   Keep every other field as the pipeline wrote it, including `x`, `y`, `lo`, `hi`, `signal_before`,
   `vertical_labels` and `tick_step` (the gridline step for large spans such as thousands of jobs; without it the
   chart steps by 2 or 5).

```yaml
figures:
  - id: te-012-payems
    type: interval
    data: te-no-012-1_PAYEMS_figure_rows.csv
    title: "Monthly job gains: first reported vs latest"
    caption: "Dot: latest value. Line: revision from the first report. Last 36 months."
    source: "U.S. Bureau of Labor Statistics, All Employees, Total Nonfarm [PAYEMS], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/PAYEMS, 2026-12-15. This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis."
    x: month
    y: latest_change
    lo: first_print_change
    hi: latest_change
    tick_step: 100
    vertical_labels: true
    verified: false
    data_public: true
```

## 2. `verified: true` only after checking

A figure with `verified: false` on a published (non-draft) issue fails the build, on purpose. Set `verified: true`
only after the numbers in the rows file have been checked against:

- the weekly brief (`briefs/<brief name>.md`): the key numbers and tables for that candidate; and
- the pipeline's run context (`data/runs/<brief name>.json`): the run date, the raw files and the retrieval time of
  each series. The brief can be rebuilt from it with `python -m pipeline redraft --stem <brief name>`.

If a brief says "rebuilt" or a number is marked "not recorded", check that number against the raw files before
verifying.

## 3. Keep the citation and the FRED notice in the source line

For any chart made from FRED/ALFRED data, the `source:` field must keep, word for word:

- the citation: original agency, series title and ID, "retrieved from FRED, Federal Reserve Bank of St. Louis",
  the series URL and the retrieval date; and
- the notice: "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St.
  Louis."

The site prints `source:` under the chart as "Source: …". Shortening it, or moving the notice into the caption only,
breaks the FRED terms the pipeline runs under. Do not use the St. Louis Fed's logo.

## 4. Place charts in the text

Put `[figure:<id>]` on its own line where the chart belongs, using the figure's `id`:

```markdown
The first estimate said payrolls grew by 147,000 in June 2025.

[figure:te-012-payems]

By the third estimate, June had lost jobs.
```

A figure without a marker is added at the end of the issue.

## 5. Published CSVs hold derived data only

A `data_public: true` CSV is downloadable from `/static/data/`. Pipeline rows files hold only derived results:
changes, growth rates, revisions and flags. Never put raw FRED or ALFRED observations, vintage dumps or level series
in `content/data/`. The raw responses stay in the pipeline's private repository and are never published.
