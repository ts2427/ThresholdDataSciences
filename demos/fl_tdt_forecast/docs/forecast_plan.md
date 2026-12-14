# Forecast plan: tourist development tax, Florida Gulf Coast counties

Demonstration on public data, not client work.

Written 2026-12-14T14:37:51Z, **before any model was fitted**. Committed on its own. The data are parsed and audited
(`data_audit.md`); no forecast, backtest or model output exists. Any later change is logged in `deviations.md` with
its date and reason, and kept out of the headline results.

## 1. Question
How much tourist development tax ("bed tax") will each Florida Gulf Coast county collect in each of the next 12
months, with what range, and how accurate has the method been in past years?

## 2. Data
- Florida Department of Revenue, Form 3, "Tourist Development Tax" tab, as parsed and audited: county rows are the
  record (including FY2022; see `data_audit.md` section 2).
- **Modelling window:** July 2011 to June 2026 (FY2012 to FY2026, 180 months). The forecast starts in July 2026.

## 3. Counties
- **Candidates, fixed now by geography:** the 23 Florida counties with a Gulf shoreline, in coastal order from west
  to east and south: Escambia, Santa Rosa, Okaloosa, Walton, Bay, Gulf, Franklin, Wakulla, Jefferson, Taylor, Dixie,
  Levy, Citrus, Hernando, Pasco, Pinellas, Hillsborough, Manatee, Sarasota, Charlotte, Lee, Collier, Monroe. All 23
  levy the tax in the window.
- **Usable counties:** those that pass the completeness rule of `data_audit.md` section 9, restated here:
  - a **missing month** is a blank or zero month;
  - in the window, a county is usable when at most 9 of the 180 months are missing, no more than 2 consecutive months
    are missing, and none of the last 12 months (July 2025 to June 2026) is missing.
- The rule is applied once, after this plan is committed and before any model is fitted, by `src/completeness.py`,
  which writes `results/county_completeness.csv`. The rule uses data completeness only. If fewer than three counties
  pass, the work stops.

## 4. Target
Monthly collections in **nominal dollars**, as published. Budgets are set in nominal dollars, so the forecast is in
the units a finance office plans with. No inflation adjustment.

## 5. Missing months in usable counties
For model fitting only. A filled month is never used as an actual when the backtest is scored.
- **Catch-up:** if the first reported month after a run of missing months is more than 1.5 times the same month a
  year earlier, it is treated as covering the run: its value is spread over itself and the missing months in
  proportion to those months' values a year earlier.
- **Otherwise:** each missing month takes the value of the same month a year earlier.

## 6. Methods (candidates)
All three are fitted to each county separately, on the natural log of monthly collections (so seasonal swings scale
with the level); forecasts and intervals are returned to dollars by exponentiating.
1. **Seasonal naive** (the baseline): next year's month equals this year's same month. Intervals: normal on the log
   scale, with the standard deviation of the year-over-year log changes in the training data.
2. **ETS:** additive errors, additive damped trend and additive seasonality (period 12) on the log scale, estimated by
   maximum likelihood (statsmodels `ETSModel`). Intervals from the model's simulated forecast distribution
   (1,000 paths, seed 20261214).
3. **Seasonal ARIMA:** the "airline" model, ARIMA(0,1,1)(0,1,1)[12] on the log scale (statsmodels `SARIMAX`).
   Intervals from the model's forecast variance.

The specifications are fixed here; there is no automatic order or form search.

