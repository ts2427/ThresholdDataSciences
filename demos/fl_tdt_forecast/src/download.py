"""Step 1: download the Florida DOR Form 3 workbooks ("Local Government Tax Receipts by County").

The list of workbooks is read from the portal page itself, so only files the Department links are fetched. One
request at a time, a second apart, with the HTTP client's default identification. Raw files are stored unchanged in
data/raw/ and every file gets a manifest row: URL, retrieval time (UTC), size in bytes and SHA-256.
Run from demos/:  python -m fl_tdt_forecast.src.download
"""
import csv
import hashlib
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin

import requests

HERE = Path(__file__).resolve().parents[1]
RAW = HERE / "data" / "raw"
MANIFEST = HERE / "data" / "manifest.csv"
PORTAL = "https://floridarevenue.com/dataportal/Pages/TaxResearch.aspx"
FIELDS = ["file", "url", "retrieved_utc", "bytes", "sha256"]


def form3_links(page_html: str) -> list:
    """The Form 3 workbook paths listed on the portal page, newest first, as absolute URLs."""
    paths = re.findall(r'value="(/dataPortal/GTA/Form 3/F3FY\d{4}\.xlsx?)"', page_html)
    seen, out = set(), []
    for p in paths:
        if p not in seen:
            seen.add(p)
            out.append(urljoin("https://floridarevenue.com", quote(p)))
    return out


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    page = s.get(PORTAL, timeout=60)
    if page.status_code != 200:
        print(f"portal refused: HTTP {page.status_code}; stopping", file=sys.stderr)
        return 1
    links = form3_links(page.text)
    print(f"{len(links)} Form 3 workbooks listed on the portal page")
    rows = []
    for url in links:
        name = url.rsplit("/", 1)[1]
        r = s.get(url, timeout=120)
        when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if r.status_code != 200:
            print(f"{name}: HTTP {r.status_code}; stopping (refusals are recorded, never worked around)",
                  file=sys.stderr)
            return 1
        (RAW / name).write_bytes(r.content)
        rows.append({"file": f"data/raw/{name}", "url": url, "retrieved_utc": when, "bytes": len(r.content),
                     "sha256": sha256(r.content)})
        print(f"{name}: {len(r.content)} bytes")
        time.sleep(1)
    with MANIFEST.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["file"]))
    print(f"manifest: {MANIFEST.relative_to(HERE.parent)} ({len(rows)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
