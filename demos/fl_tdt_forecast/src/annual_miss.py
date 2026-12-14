"""The 12-month miss behind the annual ranges, by county and origin year: an addition made after the plan
(docs/deviations.md, "Additions after the plan", 14 Dec 2026). It changes no range and no existing result.

For every backtest origin whose following 12 months are all reported (the same complete origins as
src/annual_range.py), the miss is actual 12-month total / the selected method's forecast 12-month total - 1, in
percent: positive means collections came in above the forecast. Grouped by the calendar year of the origin.

Reads results/backtest_forecasts.csv and results/selection.csv; writes only results/annual_miss_by_origin_year.csv.

    python -m fl_tdt_forecast.src.annual_miss        (from demos/)
"""
import numpy as np
import pandas as pd

from fl_tdt_forecast.src.annual_range import RES, complete_origin_ratios

OUT = RES / "annual_miss_by_origin_year.csv"


def miss_by_origin_year() -> pd.DataFrame:
    sel = pd.read_csv(RES / "selection.csv")
    r = complete_origin_ratios(pd.read_csv(RES / "backtest_forecasts.csv"), sel)
    r["origin_year"] = pd.to_datetime(r["origin"]).dt.year
    r["miss_pct"] = (np.exp(r["log_ratio"]) - 1) * 100
    g = r.groupby(["county", "origin_year"])["miss_pct"]
    out = pd.DataFrame({"n_origins": g.size(), "median_miss_pct": g.median(),
                        "min_miss_pct": g.min(), "max_miss_pct": g.max()}).reset_index()
    order = {c: i for i, c in enumerate(sel["county"])}  # the plan's coastal order
    out = out.sort_values(["county", "origin_year"], key=lambda s: s.map(order) if s.name == "county" else s)
    return out.round({"median_miss_pct": 1, "min_miss_pct": 1, "max_miss_pct": 1}).reset_index(drop=True)


if __name__ == "__main__":
    table = miss_by_origin_year()
    table.to_csv(OUT, index=False)
    print(table.to_string(index=False))
    print("wrote", OUT)
