"""Step 4: run the forecast plan (docs/forecast_plan.md) exactly: fill, backtest, select, forecast, storm scenario.

Every number reported for this demonstration is written here to results/. Run from demos/:
    python -m fl_tdt_forecast.src.model
"""
import json
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from .completeness import GULF, load

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "results"
START = pd.Timestamp("2011-07-01")          # modelling window (plan section 2)
END = pd.Timestamp("2026-06-01")
ORIGINS = pd.date_range("2020-12-01", "2025-06-01", freq="MS")   # 55 backtest origins (plan section 8)
H = 12
SEED = 20261214
METHODS = ["seasonal_naive", "ets", "sarima"]
Z = {80: norm.ppf(0.90), 95: norm.ppf(0.975)}
TOL = {80: (0.72, 0.88), 95: (0.90, 0.98)}  # calibration tolerance (plan section 9)

# Storms fixed in the plan (section 10): landfall month and the county containing each landfall position.
STORMS = [("Hermine", "2016-09", ["Wakulla"]), ("Irma", "2017-09", ["Monroe", "Collier"]),
          ("Michael", "2018-10", ["Bay"]), ("Sally", "2020-09", ["Escambia"]),
          ("Ian", "2022-09", ["Lee", "Charlotte"]), ("Idalia", "2023-08", ["Taylor"]),
          ("Debby", "2024-08", ["Taylor"]), ("Helene", "2024-09", ["Taylor"]), ("Milton", "2024-10", ["Sarasota"])]


