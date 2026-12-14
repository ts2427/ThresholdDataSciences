"""Step 1: parse the "Tourist Development Tax" tab of every Form 3 workbook into a tidy monthly table.

Each workbook covers one state fiscal year (July to June). Month columns 1-12 are July..June of that fiscal year;
the year comes from the file name (F3FY2025 = July 2024 to June 2025), never from the header cells (FY1999's header
prints 1920 dates). County rows run from below the dashed rule to the "STATE TOTAL" row. A "*" in the county label
marks self-administration ("totals provided by the counties' Tax Collectors"). A blank cell and a 0 are kept apart:
`blank` is True when the cell is empty. Counties are keyed by their two-digit code; `county` is the code's name in
the latest workbook (code 23 is "Dade" in early years and "Miami-Dade" later), `county_as_printed` the year's label.
The tables do not label figures final or preliminary; their title reads "VALIDATED TAX RECEIPTS DATA", recorded as
`status` "validated" for every row.
Run from demos/:  python -m fl_tdt_forecast.src.parse
"""
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RAW = HERE / "data" / "raw"
OUT = HERE / "data" / "processed"
SHEET = "Tourist Development Tax"
LABEL = re.compile(r"^\s*(\d{2})\s*(\*?)\s*(.+?)\s*$")


def fiscal_year(path: Path) -> int:
    return int(re.search(r"F3FY(\d{4})", path.name).group(1))


def month_of(fy: int, col: int):
    """Column 1..12 of fiscal year `fy` -> (calendar year, month): July of fy-1 .. June of fy."""
    m = (col + 5) % 12 + 1          # 1->7, 6->12, 7->1, 12->6
    return (fy - 1 if col <= 6 else fy), m


def parse_workbook(path: Path):
    """Return (county rows, printed state totals) for one workbook."""
    fy = fiscal_year(path)
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)[SHEET]
    rows = list(ws.iter_rows(values_only=True))
    title = str(rows[0][0] or "")
    start = next(i for i, r in enumerate(rows) if r and r[0] and str(r[0]).strip().startswith("---")) + 1
    end = next(i for i, r in enumerate(rows) if r and r[0] and "STATE TOTAL" in str(r[0]).upper())
    recs, totals = [], []
    for r in rows[start:end]:
        if not r or r[0] is None:
            continue
        m = LABEL.match(str(r[0]))
        if not m:
            continue
        code, star, name = m.group(1), m.group(2), m.group(3).lstrip("*").strip()
        for col in range(1, 13):
            v = r[col] if col < len(r) else None
            y, mo = month_of(fy, col)
            recs.append({"fiscal_year": fy, "county_code": code, "county": name, "year": y, "month": mo,
                         "tdt": float(v) if isinstance(v, (int, float)) else 0.0,
                         "blank": not isinstance(v, (int, float)), "self_administered": star == "*",
                         "status": "validated" if "VALIDATED" in title.upper() else "not stated",
                         "source_file": path.name})
    tr = rows[end]
    for col in range(1, 13):
        v = tr[col]
        y, mo = month_of(fy, col)
        totals.append({"fiscal_year": fy, "year": y, "month": mo,
                       "printed_total": float(v) if isinstance(v, (int, float)) else None,
                       "total_label": str(tr[0]).strip(), "source_file": path.name})
    return recs, totals


def parse_all(raw=RAW):
    """All workbooks: (county-month table, printed state totals)."""
    recs, totals = [], []
    for p in sorted(Path(raw).glob("F3FY*.xlsx")):
        a, b = parse_workbook(p)
        recs += a
        totals += b
    df = pd.DataFrame(recs)
    latest = df.sort_values("fiscal_year").groupby("county_code")["county"].last()
    df["county_as_printed"] = df["county"]
    df["county"] = df["county_code"].map(latest)
    return df, pd.DataFrame(totals)


def check_totals(df, totals):
    """Parsed statewide totals (sum of county cells) against each table's printed STATE TOTAL, per month."""
    s = df.groupby(["fiscal_year", "year", "month"], as_index=False).agg(parsed_total=("tdt", "sum"),
                                                                       rows=("county", "size"))
    out = totals.merge(s, on=["fiscal_year", "year", "month"], how="left")
    out["difference"] = out["parsed_total"] - out["printed_total"]
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    df, totals = parse_all()
    df.to_csv(OUT / "tdt_monthly.csv", index=False)
    chk = check_totals(df, totals)
    chk.to_csv(OUT / "state_total_check.csv", index=False)
    print(f"{len(df)} county-month rows, {df['county'].nunique()} counties, fiscal years "
          f"{df['fiscal_year'].min()}-{df['fiscal_year'].max()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
