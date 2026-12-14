# Data audit: Florida Form 3, Tourist Development Tax (written 2026-12-14, before any modelling)

Demonstration on public data, not client work.

Source: Florida Department of Revenue, Office of Tax Research, Form 3 "Local Government Tax Receipts by County",
the "Tourist Development Tax" tab of each fiscal-year workbook (see `data_access.md` and `../data/manifest.csv`).
Parsed by `src/parse.py` into `data/processed/tdt_monthly.csv`: 28 workbooks, FY1999 to FY2026 (July 1998 to June
2026), 67 counties, 22,512 county-months. Every figure below is computed from those files.

## 1. Months missing or unreadable
- None. All 28 workbooks open, every one has the "Tourist Development Tax" tab in the same layout (headers on row 9,
  one row per county, a STATE TOTAL row), and all 336 months from July 1998 to June 2026 are present with 67 county
  rows each.
- The FY2026 workbook (July 2025 to June 2026) is complete.
- FY1999's month headers print the years as 1920 and 1921. The parser takes each month from the file's fiscal year
  and the column's position, never from the header cells, so this has no effect.

## 2. Parsed state totals against the printed STATE TOTAL row
The sum of the county rows equals the printed state total, to the cent, in every month of FY2004 to FY2011, FY2014
to FY2021 and FY2023 to FY2026. The exceptions, each kept in the data as published and tested at its exact gap
(`tests/test_parse.py`):

| Year | Months | Parsed minus printed | What the workbook shows |
|---|---|---|---|
| FY1999 to FY2003 | 28 of 60 months | between -$2 and +$4 | The workbooks' own footnote: "Due to rounding of historical data to the nearest dollar, totals do not exactly equal the sum of the parts". |
| FY2012 | August 2011 | -$1,510,390.18 | The August total's formula is `=SUM(C8:C78)` (the other months start at row 12). Its range takes in a stray $1,469,634.18 in cell C8, above the header, and the header's date for 1 August 2011, which Excel counts as 40,756. 1,469,634.18 + 40,756 = 1,510,390.18. |
| FY2013 | August 2012 | -$41,122.00 | The same `=SUM(C8:C78)` formula; it counts the header's date for 1 August 2012, Excel's 41,122. |
| FY2022 | all 12 months | between -$1.8M and +$59.0M | See below. |

**FY2022 (July 2021 to June 2022).** The STATE TOTAL row holds typed values, not formulas. Over the year it shows
$1,202,280,184.02; the county rows add up to $1,438,946,907.43, $236,666,723.41 more. The workbook's summary tab
("SFY2122") repeats the same county figures and the same typed state total. The cause is unknown.

| Month | STATE TOTAL row | Sum of county rows | Sum minus total |
|---|---|---|---|
| July 2021 | $152,048,241.50 | $150,280,447.03 | -$1,767,794.47 |
| August 2021 | $100,508,725.26 | $103,835,078.37 | $3,326,353.11 |
| September 2021 | $77,069,099.82 | $79,794,435.83 | $2,725,336.01 |
| October 2021 | $79,390,811.51 | $82,422,433.19 | $3,031,621.68 |
| November 2021 | $86,272,483.89 | $89,355,144.19 | $3,082,660.30 |
| December 2021 | $95,699,404.18 | $100,815,528.37 | $5,116,124.19 |
| January 2022 | $99,373,908.13 | $106,575,903.57 | $7,201,995.44 |
| February 2022 | $116,483,862.20 | $125,785,399.60 | $9,301,537.40 |
| March 2022 | $113,023,147.59 | $165,068,907.16 | $52,045,759.57 |
| April 2022 | $114,567,535.76 | $165,399,971.11 | $50,832,435.35 |
| May 2022 | $92,727,887.33 | $135,456,956.44 | $42,729,069.11 |
| June 2022 | $75,115,076.85 | $134,156,702.56 | $59,041,625.71 |

**Decision (Tim, 14 December 2026):** the county rows are the record for FY2022. The typed state total is documented
here as inconsistent with them and is not used. A question to the Office of Tax Research is drafted in
`note_to_dor_fy2022.md`; nothing waits on the reply.

## 3. County annual column
Each county row also prints a fiscal-year total. In 10 of the 1,876 county-years it differs from the sum of that
row's twelve months by more than $2 (printed annual minus the months): Escambia FY2002 (+$3), Nassau FY2003 (+$3),
Orange FY2003 (-$750,010), Union FY2009 (annual blank, months $0), Wakulla FY2013 (-$9,394.29), Hernando FY2025 and
FY2026, Seminole FY2025 and FY2026, and Leon FY2026. In the five FY2025 and FY2026 rows the gap equals the row's July figure exactly, so the printed annual leaves
July out. The analysis uses the monthly cells only; the annual column is not used.

