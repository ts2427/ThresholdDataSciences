---
draft: false
title: "Forecasting tourist development tax revenue for Gulf Coast counties"
date: 2026-12-14
updated: 2026-12-14
summary: "A worked example of forecasting on public data: monthly tourist development tax collections for nine Florida Gulf Coast counties, forecast for July 2026 to June 2027 with 80% and 95% ranges, tested against 55 past forecast dates, with a storm-year planning scenario."
method: >-
  Seasonal naive, ETS (damped trend, additive seasonality) and seasonal ARIMA
  (0,1,1)(0,1,1)[12], fitted to each county on the log of monthly
  collections, July 2011 to June 2026. Rolling-origin backtest: 55 monthly
  forecast dates, December 2020 to June 2025, 12 months ahead each, scored
  on reported months only; the method with the lowest mean absolute scaled
  error (MASE) is used, and the seasonal naive unless a model beats it. The
  plan, including the counties' completeness rule, the methods, the
  backtest, the calibration tolerance and the storm scenario, was written
  and committed before any model was fitted.
data_sources:
  - name: "Florida Department of Revenue, Office of Tax Research, Form 3 \"Local Government Tax Receipts by County\", FY1999 to FY2026"
    url: "https://floridarevenue.com/dataportal/Pages/TaxResearch.aspx"
  - name: "NOAA National Hurricane Center, HURDAT2 Atlantic best track (landfall dates)"
    url: "https://www.nhc.noaa.gov/data/"
download: "/static/data/fl-tdt-backtest.csv"
figures:
  - id: fig-1
    type: fan
    data: fl-tdt-fan-lee.csv
    title: "Lee County: the next 12 months, with their ranges"
    caption: "Monthly tourist development tax collections, Lee County. Reported months July 2023 to June 2026 (a gap is a month with no reported figure), then the forecast for July 2026 to June 2027 with its 80% and 95% ranges."
    source: "Florida Department of Revenue, Form 3; forecast by Threshold Data Sciences."
    source_url: ""
    data_public: true
    verified: true    # every value read from demos/fl_tdt_forecast/results/ (tests check the CSVs against it)
  - id: fig-2
    type: fan
    data: fl-tdt-fan-collier.csv
    title: "Collier County: the same months as last year, with their ranges"
    caption: "Monthly tourist development tax collections, Collier County, with the forecast for July 2026 to June 2027 and its 80% and 95% ranges. No model beat the seasonal naive method here, so each forecast month repeats the same month a year earlier."
    source: "Florida Department of Revenue, Form 3; forecast by Threshold Data Sciences."
    source_url: ""
    data_public: true
    verified: true
  - id: fig-3
    type: fan
    data: fl-tdt-fan-citrus.csv
    title: "Citrus County: about $3.3 million over the year, with its monthly ranges"
    caption: "Monthly tourist development tax collections, Citrus County, with the forecast for July 2026 to June 2027 and its 80% and 95% ranges."
    source: "Florida Department of Revenue, Form 3; forecast by Threshold Data Sciences."
    source_url: ""
    data_public: true
    verified: true
  - id: fig-4
    type: dot_ref
    data: fl-tdt-backtest.csv
    x: county
    y: mase_ratio_to_seasonal_naive
    ref: 1
    ref_label: "seasonal naive = 1"
    digits: 2
    x_label: "Error of the method used, relative to the seasonal naive method (lower is better)"
    title: "The models beat the simple baseline in six of nine counties"
    caption: "Mean absolute scaled error of the method used in each county, divided by that of the seasonal naive method, over 55 forecast dates (December 2020 to June 2025), 12 months ahead each. A value of 1 means the seasonal naive was used."
    source: "Backtest by Threshold Data Sciences on Florida Department of Revenue, Form 3."
    source_url: ""
    data_public: true
    verified: true
  - id: fig-5
    type: dot_ref
    data: fl-tdt-scenario.csv
    x: county
    y: change_median_pct
    ref: 0
    ref_label: "no change"
    digits: 1
    suffix: "%"
    x_label: "Change in July 2026 to June 2027 collections, median scenario (%)"
    title: "Past landfalls: small median change in the year's total, wide spread, with Ian as the large exception"
    caption: "A planning scenario, not a prediction: a hurricane landfall near each county in September 2026, with the median change seen after past landfalls applied to September, October and November. The 25th and 75th percentile results are in the data table."
    source: "Florida Department of Revenue, Form 3; NOAA/NHC HURDAT2; scenario by Threshold Data Sciences."
    source_url: ""
    data_public: true
    verified: true
---

## The question

How much tourist development tax ("bed tax") will a Florida Gulf Coast county collect in each of the next 12
months, how wide is the honest range around that number, and how accurate would the same method have been in
past years?

