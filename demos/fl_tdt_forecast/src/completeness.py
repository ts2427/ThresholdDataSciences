"""Apply the completeness rule of forecast_plan.md section 3 (data_audit.md section 9) to the 23 Gulf Coast counties.

Uses data completeness only. Writes results/county_completeness.csv. Run from demos/:
    python -m fl_tdt_forecast.src.completeness
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parents[1]
GULF = ["Escambia", "Santa Rosa", "Okaloosa", "Walton", "Bay", "Gulf", "Franklin", "Wakulla", "Jefferson", "Taylor",
        "Dixie", "Levy", "Citrus", "Hernando", "Pasco", "Pinellas", "Hillsborough", "Manatee", "Sarasota", "Charlotte",
        "Lee", "Collier", "Monroe"]
WINDOW = (pd.Timestamp("2011-07-01"), pd.Timestamp("2026-06-01"))
LAST12 = pd.Timestamp("2025-07-01")
MAX_MISSING, MAX_RUN = 9, 2


def load(path=HERE / "data" / "processed" / "tdt_monthly.csv") -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"county_code": str})
    df["date"] = pd.to_datetime(dict(year=df.year, month=df.month, day=1))
    df["missing"] = df["blank"] | (df["tdt"] == 0)
    return df


def longest_run(flags) -> int:
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def assess(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in GULF:
        s = df[(df.county == c) & df.date.between(*WINDOW)].sort_values("date")
        assert len(s) == 180, (c, len(s))
        n_miss = int(s.missing.sum())
        run = longest_run(s.missing)
        last12 = int(s[s.date >= LAST12].missing.sum())
        reasons = []
        if n_miss > MAX_MISSING:
            reasons.append(f"{n_miss} missing months (more than {MAX_MISSING})")
        if run > MAX_RUN:
            reasons.append(f"{run} consecutive missing months (more than {MAX_RUN})")
        if last12:
            reasons.append(f"{last12} missing in July 2025 to June 2026")
        rows.append({"county": c, "months": len(s), "missing_months": n_miss, "longest_missing_run": run,
                     "missing_last_12": last12, "usable": not reasons, "reason": "; ".join(reasons)})
    return pd.DataFrame(rows)


def main() -> int:
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    res = assess(load())
    res.to_csv(out / "county_completeness.csv", index=False)
    print(res.to_string(index=False))
    print(f"\n{int(res.usable.sum())} of {len(res)} counties pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
