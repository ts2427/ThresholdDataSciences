# Deviations from the forecast plan

Demonstration on public data, not client work.

The plan (`forecast_plan.md`, committed 2026-12-14T14:38:32Z) was run as written. No county, method, window,
metric, tolerance, storm or scenario rule was changed after any model was fitted. The headline results are the plan's.

## Implementation notes (not deviations)
- **ETS simulation seed (2026-12-14):** the plan fixes seed 20261214 for the ETS forecast paths. The installed
  statsmodels (0.15.0) takes the seed through `simulate(..., rng=numpy.random.default_rng(20261214))` rather than a
  `random_state` argument. Same seed, same number of paths (1,000).
- **Storm windows that overlap (plan section 10):** "a county-month in more than one storm's window is counted once".
  It is kept with the earlier storm. Debby (August 2024) and Helene (September 2024) share Taylor and its neighbours,
  so Helene contributes only November 2024 for those counties.

## Additions after the plan

**Annual (fiscal-year) ranges, 14 Dec 2026.** This was not part of the committed plan; it was added after every
model had been fitted and every result above was final, and it changes none of them.

- **Why:** budgets are adopted on annual totals, and the plan reports ranges only for each month.
- **Method** (`src/annual_range.py`, output `results/forecast_fy2027_annual.csv`), the same for every county and
  method: for every backtest origin whose following 12 months are all reported (none filled), the log ratio of the
  actual 12-month total to the selected method's forecast 12-month total. The 10th–90th and 2.5th–97.5th
  percentiles of those log ratios, applied to the July 2026–June 2027 forecast total, give the 80% and 95% annual
  ranges. The monthly intervals are not summed.
- **Limit:** the origins overlap. Consecutive 12-month windows share 11 months, so the ranges rest on about four to
  five independent years, not on 55 separate tests.
- **Minimum of 24 complete origins:** a county with fewer gets no annual range. Taylor has 22 (five filled months
  between April 2023 and March 2025 remove the 12-month windows that contain them), so its row gives the forecast
  total and "not shown: 22 complete origins, 24 required" (decided 14 Dec 2026).
- **A range can sit to one side of the forecast:** the ranges carry each method's backtest bias. Collier's seasonal
  naive method ran about 9.5% low in the backtest; 40 of its 43 complete 12-month totals came in above their
  forecast, so its 80% range lies entirely above the forecast total. It is published as computed (decided 14 Dec
  2026).
