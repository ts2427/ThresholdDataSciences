"""Tests for the Forecasting & Planning demonstration (Florida tourist development tax).

- the parser reproduces the printed state totals, with every documented exception asserted at its exact gap;
- the raw files match the manifest;
- the plan was committed before the first model output;
- every forecast carries its 80% and 95% range;
- the backtest metrics recompute from the stored forecasts.
"""
import csv
import hashlib
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fl_tdt_forecast.src.parse import check_totals, parse_all

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "results"

# Documented exceptions (docs/data_audit.md section 2): parsed minus printed, exactly.
ROUNDING_FY1999_2003 = {  # the workbooks' footnote: historical data rounded to the nearest dollar
    "1998-11": -2.0, "2000-02": 2.0, "2000-05": -2.0, "2000-06": -1.0, "2000-07": 1.0, "2000-08": 2.0,
    "2000-10": 1.0, "2001-01": -2.0, "2001-02": 4.0, "2001-03": 2.0, "2001-04": -1.0, "2001-05": 3.0,
    "2001-06": -2.0, "2001-07": -1.0, "2001-08": 1.0, "2001-09": 2.0, "2002-02": 2.0, "2002-03": 1.0,
    "2002-05": 2.0, "2002-07": 3.0, "2002-09": -1.0, "2002-10": -1.0, "2002-11": 3.0, "2002-12": -2.0,
    "2003-01": -2.0, "2003-02": 4.0, "2003-05": -1.0, "2003-06": 4.0}
AUGUST_FORMULA = {"2011-08": -1510390.18,   # FY2012: =SUM(C8:C78) takes in C8 (1,469,634.18) and the header date (40,756)
                  "2012-08": -41122.00}     # FY2013: =SUM(C8:C78) takes in the header date (41,122)
FY2022_TYPED_TOTAL = {  # typed STATE TOTAL inconsistent with the county rows; cause unknown
    "2021-07": -1767794.47, "2021-08": 3326353.11, "2021-09": 2725336.01, "2021-10": 3031621.68,
    "2021-11": 3082660.30, "2021-12": 5116124.19, "2022-01": 7201995.44, "2022-02": 9301537.40,
    "2022-03": 52045759.57, "2022-04": 50832435.35, "2022-05": 42729069.11, "2022-06": 59041625.71}


@pytest.fixture(scope="module")
def parsed():
    df, totals = parse_all()
    chk = check_totals(df, totals)
    chk["ym"] = chk.apply(lambda r: f"{int(r.year)}-{int(r.month):02d}", axis=1)
    return df, chk.set_index("ym")


def test_parser_reproduces_the_printed_state_totals(parsed):
    _, chk = parsed
    assert len(chk) == 336 and chk.printed_total.notna().all()
    expected = {**ROUNDING_FY1999_2003, **AUGUST_FORMULA, **FY2022_TYPED_TOTAL}
    for ym, row in chk.iterrows():
        want = expected.get(ym, 0.0)
        assert row.difference == pytest.approx(want, abs=0.005), (ym, row.difference, want)


def test_every_month_has_all_67_county_rows(parsed):
    df, chk = parsed
    assert set(chk["rows"]) == {67}
    assert df.county.nunique() == 67


def test_raw_files_match_the_manifest():
    rows = list(csv.DictReader((HERE / "data" / "manifest.csv").open(encoding="utf-8")))
    assert len(rows) == 29                                  # 28 Form 3 workbooks and the HURDAT2 file
    for r in rows:
        data = (HERE / r["file"]).read_bytes()
        assert len(data) == int(r["bytes"]) and hashlib.sha256(data).hexdigest() == r["sha256"], r["file"]