## 4. Shifted columns
No row has values beyond the annual column, and no month falls outside its column's fiscal year (months are placed
by position). The checks above (state totals by month, county annual by row) found no sign of a shifted column.

## 5. Self-administration and state administration
A "*" before a county's name marks self-administration: "totals provided by the counties' Tax Collectors". The flag
changes for these counties (fiscal year in which the new status first appears):

| County | Change |
|---|---|
| Alachua, Baker, Gulf, Indian River, Lake, Suwannee | to self-administration, FY2004 |
| Citrus | to state administration, FY2007 |
| Taylor | to self-administration, FY2007 |
| Wakulla | to state administration, FY2002; to self-administration, FY2003; to state administration, FY2010 |
| Putnam | to state administration, FY2002; to self-administration, FY2003 |
| Martin | to self-administration, FY2010 |
| Highlands | to self-administration, FY2014; to state administration, FY2019 |
| Marion | to self-administration, FY2018 |
| Okaloosa | to state administration, FY2018 |
| Flagler | to self-administration, FY2019 |
| Pasco | to self-administration, FY2021 |

Okaloosa: after the flag changes in FY2018 its figures continue at their earlier scale (FY2018 $20.3M, FY2022
$34.4M), then fall to $3.8M in FY2023, $8 in FY2024 and $0 in FY2025 and FY2026. The tables give no reason. This
audit does not infer one.

## 6. Tax-rate changes
Form 3 reports collections, not rates, and shows no rate changes. No official notice of rate changes was used in
this audit, so no rate break is asserted for any county. This is a limit of the analysis: a level shift in a series
may reflect a rate change that the data cannot show.

## 7. Preliminary and final figures
The tables do not label figures preliminary or final; each workbook's title reads "VALIDATED TAX RECEIPTS DATA".
Each month appears in exactly one workbook, so revisions between publications cannot be observed. Every row carries
`status` "validated".

## 8. Zeros and blanks
- Blank cells: none before FY2012; 2 in FY2012, 1 in FY2014, 3 in FY2017, then 22 to 132 a year from FY2018 to
  FY2024 (132 in FY2023), 6 in FY2025 and 3 in FY2026.
- Zero cells (not blank): 278 in FY1999 falling to 52 in FY2017 (counties that did not levy the tax, or not yet),
  under 30 a year from FY2018 to FY2023, then 211 in FY2024, 199 in FY2025 and 260 in FY2026.
- In self-administered counties a blank or zero month often sits between ordinary months: for example Lee shows $0
  for February 2025, between $5,619,380.88 in January and $6,422,749.38 in March. The tables do not say whether a zero
  is a month with no collections or a month not yet reported. This audit treats every blank or zero month in
  a county that levies the tax as **missing**, not as zero revenue.
- Blank or zero months for the 23 Gulf Coast counties, from each county's first non-zero month to June 2026:
  Escambia 3 of 336; Santa Rosa 20 of 336; Okaloosa 46 of 336; Walton 34 of 336; Bay 40 of 336; Gulf 4 of 329;
  Franklin 0 of 257; Wakulla 0 of 336; Jefferson 0 of 232; Taylor 5 of 330; Dixie 0 of 185; Levy 0 of 281; Citrus 0
  of 336; Hernando 13 of 336; Pasco 12 of 336; Pinellas 1 of 336; Hillsborough 24 of 336; Manatee 16 of 336;
  Sarasota 17 of 336; Charlotte 18 of 336; Lee 2 of 336; Collier 1 of 336; Monroe 34 of 336.

## 9. The completeness rule (set here, before any modelling; restated in `forecast_plan.md`)
Based on data completeness only, never on forecast results.

- **Window:** the modelling window, July 2011 to June 2026 (FY2012 to FY2026, 180 months).
- **Missing month:** a blank or zero month in a county that levies the tax.
- **A county is usable when, in the window:**
  1. at most 9 of the 180 months (5%) are missing;
  2. no more than 2 consecutive months are missing; and
  3. none of the last 12 months (July 2025 to June 2026) is missing, so every forecast starts from reported data.
- **Missing months in usable counties** are filled for model fitting by the rule in `forecast_plan.md`, and are
  never used as actuals when the backtest is scored.

## 10. Exclusions and fixes
| What | Action | Reason |
|---|---|---|
| FY1999 header dates (1920/1921) | Months placed by fiscal year and column | The header cells are wrong; the file name and column order are not. |
| Printed state totals, FY2012 and FY2013 August, FY2022 | Not used; county rows used | The printed totals disagree with the county rows (section 2). |
| County annual column | Not used | It disagrees with the months in 10 rows (section 3). |
| Blank or zero months | Treated as missing | The tables do not distinguish no collections from not reported (section 8). |
| Counties failing the completeness rule | Not modelled | Section 9; the list of counties that pass or fail is produced after the plan is committed. |
