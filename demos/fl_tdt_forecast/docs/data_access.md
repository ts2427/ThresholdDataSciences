# Data access: Florida Department of Revenue, Form 3 (checked 2026-12-14)

Demonstration on public data, not client work.

## Source
- Florida Department of Revenue, Office of Tax Research, data portal "Tax Research" page:
  https://floridarevenue.com/dataportal/Pages/TaxResearch.aspx
- Form 3, "Local Government Tax Receipts by County": one Excel workbook per state fiscal year (July to June),
  linked from that page as `/dataPortal/GTA/Form 3/F3FY<year>.xlsx`. The page lists 28 workbooks, FY1999 through
  FY2026 (FY2026 is the current, partial year).
- Each workbook has a summary tab and one tab per tax, including "Tourist Development Tax", which the summary tab
  says holds the monthly figures ("check individual tabs for monthlies").
- The tables mark self-administering counties with "*": "* Indicates self-administration of the Tourist Development
  Tax; totals provided by the counties' Tax Collectors."

## robots.txt (https://floridarevenue.com/robots.txt, read 2026-12-14)
For all user agents it allows `/Forms_library/current/*` and disallows `/Forms_library/20*`, `/dor/*`, `*/Lists/*`,
`*/disasterprep/*` and a few seasonal campaign paths. Two named site-checking tools have longer lists. Nothing
disallows `/dataPortal/`, where the Form 3 workbooks are.

## Terms and notices
- The DOR site's Privacy Notice (https://floridarevenue.com/Pages/privacy.aspx) refers terms of use to the
  "Conditions of Use found at MyFlorida.com" (http://www.myflorida.com/myflorida/copyright.html). That link now
  redirects to a "not found" page on myflorida.gov.
- The State of Florida footer on that page links to "Terms and Conditions"
  (https://www.dms.myflorida.com/terms_and_conditions, the Department of Management Services). Read 2026-12-14, it is
  a disclaimer: content is for informational purposes only; the Department disclaims warranties, including of the
  accuracy, completeness or availability of data; licensed clipart and images are for viewing only. It places no
  restriction on reusing published tax data.
- No notice on the portal page restricts downloading or reuse of the Form 3 tables. They are public records of a
  state agency.

## How the files are fetched
- One request per workbook, sequentially, with the HTTP client's default identification (no browser imitation), only
  for the Form 3 files listed on the portal page.
- Test request, 2026-12-14: `https://floridarevenue.com/dataPortal/GTA/Form%203/F3FY2025.xlsx` returned HTTP 200,
  an Excel 2007+ workbook of 154,668 bytes.
- If the site ever refuses automated access, the work stops and the refusal is recorded here.

## NOAA National Hurricane Center: HURDAT2 (read 2026-12-14)
- Source: the Atlantic best-track file linked from https://www.nhc.noaa.gov/data/ ("hurdat2-1851-2025-092326.txt"),
  used only for hurricane landfall dates and positions (the storm windows in `forecast_plan.md`).
- robots.txt (https://www.nhc.noaa.gov/robots.txt): `User-agent: *` with an empty `Disallow`, so nothing is
  disallowed. NOAA data are U.S. Government works.
- Fetched once by `src/storms.py`, stored unchanged in `data/raw/`, with a row in `data/manifest.csv`.