def _plan_time() -> datetime:
    text = (HERE / "docs" / "forecast_plan.md").read_text(encoding="utf-8")
    stamp = re.search(r"Written (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)", text).group(1)
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def test_plan_predates_the_first_model_output():
    import json
    out = json.loads((RES / "fl_tdt_forecast.json").read_text(encoding="utf-8"))
    started = datetime.strptime(out["generated_utc_started"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert _plan_time() < started
    # With git history available, the plan's own commit also predates the model run, and contains no model output.
    repo = HERE.parents[1]
    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=repo, capture_output=True, text=True)
    if shallow.returncode != 0 or shallow.stdout.strip() == "true":
        # In a shallow clone every file looks as if it was added in the one commit present, so the history check
        # would compare the wrong commit. The plan's stated timestamp has already been checked above.
        pytest.skip("shallow clone: no git history for the plan's commit")
    log = subprocess.run(["git", "log", "--diff-filter=A", "--format=%H %cI", "--",
                          "demos/fl_tdt_forecast/docs/forecast_plan.md"], cwd=repo, capture_output=True, text=True)
    if log.returncode != 0 or not log.stdout.strip():
        pytest.fail("the plan's adding commit was not found in the git history")
    sha, when = log.stdout.strip().splitlines()[-1].split()
    assert datetime.fromisoformat(when) < started
    files = subprocess.run(["git", "show", "--name-only", "--format=", sha], cwd=repo, capture_output=True,
                           text=True).stdout.split()
    assert files == ["demos/fl_tdt_forecast/docs/forecast_plan.md"]          # committed alone
    tree = subprocess.run(["git", "ls-tree", "-r", "--name-only", sha, "demos/fl_tdt_forecast/results"], cwd=repo,
                          capture_output=True, text=True).stdout.split()
    assert not [f for f in tree if re.search(r"backtest|forecast_fy|scenario|selection|fl_tdt_forecast\.json", f)]


def test_forecasts_carry_both_ranges():
    fc = pd.read_csv(RES / "forecast_fy2027.csv")
    assert len(fc) == 12 * fc.county.nunique()
    cols = ["lo95", "lo80", "forecast", "hi80", "hi95"]
    assert fc[cols].notna().all().all() and (fc[cols] > 0).all().all()
    assert (fc.lo95 <= fc.lo80).all() and (fc.lo80 <= fc.forecast).all()
    assert (fc.forecast <= fc.hi80).all() and (fc.hi80 <= fc.hi95).all()
    assert sorted(fc.h.unique()) == list(range(1, 13))


def test_backtest_metrics_recompute_from_stored_forecasts():
    bt = pd.read_csv(RES / "backtest_forecasts.csv")
    m = pd.read_csv(RES / "backtest_metrics.csv")
    s = bt[~bt["filled"]].copy()
    s["ase"] = (s.forecast - s.actual).abs() / s.scale
    s["pe"] = (s.forecast - s.actual) / s.actual * 100
    s["in80"] = (s.actual >= s.lo80) & (s.actual <= s.hi80)
    s["in95"] = (s.actual >= s.lo95) & (s.actual <= s.hi95)
    for subset, part in (("all", s), ("excluding_storm_windows", s[~s.in_storm_window])):
        g = part.groupby(["county", "method"]).agg(n=("ase", "size"), mase=("ase", "mean"), bias_pct=("pe", "mean"),
                                                    coverage80=("in80", "mean"), coverage95=("in95", "mean"))
        stored = m[m.subset == subset].set_index(["county", "method"]).loc[g.index]
        for col in g.columns:
            np.testing.assert_allclose(stored[col].to_numpy(dtype=float), g[col].to_numpy(dtype=float), rtol=1e-9,
                                       err_msg=f"{subset} {col}")


def test_selection_follows_the_plan():
    m = pd.read_csv(RES / "backtest_metrics.csv")
    sel = pd.read_csv(RES / "selection.csv").set_index("county")
    a = m[m.subset == "all"]
    for c, g in a.groupby("county"):
        g = g.set_index("method")
        best = g.mase.idxmin()
        want = best if g.loc[best, "mase"] < g.loc["seasonal_naive", "mase"] else "seasonal_naive"
        assert sel.loc[c, "method"] == want, c


def test_annual_ranges():
    """Annual ranges (an addition after the plan, docs/deviations.md): nine rows; every published range is ordered
    and rests on at least 24 complete origins; a county under 24 has no range, only its total and the note; and
    n_origins is the number of backtest origins whose 12 following months are all reported."""
    from fl_tdt_forecast.src.annual_range import MIN_ORIGINS, complete_origin_ratios
    t = pd.read_csv(RES / "forecast_fy2027_annual.csv", keep_default_na=True)
    assert len(t) == 9 and t.county.is_unique
    sel = pd.read_csv(RES / "selection.csv")
    assert sorted(t.county) == sorted(sel.county)
    ratios = complete_origin_ratios(pd.read_csv(RES / "backtest_forecasts.csv"), sel)
    counts = ratios.groupby("county").size()
    for r in t.itertuples():
        assert r.n_origins == counts.get(r.county, 0), r.county
        ranges = [r.lo95, r.lo80, r.hi80, r.hi95]
        if r.n_origins >= MIN_ORIGINS:
            assert r.lo95 <= r.lo80 <= r.hi80 <= r.hi95, r.county
            assert not (isinstance(r.note, str) and r.note), r.county
        else:
            assert all(pd.isna(x) for x in ranges), r.county
            assert r.note == f"not shown: {r.n_origins} complete origins, {MIN_ORIGINS} required", r.county
    assert t.loc[t.county == "Taylor", "n_origins"].item() == 22


def test_annual_miss_by_origin_year():
    """The miss table (an addition after the plan) recomputes from the backtest, and its origins add up to each
    county's complete origins in the annual-range file."""
    from fl_tdt_forecast.src.annual_miss import miss_by_origin_year
    stored = pd.read_csv(RES / "annual_miss_by_origin_year.csv")
    fresh = miss_by_origin_year()
    pd.testing.assert_frame_equal(stored, fresh, check_dtype=False)
    annual = pd.read_csv(RES / "forecast_fy2027_annual.csv").set_index("county")["n_origins"]
    assert stored.groupby("county")["n_origins"].sum().to_dict() == annual.to_dict()
    assert (stored.min_miss_pct <= stored.median_miss_pct).all() and (stored.median_miss_pct <= stored.max_miss_pct).all()
