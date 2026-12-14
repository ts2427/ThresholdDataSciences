"""Hurricane landfalls for the storm windows: NOAA National Hurricane Center HURDAT2 (Atlantic best track).

Downloads the HURDAT2 file linked from https://www.nhc.noaa.gov/data/ (stored unchanged in data/raw/, with a manifest
row) and lists landfall records ("L") at hurricane strength ("HU") on or near Florida's Gulf coast.
Run from demos/:  python -m fl_tdt_forecast.src.storms
"""
import csv
import hashlib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parents[1]
RAW = HERE / "data" / "raw"
MANIFEST = HERE / "data" / "manifest.csv"
DATA_PAGE = "https://www.nhc.noaa.gov/data/"


def coord(v: str) -> float:
    x = float(v[:-1])
    return -x if v[-1] in "SW" else x


def landfalls(text: str) -> pd.DataFrame:
    """Every landfall record ("L") in a HURDAT2 file: storm id, name, time, status, lat, lon, max wind (kt)."""
    out, sid, name = [], None, None
    for line in text.splitlines():
        f = [x.strip() for x in line.split(",")]
        if re.match(r"^AL\d{6}$", f[0]):
            sid, name = f[0], f[1]
            continue
        if len(f) > 7 and f[2] == "L":
            out.append({"storm_id": sid, "name": name.title(),
                        "time_utc": datetime.strptime(f[0] + f[1], "%Y%m%d%H%M").strftime("%Y-%m-%d %H:%M"),
                        "status": f[3], "lat": coord(f[4]), "lon": coord(f[5]), "max_wind_kt": int(f[6])})
    return pd.DataFrame(out)


def main() -> int:
    s = requests.Session()
    page = s.get(DATA_PAGE, timeout=60)
    if page.status_code != 200:
        print(f"NHC data page refused: HTTP {page.status_code}; stopping", file=sys.stderr)
        return 1
    path = re.search(r'href="(/data/hurdat/hurdat2-1851-\d{4}-\d+\.txt)"', page.text).group(1)
    url = "https://www.nhc.noaa.gov" + path
    r = s.get(url, timeout=120)
    if r.status_code != 200:
        print(f"{url}: HTTP {r.status_code}; stopping", file=sys.stderr)
        return 1
    name = path.rsplit("/", 1)[1]
    (RAW / name).write_bytes(r.content)
    row = {"file": f"data/raw/{name}", "url": url,
           "retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "bytes": len(r.content), "sha256": hashlib.sha256(r.content).hexdigest()}
    rows = [x for x in csv.DictReader(MANIFEST.open(encoding="utf-8")) if x["file"] != row["file"]] + [row]
    with MANIFEST.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda x: x["file"]))
    lf = landfalls(r.content.decode("utf-8", "replace"))
    lf.to_csv(HERE / "data" / "processed" / "hurdat2_landfalls.csv", index=False)
    print(f"{name}: {len(r.content)} bytes; {len(lf)} landfall records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
