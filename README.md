# Tariff Shock Navigator

> What would a year of U.S. imports from China, Vietnam, India and Mexico cost in tariffs at the rates in force
> in April 2026, and how much of that is new since 2025? Every rate is taken from the official U.S. tariff schedule
> and every line of import data from the U.S. Census Bureau.

---

## What This Project Does

The pipeline takes 2023 U.S. imports at the most detailed product level (HS10, 42,327 product lines across the four
countries, $1,098.1B) and gives each line the tariff it would pay on **April 15, 2026**, layer by layer:

| Layer | Who pays | Where the rate and product list come from |
|---|---|---|
| MFN (normal) duty | all four | HTS column 1 general rate for the product |
| Section 301 | China | HTS ch. 99 U.S. note 20 (lists 1-4A, 9903.88) and note 31 (2024 increases, 9903.91) |
| Section 232 | all four | note 16 (steel, aluminum, copper, derivatives), note 33 (vehicles, auto parts), note 37 (wood), note 38 (trucks, buses, truck parts) |
| IEEPA fentanyl | China +10% | heading 9903.01.24 (Mexico's 25%, 9903.01.01, applies only to non-USMCA goods) |
| IEEPA reciprocal | China +10%, Vietnam +20%, India +25% | headings 9903.01.25, 9903.02.69, 9903.02.26; exemptions in note 2(v)(iii) |

Source: **HTS 2026 Revision 5**, the edition in force April 3-21, 2026 (USITC release list). It compares that with the
rates on **January 1, 2025**, before the 2025 changes: MFN, Section 301 (including the 2024 increases in force by
then) and the 2018 Section 232 duties of 25% on steel and 10% on aluminum (Proclamations 9705 and 9704, 83 FR 11625
and 11619), which did not apply to Mexico (Proclamations 9893 and 9894, 84 FR 23983 and 23987).

---

## Key Numbers

| Country | 2023 imports | Tariffs at Jan 2025 rates | Tariffs at Apr 2026 rates | Risk score | Tier |
|---|---|---|---|---|---|
| China | $427.2B | $51.8B (12.1%) | $137.8B (32.3%) | 5.0 | High |
| Vietnam | $114.4B | $4.6B (4.0%) | $21.9B (19.2%) | 3.4 | Medium |
| India | $83.6B | $2.1B (2.5%) | $16.8B (20.1%) | 3.8 | Medium |
| Mexico | $472.9B | $0.0B (0.0%) | $37.8B (8.0%) | 1.6 | Low |
| **Total** | **$1,098.1B** | **$58.4B (5.3%)** | **$214.4B (19.5%)** | | |

By layer (April 2026): Section 232 $62.6B, IEEPA reciprocal $48.4B, Section 301 $44.9B, IEEPA fentanyl $41.7B,
MFN $16.7B.

**Risk score (0-10), computed from the data:** half from the April 2026 rate (capped at 50%), half from how much the
rate rose since January 2025 (capped at 50 points). The equal weighting and the tier cut-offs (2.5 / 5 / 7.5) are a
design choice. Country scores are import-weighted averages of the line scores.

---

## Findings

1. **China carries 64% of the total.** Section 301, the 10% fentanyl duty and the 10% reciprocal rate stack on most
   goods; smartphones and laptops ($80B of 2023 imports) pay 10% because they are on the reciprocal exemption list.
2. **Vietnam and India went from 4.0% and 2.5% to about 20%.** The reciprocal duty is about four-fifths of each rise.
3. **Mexico's $37.8B is all Section 232** even if every good claims USMCA: vehicles and trucks $21.5B and metals
   $16.1B. Mexico is not a tariff-free alternative for steel, aluminum, copper or vehicles.
4. **$269.2B of these imports are exempt from the reciprocal tariff** (about two-thirds smartphones and computers,
   then energy and pharmaceuticals).
5. **BLS import prices:** 114 month-over-month moves above 0.5% across four series, 2020-2025.

---

## What the Model Does Not Do

- Uses the 2023 import mix; it does not model importers changing suppliers or volumes.
- Per-unit (specific) MFN duties count as 0 ($56.9B of imports have a specific or compound MFN rate).
- Assumes every Mexican good qualifies for and claims USMCA (a lower bound for Mexico).
- Charges vehicle and truck duties on full value, with no U.S.-content deduction (an upper bound).
- Assumes metal derivatives meet the 15% metal-weight threshold in note 16(c).
- Does not model product-specific Section 301 exclusions, or Section 232 semiconductor duties (they depend on end use).
- Counts broad auto-parts list entries outside chapter 87 (e.g. heading 8471) only when the HTS text names vehicles,
  because note 33(h) exempts goods that are not auto parts.
- Treats chapter 98/99 lines (U.S. goods returned, low-value estimates) as duty-free.

---

## Data Sources

| Source | Endpoint | Rows |
|--------|----------|------|
| U.S. Census Bureau, 2023 imports (HS10 annual) | api.census.gov/data/timeseries/intltrade/imports/hs | 42,327 |
| U.S. Census Bureau, 2023 imports (HS4 monthly) | same | 42,420 |
| USITC HTS 2026 Rev 5, chapter 99 | hts.usitc.gov/reststop/file?release=2026HTSRev5&filename=Chapter%2099 | 33 duty lists |
| USITC HTS MFN rates | hts.usitc.gov/reststop/exportList | 11,414 subheadings |
| BLS import price indexes (4 series) | api.bls.gov/publicAPI/v2/timeseries/data/ | 285 (no October 2025 value for 3 series) |
| Federal Register (context only) | federalregister.gov/api/v1/documents.json | 100 (first page of "tariff import" since 2023) |

The Census API now requires a free key (`CENSUS_API_KEY`); the 2023 pulls are saved in `data/raw/`.

---

## Project Structure

```
data/raw/                        API pulls, never edited after fetch
  hts/ch99_rev5.txt              chapter 99 text (pdftotext -layout), source of every duty list
  hts/lists_rev5.json            product lists per duty layer, each with its U.S. note and heading
  hts/mfn_hs8.json               MFN rates and HTS descriptions
data/processed/
  hs10_with_risk.csv             42,327 lines with every layer, both dates, and the risk score
  scenario_results.csv           84,654 rows (jan2025 and apr2026 for each line)
  country_summary.csv, chapter_summary.csv, monthly_trends.csv, bls_trends.csv
scripts/
  00_fetch_hts.py                download HTS Rev 5 + MFN rates and extract the duty lists
  01_fetch_all_real_data.py      Census + BLS (needs CENSUS_API_KEY)
  01b_fetch_federal_register.py  Federal Register documents
  02_process_data.py             rate stack, exposure, risk score, BLS month-over-month
  03_run_sql.py                  8 DuckDB queries -> outputs/
  04_charts.py                   6 charts -> charts/
  05_exec_briefing.py            outputs/executive_briefing.md, every figure computed
docs/                            BRD, as-is / to-be process, KPI dictionary, AUDIT.md
```

## How to Run

```bash
pip install pandas numpy requests matplotlib seaborn duckdb   # plus pdftotext (poppler)
python scripts/00_fetch_hts.py
python scripts/02_process_data.py
python scripts/03_run_sql.py
python scripts/04_charts.py
python scripts/05_exec_briefing.py
```

---

## Charts

![Exposure by HS chapter and country](charts/chart_01_tariff_exposure_heatmap.png)
![Exposure by country](charts/chart_02_country_exposure_bar.png)
![January 2025 vs April 2026](charts/chart_03_scenario_comparison.png)
![Monthly imports 2023](charts/chart_04_monthly_trends.png)
![BLS import price indexes](charts/chart_05_bls_price_index.png)
![Import value vs exposure](charts/chart_06_risk_quadrant.png)

---

## Audit

An audit in November 2026 found that the first version used hand-typed tariff rates (including Vietnam 46% and
India 26%, the April 2, 2025 rates that were suspended from April 10, 2025), hand-typed risk scores, and a BLS
month-ordering bug. This version replaces all of them; see [docs/AUDIT.md](docs/AUDIT.md).

## Documentation

- [Audit and changes](docs/AUDIT.md)
- [KPI Dictionary](docs/KPI_Dictionary.md)
- [Business Requirements Document](docs/BRD.md), [AS-IS](docs/AS_IS_Process.md), [TO-BE](docs/TO_BE_Process.md)
- [Executive Briefing](outputs/executive_briefing.md)

---

## Author

**Ajay karthick**
MSBA - Northeastern University (Dec 2025)
Business Analyst | STEM OPT | Boston, MA

Built for professional portfolio use. All data from public U.S. government sources.