## The data

The Florida Department of Revenue publishes monthly tourist development tax collections for every county in its
Form 3 tables, "Local Government Tax Receipts by County"
([Office of Tax Research data portal](https://floridarevenue.com/dataportal/Pages/TaxResearch.aspx)), from July
1998 to June 2026. Counties that run the tax themselves report their own figures, and some of those figures are
missing in recent years.

The forecast uses the 9 of 23 Gulf Coast counties whose records are complete enough, by a rule fixed before any
model was fitted: Franklin, Wakulla, Jefferson, Taylor, Dixie, Levy, Citrus, Lee and Collier. Larger counties such
as Pinellas, Hillsborough and Sarasota are not included: their tables have missing months in the last year.

## The method

Each county's collections were forecast three ways: the **seasonal naive** method (each month repeats the same
month a year earlier), **ETS** (exponential smoothing with a damped trend and a seasonal pattern) and **seasonal
ARIMA**. Every forecast comes with an 80% range and a 95% range. In each county the method that would have been
most accurate in the past five years is the one used, and the simple seasonal naive method is kept unless a model
beats it. The plan was written and committed before any model was fitted.

## What the forecast shows

For July 2026 to June 2027, Florida's 2026–27 fiscal year:

- **Lee County:** about **$59.1 million** over the year, against $54.8 million collected in 2025–26. September 2026,
  a quiet month, is forecast at $2.88 million (80% range $2.05 to $4.19 million; 95% range $1.63 to $5.15 million);
  March 2027, a peak month, at $8.61 million (80% range $5.60 to $13.80 million; 95% range $4.52 to $17.18 million).
  In the backtest this method's forecasts for Lee ran 19% above what was collected, so this forecast may also be high.
- **Collier County:** about **$54.0 million**, the same as 2025–26, because the seasonal naive method was used.
  March 2027: $7.93 million (80% range $4.73 to $13.31 million; 95% range $3.59 to $17.51 million).
- **Citrus County:** about **$3.27 million**, against $2.98 million collected in 2025–26. March 2027: $356,000 (80%
  range $229,000 to $584,000; 95% range $182,000 to $726,000).

The ranges above are for each month. For the year's total there is also an annual range, an addition made after the plan ([recorded in the deviations file](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/docs/deviations.md)): it takes how far each past 12-month total landed from its forecast in the backtest and applies that spread to this year's forecast total, rather than adding up the monthly ranges. Lee: 80% range $46.44 million to $77.60 million; 95% range $32.50 million to $89.36 million. Collier: 80% range $54.77 million to $85.82 million; 95% range $50.12 million to $97.52 million. Citrus: 80% range $2.84 million to $3.92 million; 95% range $2.70 million to $4.24 million. The past 12-month windows overlap (consecutive ones share 11 months), so these ranges rest on about four to five independent years. A county needs at least 24 complete past windows for a range; Taylor has 22, so its range is not shown.

Where a method ran low or high in the backtest, the annual range shifts with it. For Collier, the seasonal naive method ran about 9.5% low, so its 80% range lies entirely above the forecast.

The upper ends are set mainly by forecast windows starting December 2020 to 2021, which caught the 2021 surge in collections: in every county with a range, most of the windows above its 90th percentile start then. In those windows, 12-month collections came in as much as 58% to 132% above the forecast in five counties (Lee, Wakulla, Franklin, Collier, Jefferson). Since then most misses have been smaller: at the median of each origin year from 2023 on, Franklin's 12-month totals ran 4–7% below the forecast, and from 2022 on, Collier's ran 1% below to 10% above. The miss by county and origin year is in [annual_miss_by_origin_year.csv](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/results/annual_miss_by_origin_year.csv).

| County | Method | Forecast total | 80% range | 95% range | Complete origins |
|---|---|---|---|---|---|
| Franklin | Seasonal naive | $2.98 million | $2.75 million to $4.96 million | $2.69 million to $5.27 million | 55 |
| Wakulla | ETS | $334,800 | $315,900 to $467,000 | $291,600 to $530,500 | 55 |
| Jefferson | ETS | $79,900 | $63,000 to $114,700 | $48,000 to $168,800 | 55 |
| Taylor | Seasonal naive | $657,500 | not shown: 22 complete origins, 24 required | — | 22 |
| Dixie | ETS | $119,400 | $98,900 to $142,900 | $97,000 to $150,100 | 55 |
| Levy | ETS | $666,900 | $549,000 to $728,300 | $488,200 to $867,200 | 55 |
| Citrus | ETS | $3.27 million | $2.84 million to $3.92 million | $2.70 million to $4.24 million | 55 |
| Lee | ETS | $59.15 million | $46.44 million to $77.60 million | $32.50 million to $89.36 million | 31 |
| Collier | Seasonal naive | $53.98 million | $54.77 million to $85.82 million | $50.12 million to $97.52 million | 43 |

The annual ranges are also in [forecast_fy2027_annual.csv](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/results/forecast_fy2027_annual.csv).

[figure:fig-1]

[figure:fig-2]

[figure:fig-3]

## How accurate the method has been

The method was tested at 55 past forecast dates, every month from December 2020 to June 2025, each forecasting
the following 12 months, and scored only against months with a reported figure.

- The models beat the seasonal naive method in six of the nine counties: by the most in Lee and Jefferson (about
  22% lower error) and by 4% to 8% in Wakulla, Dixie, Levy and Citrus. In Franklin, Taylor and Collier no model beat
  it, and it is the forecast used.
- **Where the method did badly:** in Lee, forecasts ran 19% above what was collected on average, also outside the
  months right after storms; the backtest period includes the months after Hurricane Ian. In Collier, forecasts ran
  about 10% below.
- **Ranges:** the 80% and 95% ranges held their stated share of actual figures, within the tolerance fixed in the
  plan, in Franklin, Wakulla, Taylor and Lee. In Jefferson the 95% range was too narrow (89% of actual figures fell
  inside it). In Dixie and Citrus both ranges were too wide, and in Levy and Collier the 80% range was too wide.

[figure:fig-4]

## The storm-year scenario

This is a planning scenario, not a prediction. Nine hurricanes made landfall on or near Florida's Gulf coast from
2016 to 2024; six of them (Hermine, Irma, Ian, Idalia, Debby and Helene) had nearby counties among the nine used
here. In those counties, collections in the landfall month and the two months after were compared with what the
method had forecast the month before. Across the middle half of cases (the 25th to 75th percentile), collections
were 6% to 2% below the forecast in the landfall month, between 15% below and 8% above it the month after, and 4% to
20% above it in the second month after; the medians were 4% below, 1% below and 13% above. Applied to a landfall in
September 2026, the year's total moves by between -1.6% and +2.6% across the middle half of past outcomes, and by
+0.4% to +1.0% in the median case.

The middle of the distribution hides the cases that matter most for a budget. After Hurricane Ian in 2022, Lee
County's collections were 28% below the forecast in October and 41% below in November. Most past landfalls in the
data fell on smaller counties, where collections were often near or above the forecast within two months. The
median comes mostly from small counties and is not a planning figure for a direct hit on a large county.

[figure:fig-5]

## Limits

- Nine counties, not the whole coast: the largest counties have missing months in the last year and are left out.
- A blank or zero month in a county's own reporting is treated as missing, not as no revenue; where a later month
  looks like a catch-up payment, it is spread back over the missing months.
- Form 3 does not show tax rates, so a change in a county's rate appears only as a change in collections.
- The state total printed for fiscal year 2021–22 does not match the counties' own rows; the county rows are used.
- The forecasts are in nominal dollars, as budgets are set.
- The storm scenario rests on 16 county-storm pairs, mostly in small counties.

## What would change the conclusion

Stated in the plan before any model was fitted: a county where no model beats the seasonal naive method uses that
method; ranges outside the coverage tolerance are reported as unreliable; and the analysis is rerun if the
Department of Revenue says the fiscal year 2021–22 state total is the correct record, or if a missing month turns out
to be a true zero or a county's tax rate changed in the window.

## Artifacts

- The code, data and results:
  [demos/fl_tdt_forecast](https://github.com/ts2427/ThresholdDataSciences/tree/main/demos/fl_tdt_forecast)
- The analysis plan, committed before any model was fitted:
  [forecast_plan.md](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/docs/forecast_plan.md)
- The 12-month miss by county and origin year, behind those ranges:
  [annual_miss_by_origin_year.csv](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/results/annual_miss_by_origin_year.csv)
- The annual ranges, added after the plan:
  [forecast_fy2027_annual.csv](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/results/forecast_fy2027_annual.csv) and the method in
  [deviations.md](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/docs/deviations.md)
- The data audit, including the completeness rule:
  [data_audit.md](https://github.com/ts2427/ThresholdDataSciences/blob/main/demos/fl_tdt_forecast/docs/data_audit.md)

## If this were your data

If a budget or a staffing plan rests on a monthly series, I would forecast it
the same way: the plan written before any model is fitted, a backtest that
shows how accurate the method would have been, and a stated range with every
number.

[This is the shape of a Forecast Sprint (3–5 weeks) →](/services/#forecasting)
