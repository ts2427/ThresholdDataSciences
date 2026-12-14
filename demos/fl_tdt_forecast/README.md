# Forecasting tourist development tax revenue for Gulf Coast counties

**Demonstration on public data, not client work.**

A worked example of the Forecasting & Planning service: monthly tourist development tax ("bed tax") collections
for Florida Gulf Coast counties, forecast 12 months ahead with 80% and 95% ranges, a rolling-origin backtest of
how accurate the method would have been, and a storm-year planning scenario.

## What is here

```
src/download.py       fetch the Form 3 workbooks listed on the Florida DOR data portal (data/raw/, manifest)
src/parse.py          parse each "Tourist Development Tax" tab; check every month against the printed state total
src/storms.py         fetch NOAA/NHC HURDAT2 and list landfall records (storm windows)
src/completeness.py   apply the plan's completeness rule to the 23 Gulf Coast counties
src/model.py          run the plan: fill, backtest, select, forecast, storm scenario
src/figures.py        the figure CSVs for the analysis page
docs/data_access.md   sources, robots.txt, notices, how the files are fetched
docs/data_audit.md    what the data show, written before any modelling, and the completeness rule
docs/forecast_plan.md the analysis plan, committed on its own before any model was fitted
docs/deviations.md    any departure from the plan, with its reason
docs/note_to_dor_fy2022.md  a question to the Office of Tax Research about the FY2022 state total
data/raw/             the downloaded files, unchanged (stored byte for byte; see data/manifest.csv)
data/processed/       the parsed tables
results/              every reported number
tests/                parser totals, manifest, plan-first, ranges, recomputable metrics
```

Unlike the older demos, the raw files are committed: they are small, and the totals test reads them.

## Data
- Florida Department of Revenue, Office of Tax Research, Form 3 "Local Government Tax Receipts by County",
  FY1999 to FY2026 (https://floridarevenue.com/dataportal/Pages/TaxResearch.aspx).
- NOAA National Hurricane Center, HURDAT2 Atlantic best track (https://www.nhc.noaa.gov/data/), for landfall dates.

## Reproduce it
From `demos/`, with the environment in `demos/requirements.txt`:

```
python -m fl_tdt_forecast.src.download
python -m fl_tdt_forecast.src.parse
python -m fl_tdt_forecast.src.storms
python -m fl_tdt_forecast.src.completeness
python -m fl_tdt_forecast.src.model
python -m fl_tdt_forecast.src.figures
python -m pytest fl_tdt_forecast
```

The downloads fetch the current files; the manifest's SHA-256 values identify the ones used here.