# ---------------------------------------------------------------- data ----
def county_series(df: pd.DataFrame, county: str) -> pd.DataFrame:
    """The county's full monthly record (July 1998 on) with a `filled` value per plan section 5."""
    s = df[df.county == county].sort_values("date").set_index("date")[["tdt", "missing"]].copy()
    y = s["tdt"].to_numpy(dtype=float)
    miss = s["missing"].to_numpy(dtype=bool)
    filled = y.copy()
    i, n = 0, len(y)
    while i < n:
        if not miss[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and miss[j + 1]:
            j += 1
        k = j + 1                                    # first reported month after the run
        if i >= 12 and k < n and filled[k] > 1.5 * filled[k - 12]:
            idx = list(range(i, k + 1))              # catch-up: spread the reported month over the run
            w = np.array([filled[m - 12] for m in idx])
            total = filled[k]
            for m, wm in zip(idx, w):
                filled[m] = total * wm / w.sum()
        elif i >= 12:
            for m in range(i, j + 1):                # otherwise: same month a year earlier
                filled[m] = filled[m - 12]
        i = j + 1
    s["value"] = filled
    return s


# ------------------------------------------------------------- methods ----
def fit_forecast(method: str, train: pd.Series, h: int = H) -> pd.DataFrame:
    """Forecast `h` months after `train` (dollars, monthly index). Returns point, 80% and 95% bounds in dollars."""
    ly = np.log(train.to_numpy(dtype=float))
    idx = pd.date_range(train.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")
    if method == "seasonal_naive":
        point = np.array([ly[-12 + (k % 12)] for k in range(h)])
        sd = np.std(ly[12:] - ly[:-12], ddof=1)
        bands = {lev: (point - Z[lev] * sd, point + Z[lev] * sd) for lev in (80, 95)}
    elif method == "ets":
        from statsmodels.tsa.exponential_smoothing.ets import ETSModel
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = ETSModel(pd.Series(ly, index=train.index), error="add", trend="add", damped_trend=True,
                         seasonal="add", seasonal_periods=12).fit(disp=False)
            point = np.asarray(r.forecast(h))
            sims = np.asarray(r.simulate(h, repetitions=1000, anchor="end", rng=np.random.default_rng(SEED)))
        bands = {lev: (np.quantile(sims, (100 - lev) / 200, axis=1), np.quantile(sims, 1 - (100 - lev) / 200, axis=1))
                 for lev in (80, 95)}
    elif method == "sarima":
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = SARIMAX(pd.Series(ly, index=train.index), order=(0, 1, 1), seasonal_order=(0, 1, 1, 12)).fit(disp=False)
            f = r.get_forecast(h)
            point = np.asarray(f.predicted_mean)
            bands = {lev: tuple(np.asarray(f.conf_int(alpha=(100 - lev) / 100)).T) for lev in (80, 95)}
    else:
        raise ValueError(method)
    return pd.DataFrame({"target": idx, "h": range(1, h + 1), "forecast": np.exp(point),
                         "lo80": np.exp(bands[80][0]), "hi80": np.exp(bands[80][1]),
                         "lo95": np.exp(bands[95][0]), "hi95": np.exp(bands[95][1])})


def naive_scale(train: pd.Series) -> float:
    """In-sample mean absolute error of the seasonal naive method on the training data (MASE denominator)."""
    v = train.to_numpy(dtype=float)
    return float(np.mean(np.abs(v[12:] - v[:-12])))


# --------------------------------------------------------------- storms ----
def storm_windows() -> pd.DataFrame:
    """County-months in a storm window (plan section 10): landfall county and its coastal neighbours, landfall month
    and the two months after. A county-month in more than one window is kept once, with its earliest storm."""
    rows = []
    for name, month, counties in STORMS:
        m0 = pd.Timestamp(month + "-01")
        for lc in counties:
            i = GULF.index(lc)
            for c in GULF[max(0, i - 1): i + 2]:
                for k in range(3):
                    rows.append({"storm": name, "landfall_month": m0, "landfall_county": lc, "county": c,
                                 "date": m0 + pd.DateOffset(months=k), "window_month": k})
    w = pd.DataFrame(rows).sort_values(["date", "landfall_month"])
    return w.drop_duplicates(["county", "date"], keep="first").reset_index(drop=True)


# ----------------------------------------------------------------- run ----
def run() -> dict:
    RES.mkdir(exist_ok=True)
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    df = load()
    comp = pd.read_csv(RES / "county_completeness.csv")
    usable = [c for c in GULF if bool(comp.set_index("county").loc[c, "usable"])]
    windows = storm_windows()
    in_window = set(zip(windows.county, windows.date))

    series = {c: county_series(df, c) for c in usable}
    fc_rows = []
    for c in usable:
        s = series[c]
        for o in ORIGINS:
            train = s.loc[START:o, "value"]
            scale = naive_scale(train)
            for m in METHODS:
                f = fit_forecast(m, train)
                f = f.merge(s[["tdt", "missing"]], left_on="target", right_index=True, how="left")
                f.insert(0, "origin", o)
                f.insert(0, "method", m)
                f.insert(0, "county", c)
                f["scale"] = scale
                f["actual"] = f.pop("tdt")
                f["filled"] = f.pop("missing")
                f["in_storm_window"] = [(c, t) in in_window for t in f.target]
                fc_rows.append(f)
        print(f"backtest: {c}", flush=True)
    bt = pd.concat(fc_rows, ignore_index=True)
    bt.to_csv(RES / "backtest_forecasts.csv", index=False)
    metrics = backtest_metrics(bt)
    metrics.to_csv(RES / "backtest_metrics.csv", index=False)

    sel = select(metrics)
    sel.to_csv(RES / "selection.csv", index=False)

    fc = []
    for c in usable:
        m = sel.set_index("county").loc[c, "method"]
        f = fit_forecast(m, series[c].loc[START:END, "value"])
        f.insert(0, "method", m)
        f.insert(0, "county", c)
        fc.append(f)
    fc = pd.concat(fc, ignore_index=True)
    fc.to_csv(RES / "forecast_fy2027.csv", index=False)

    windows.to_csv(RES / "storm_windows.csv", index=False)
    short = storm_shortfalls(series, sel, windows, usable)
    short.to_csv(RES / "storm_shortfalls.csv", index=False)
    scen = scenario(fc, short)
    scen.to_csv(RES / "scenario.csv", index=False)

    summary = {"generated_utc_started": started,
               "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "plan": "docs/forecast_plan.md", "usable_counties": usable,
               "origins": [ORIGINS[0].strftime("%Y-%m"), ORIGINS[-1].strftime("%Y-%m"), len(ORIGINS)],
               "selection": sel.to_dict(orient="records"),
               "forecast_total_fy2027": {c: {k: float(fc[fc.county == c][k].sum()) for k in ("forecast",)}
                                         for c in usable},
               "scenario": scen.to_dict(orient="records"),
               "shortfall_profile": shortfall_profile(short).to_dict(orient="records")}
    (RES / "fl_tdt_forecast.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def backtest_metrics(bt: pd.DataFrame) -> pd.DataFrame:
    """MASE, bias (mean percentage error) and 80%/95% coverage per county and method, over scored forecasts (actual
    month reported, not filled); for all scored months and excluding storm-window months (plan section 8)."""
    scored = bt[~bt["filled"]].copy()
    scored["ase"] = (scored.forecast - scored.actual).abs() / scored.scale
    scored["pe"] = (scored.forecast - scored.actual) / scored.actual * 100
    scored["in80"] = scored.actual.between(scored.lo80, scored.hi80)
    scored["in95"] = scored.actual.between(scored.lo95, scored.hi95)
    out = []
    for subset, part in (("all", scored), ("excluding_storm_windows", scored[~scored.in_storm_window])):
        g = part.groupby(["county", "method"]).agg(n=("ase", "size"), mase=("ase", "mean"),
                                                    bias_pct=("pe", "mean"), coverage80=("in80", "mean"),
                                                    coverage95=("in95", "mean")).reset_index()
        g.insert(2, "subset", subset)
        out.append(g)
    m = pd.concat(out, ignore_index=True)
    m["calibrated80"] = m.coverage80.between(*TOL[80])
    m["calibrated95"] = m.coverage95.between(*TOL[95])
    return m


def select(metrics: pd.DataFrame) -> pd.DataFrame:
    """Lowest backtest MASE (all scored months) per county; the seasonal naive unless a model beats it (section 9)."""
    a = metrics[metrics.subset == "all"]
    rows = []
    for c, g in a.groupby("county", sort=False):
        g = g.set_index("method")
        best = g.mase.idxmin()
        if g.loc[best, "mase"] >= g.loc["seasonal_naive", "mase"]:
            best = "seasonal_naive"
        rows.append({"county": c, "method": best, "mase": g.loc[best, "mase"],
                     "mase_seasonal_naive": g.loc["seasonal_naive", "mase"],
                     "mase_ratio_to_naive": g.loc[best, "mase"] / g.loc["seasonal_naive", "mase"],
                     "bias_pct": g.loc[best, "bias_pct"], "coverage80": g.loc[best, "coverage80"],
                     "coverage95": g.loc[best, "coverage95"], "calibrated80": bool(g.loc[best, "calibrated80"]),
                     "calibrated95": bool(g.loc[best, "calibrated95"])})
    order = {c: i for i, c in enumerate(GULF)}
    return pd.DataFrame(rows).sort_values("county", key=lambda s: s.map(order)).reset_index(drop=True)


def storm_shortfalls(series, sel, windows, usable) -> pd.DataFrame:
    """(actual - forecast) / forecast for each usable county-month in a storm window, the forecast made by the
    county's selected method from the origin one month before the landfall month (plan section 11)."""
    rows = []
    w = windows[windows.county.isin(usable)]
    for (storm, lm, c), g in w.groupby(["storm", "landfall_month", "county"], sort=False):
        s = series[c]
        origin = lm - pd.DateOffset(months=1)
        method = sel.set_index("county").loc[c, "method"]
        f = fit_forecast(method, s.loc[START:origin, "value"], h=3).set_index("target")
        for _, r in g.iterrows():
            if bool(s.loc[r.date, "missing"]):
                continue                                         # filled months are left out
            a = float(s.loc[r.date, "tdt"])
            fv = float(f.loc[r.date, "forecast"])
            rows.append({"storm": storm, "landfall_month": lm, "county": c, "date": r.date,
                         "window_month": int(r.window_month), "method": method, "forecast": fv, "actual": a,
                         "shortfall": (a - fv) / fv})
    return pd.DataFrame(rows)


def shortfall_profile(short: pd.DataFrame) -> pd.DataFrame:
    g = short.groupby("window_month").shortfall
    return pd.DataFrame({"window_month": g.median().index, "n": g.size().values, "p25": g.quantile(0.25).values,
                         "median": g.median().values, "p75": g.quantile(0.75).values})


def scenario(fc: pd.DataFrame, short: pd.DataFrame) -> pd.DataFrame:
    """A September 2026 landfall near each county: the pooled shortfall for window months 0, 1, 2 applied to
    September, October and November 2026 of the baseline forecast (plan section 11). A planning scenario."""
    prof = shortfall_profile(short).set_index("window_month")
    months = {0: pd.Timestamp("2026-09-01"), 1: pd.Timestamp("2026-10-01"), 2: pd.Timestamp("2026-11-01")}
    rows = []
    for c, g in fc.groupby("county", sort=False):
        g = g.set_index("target")
        base = float(g.forecast.sum())
        out = {"county": c, "baseline_total": base}
        for q in ("p25", "median", "p75"):
            change = sum(float(g.loc[months[k], "forecast"]) * float(prof.loc[k, q]) for k in months)
            out[f"change_{q}"] = change
            out[f"change_{q}_pct"] = change / base * 100
        rows.append(out)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    s = run()
    print(json.dumps({k: s[k] for k in ("generated_utc", "usable_counties")}, indent=2))
    sys.exit(0)
