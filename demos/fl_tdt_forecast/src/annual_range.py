"""Annual (fiscal-year) ranges for the July 2026 to June 2027 forecast: an addition made after the plan
(docs/deviations.md, "Additions after the plan", 14 Dec 2026). It is not part of the committed plan.

Method, the same for every county and method: for every backtest origin whose following 12 months are all
reported (none filled), take the log ratio of the actual 12-month total to the selected method's forecast
12-month total. The 10th-90th and 2.5th-97.5th percentiles of those log ratios, applied to the forecast total for
July 2026 to June 2027, give the 80% and 95% annual ranges. The monthly intervals are not summed.

A county with fewer than MIN_ORIGINS complete origins gets no range: its row keeps the forecast total, leaves
the ranges empty and says why in `note` (decided 14 Dec 2026; Taylor has 22).

Reads results/backtest_forecasts.csv, results/selection.csv and results/forecast_fy2027.csv; writes only
results/forecast_fy2027_annual.csv. No existing result file changes.

    python -m fl_tdt_forecast.src.annual_range        (from demos/)
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "results"
OUT = RES / "forecast_fy2027_annual.csv"
MIN_ORIGINS = 24  # fewer complete origins than this: no range is published for the county


def complete_origin_ratios(bt: pd.DataFrame, selection: pd.DataFrame) -> pd.DataFrame:
    """One row per county and complete origin: log(actual 12-month total / forecast 12-month total)."""
    chosen = bt.merge(selection[["county", "method"]], on=["county", "method"])
    rows = []
    for (county, origin), g in chosen.groupby(["county", "origin"], sort=True):
        if len(g) != 12 or g["h"].nunique() != 12 or g["filled"].astype(bool).any() or g["actual"].isna().any():
            continue  # an origin counts only if all 12 following months are reported
        rows.append({"county": county, "origin": origin,
                     "log_ratio": float(np.log(g["actual"].sum() / g["forecast"].sum()))})
    return pd.DataFrame(rows)


def annual_ranges() -> pd.DataFrame:
    bt = pd.read_csv(RES / "backtest_forecasts.csv")
    selection = pd.read_csv(RES / "selection.csv")
    fc = pd.read_csv(RES / "forecast_fy2027.csv")
    ratios = complete_origin_ratios(bt, selection)
    out = []
    for county in selection["county"]:
        method = selection.loc[selection.county == county, "method"].iloc[0]
        f = fc[(fc.county == county) & (fc.method == method)]
        assert len(f) == 12, (county, len(f))
        total = float(f["forecast"].sum())
        r = ratios.loc[ratios.county == county, "log_ratio"].to_numpy()
        row = {"county": county, "method": method, "total": total,
               "lo80": np.nan, "hi80": np.nan, "lo95": np.nan, "hi95": np.nan, "n_origins": len(r), "note": ""}
        if len(r) >= MIN_ORIGINS:
            q = np.quantile(r, [0.025, 0.10, 0.90, 0.975])
            row.update(lo80=total * np.exp(q[1]), hi80=total * np.exp(q[2]),
                       lo95=total * np.exp(q[0]), hi95=total * np.exp(q[3]))
        else:
            row["note"] = f"not shown: {len(r)} complete origins, {MIN_ORIGINS} required"
        out.append(row)
    return pd.DataFrame(out)


if __name__ == "__main__":
    table = annual_ranges()
    table.to_csv(OUT, index=False)
    print(table.to_string(index=False))
    print("wrote", OUT)
