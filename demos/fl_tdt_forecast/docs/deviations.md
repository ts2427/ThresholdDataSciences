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
