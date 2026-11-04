# KPI Dictionary
## Tariff Shock Navigator

**Version:** 2.0 (rates rebuilt from HTS 2026 Rev 5; see [AUDIT.md](AUDIT.md))
**Date:** April 2026 rates; audited November 2026
**Author:** Ajay Karthick

Every field below is computed by the scripts from U.S. Census Bureau, USITC tariff schedule and BLS data.
Design choices (the risk-score weights and tier cut-offs) are labelled as such.

---

## 1. Trade value

### import_value_usd
- **Definition:** 2023 import value of one HS10 product from one country (Census general imports, `GEN_VAL_YR`, December year-to-date)
- **Totals:** China $427.2B, Vietnam $114.4B, India $83.6B, Mexico $472.9B; **$1,098.1B** across 42,327 lines

## 2. Tariff layers (percent of customs value, April 15, 2026)

| Field | Definition | Source (HTS 2026 Rev 5) |
|---|---|---|
| `mfn_pct` | MFN column 1 general ad valorem rate of the product's HS8 subheading; Mexico 0 (USMCA assumed claimed); specific per-unit duties count as 0 | column 1 general |
| `mfn_kind` | `ad_valorem`, `free`, `specific`, `compound` or `none`, from the rate text | column 1 general |
| `s301_pct` | China only. Lists 1-3 25%, list 4A 7.5%; where a 2024 four-year-review rate applies ("Increase rate to X", USTR 89 FR 76581) it replaces the list rate | ch. 99 U.S. notes 20, 31 |
| `s232_type`, `s232_pct` | Section 232 category and rate: vehicles 25%, auto parts 25%, trucks 25%, buses 10%, truck parts 25%, metals 50% / 25% / raised to 15% total, lumber 10%, upholstered furniture and cabinets 25% | notes 16, 33, 37, 38 |
| `fentanyl_pct` | China 10% (9903.01.24); Mexico 25% only for non-USMCA goods (none, under the USMCA assumption) | note 2(u); heading 9903.01.01 |
| `reciprocal_pct` | China 10%, Vietnam 20%, India 25%, Mexico 0; 0 for products in note 2(v)(iii) and for goods paying section 232 metals or vehicle/truck duties (note 2(v)(vi)-(xvi)); still applies to wood | headings 9903.01.25, 9903.02.69, 9903.02.26 |
| `recip_exempt` | True if the product is on the reciprocal exemption lists | note 2(v)(iii)(a), (b) |
| `tariff_rate_pct` | Sum of the five layers above | |
| `tariff_exposure_usd` | `import_value_usd * tariff_rate_pct / 100` | |

### rate_jan2025_pct, exposure_jan2025_usd
- **Definition:** Rate and tariff on January 1, 2025: MFN + Section 301 in force then (lists and the 2024 increases effective by that date) + 25% on steel articles and 10% on aluminum articles (Proclamations 9705, 9704), not for Mexico (Proclamations 9893, 9894)

## 3. Risk (design choice, computed from the data)

### composite_risk (per line, 0-10)
- **Formula:** `5 * min(tariff_rate_pct / 50, 1) + 5 * min(max(tariff_rate_pct - rate_jan2025_pct, 0) / 50, 1)`
- **Meaning:** half for how high the April 2026 rate is, half for how much it rose since January 2025

### risk_score (per country), risk_tier, line_risk_tier
- **risk_score:** import-weighted average of `composite_risk` for the country. China 5.0, India 3.8, Vietnam 3.4, Mexico 1.6
- **Tiers:** Critical >= 7.5, High >= 5, Medium >= 2.5, Low below 2.5

## 4. Before / after

### scenario, adjusted_tariff_rate_pct, adjusted_tariff_exposure_usd (scenario_results.csv)
- `jan2025` uses `rate_jan2025_pct`; `apr2026` uses `tariff_rate_pct`. Totals: **$58.4B** and **$214.4B**
- Both are real, dated rate regimes; the file replaces the earlier +25% / -10% multiplier scenarios

### effective_tariff_rate_pct (country_summary.csv)
- Exposure divided by import value. April 2026: China 32.3%, India 20.1%, Vietnam 19.2%, Mexico 8.0%

## 5. BLS import prices (bls_trends.csv)

| Field | Definition |
|---|---|
| `series_id` | EIUIR (all imports), EIUIR100 (industrial supplies), EIUIR300 (capital goods), EIUIR400 (consumer goods). EIUIR200 and EIUINS returned no data |
| `month_num`, `date` | From the BLS period code (M01-M12); M13 annual averages dropped |
| `mom_change_pct` | Change from the previous month; blank when the previous month is missing (October 2025 is missing for three series) |
| `spike` | `abs(mom_change_pct) > 0.5`; **114** spikes, 2020-2025 |
| `yoy_change_pct` | Change from the same month a year earlier |

## 6. Coverage

- 42,327 lines, 16,344 HS10 codes, 98 HS chapters; MFN rate found for 99.5% of lines (97.9% of value)
- Unmatched value is chapter 98/99 (U.S. goods returned, low-value estimates), treated as duty-free
- $56.9B of imports have specific or compound MFN rates whose per-unit part is not counted
