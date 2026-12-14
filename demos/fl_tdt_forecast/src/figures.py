"""Figure data for the analysis page, from results/ only. Writes results/figures/*.csv and copies them to the site's
content/data/ (the site draws the charts at build time from those CSVs).
Run from demos/:  python -m fl_tdt_forecast.src.figures
"""
import shutil
import sys
from pathlib import Path

import pandas as pd

from .completeness import load

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "results"
FIG = RES / "figures"
SITE_DATA = HERE.parents[1] / "content" / "data"
HEADLINE = ["Lee", "Collier", "Citrus"]
METHOD_NAME = {"seasonal_naive": "seasonal naive", "ets": "ETS", "sarima": "seasonal ARIMA"}


def fan(county: str, fc: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """The last 36 reported months (a missing month left blank) and the 12-month forecast with its ranges."""
    hist = df[(df.county == county) & (df.date >= "2023-07-01") & (df.date <= "2026-06-01")].sort_values("date")
    h = pd.DataFrame({"date": hist.date.dt.strftime("%Y-%m-%d"),
                      "actual": [None if m else round(v, 2) for v, m in zip(hist.tdt, hist.missing)]})
    f = fc[fc.county == county].copy()
    f = pd.DataFrame({"date": pd.to_datetime(f.target).dt.strftime("%Y-%m-%d"), "forecast": f.forecast.round(2),
                      "lo80": f.lo80.round(2), "hi80": f.hi80.round(2), "lo95": f.lo95.round(2),
                      "hi95": f.hi95.round(2)})
    return pd.concat([h, f], ignore_index=True)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    df = load()
    fc = pd.read_csv(RES / "forecast_fy2027.csv")
    sel = pd.read_csv(RES / "selection.csv")
    scen = pd.read_csv(RES / "scenario.csv")
    out = {}
    for c in HEADLINE:
        out[f"fl-tdt-fan-{c.lower()}.csv"] = fan(c, fc, df)
    out["fl-tdt-backtest.csv"] = pd.DataFrame({
        "county": sel.county, "method": sel.method.map(METHOD_NAME),
        "mase_ratio_to_seasonal_naive": sel.mase_ratio_to_naive.round(3), "mase": sel.mase.round(3),
        "bias_pct": sel.bias_pct.round(1), "coverage80_pct": (sel.coverage80 * 100).round(1),
        "coverage95_pct": (sel.coverage95 * 100).round(1)})
    out["fl-tdt-scenario.csv"] = pd.DataFrame({
        "county": scen.county, "change_median_pct": scen.change_median_pct.round(2),
        "change_p25_pct": scen.change_p25_pct.round(2), "change_p75_pct": scen.change_p75_pct.round(2),
        "baseline_total": scen.baseline_total.round(0)})
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    for name, frame in out.items():
        frame.to_csv(FIG / name, index=False)
        shutil.copy(FIG / name, SITE_DATA / name)
        print(f"wrote results/figures/{name} and content/data/{name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