## 7. Horizon
12 months: July 2026 to June 2027 (Florida's fiscal year 2026-27).

## 8. Backtest (rolling origin)
- **Origins:** the last month of training, every month from December 2020 to June 2025 (55 origins), so each origin's
  next 12 months fall within the data. Training at each origin starts in July 2011.
- **Scored:** every origin and horizon (1 to 12 months) whose actual month is reported (not filled).
- **Metrics, per county and method:**
  - **MASE:** mean absolute error divided by the in-sample mean absolute error of the seasonal naive method on that
    origin's training data, averaged over all scored forecasts;
  - **bias:** mean percentage error, (forecast minus actual) divided by actual, in percent;
  - **coverage:** the share of actuals inside the 80% and 95% intervals.
- Results are also reported excluding the storm-window months (section 10), so storm months do not hide how the
  method does in ordinary months.

## 9. Selection and ranges
- **Selection:** in each county, the method with the lowest backtest MASE. A method other than the seasonal naive is
  selected only if its MASE is lower than the seasonal naive's; otherwise the seasonal naive is used.
- **Ranges:** 80% and 95% prediction intervals for every forecast month.
- **Well calibrated:** a method's ranges in a county are "well calibrated" only if backtest coverage of the 80%
  intervals is 72% to 88% and of the 95% intervals is 90% to 98%. Otherwise they are reported as too narrow or too
  wide, and the forecast page says so.

## 10. Storm windows
- **Storms (fixed now):** hurricane-strength landfalls (HURDAT2 landfall records with status HU) on or near Florida's
  Gulf coast in the window, from `data/processed/hurdat2_landfalls.csv`. Each is assigned to the Gulf Coast county
  that contains its landfall position (or, for Sally, the nearest Florida county):

  | Storm | Landfall (UTC) | HURDAT2 position | County |
  |---|---|---|---|
  | Hermine | 2016-09-02 05:30 | 30.1N 84.1W | Wakulla |
  | Irma | 2017-09-10 13:00 and 19:30 | 24.7N 81.5W; 25.9N 81.7W | Monroe; Collier |
  | Michael | 2018-10-10 17:30 | 30.0N 85.5W | Bay |
  | Sally | 2020-09-16 09:45 | 30.3N 87.7W (Alabama, west of the Florida line) | Escambia |
  | Ian | 2022-09-28 19:05 and 20:35 | 26.7N 82.2W; 26.8N 82.0W | Lee; Charlotte |
  | Idalia | 2023-08-30 11:45 | 29.9N 83.6W | Taylor |
  | Debby | 2024-08-05 11:00 | 29.7N 83.5W | Taylor |
  | Helene | 2024-09-27 03:10 | 30.0N 83.7W | Taylor |
  | Milton | 2024-10-10 00:30 | 27.4N 82.6W | Sarasota |

- **Window:** for the landfall county and its neighbour on each side in the coastal order of section 3, the landfall
  month and the two months after it. A county-month in more than one storm's window is counted once.
- There is no causal model of storms. The windows only mark months for the backtest breakdown and the scenario.

## 11. Storm-year scenario (a planning scenario, not a prediction)
- **Historical shortfalls:** for each storm and each usable county in its window, the shortfall in each window month
  is (actual minus forecast) divided by forecast, where the forecast is the selected method's forecast from the origin
  one month before the landfall month (training from July 2011 to that origin). Months that are filled are left out.
- **Scenario:** a hurricane landfall in September 2026 near the county. For each usable county, the median shortfall
  for the first, second and third window month (pooled over all storm-county pairs) is applied to September, October
  and November 2026 of the baseline forecast; the 25th and 75th percentile shortfalls give the scenario's range.
  Reported as the change in the July 2026 to June 2027 total against the baseline forecast.
- Storm-window months are "associated with" shortfalls; the analysis does not say storms cause them.

## 12. What would change the conclusion (stated in advance)
- If no method beats the seasonal naive (lower MASE) in a county, the conclusion there is that the simple baseline is
  as good as the models, and the seasonal naive forecast is the one reported.
- If a county's backtest coverage is outside the tolerance in section 9, its ranges are reported as unreliable, too
  narrow or too wide, whatever its MASE.
- If the Office of Tax Research says the FY2022 state total, not the county rows, is the correct record, the FY2022
  county figures are in doubt and the analysis is rerun without FY2022, as a deviation.
- If the tables or an official notice later show that a blank or zero month was a true zero, or that a county's tax
  rate changed in the window, the affected county is rerun and the change is logged.
- If fewer than three counties pass the completeness rule, the work stops.

## 13. Software
Python 3.13 with pandas, NumPy and statsmodels at the versions in `demos/requirements.txt`. Every reported number is
written by code in `src/` to `results/`.
