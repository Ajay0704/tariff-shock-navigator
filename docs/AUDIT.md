# Audit and Changes (November 2026)

Version 1 (March 2026) reported **$186.6B** of tariff exposure on 2023 imports. An audit of the code against
first-party sources found the import data and arithmetic correct, but the tariff rates and risk scores were not
sourced. Version 2 rebuilds the rates from the official U.S. tariff schedule as of April 15, 2026.

## What was wrong in version 1

| Item | Version 1 | Finding | Version 2 |
|---|---|---|---|
| Tariff rates | Hand-typed dict in `02_process_data.py`, "from USTR published schedules" | No source file; the HTS download in script 01 was never used | Built per product from HTS 2026 Rev 5 chapter 99 lists and MFN rates (`00_fetch_hts.py`) |
| Vietnam 46%, India 26% | "April 2025 executive order" | These are EO 14257 Annex I rates (90 FR 15041), suspended from April 10, 2025 by EO 14266 (90 FR 15625) and replaced by EO 14326 (90 FR 37963) | Vietnam +20% (9903.02.69), India +25% (9903.02.26) |
| China 25% / 37% / 27.5% | Chapter-level guesses | Section 301 is set per product: lists 1-3 25%, list 4A 7.5% (85 FR 3741), 2024 increases up to 100% (89 FR 76581) | Per-product Section 301 plus the IEEPA fentanyl 10% and reciprocal 10% |
| Exempt goods | Charged at the country rate | $11.1B of v1 exposure was on goods exempt under EO 14257 Annex II | Reciprocal exemption lists of note 2(v)(iii) applied |
| MFN duties | Ignored | Normal duties (e.g. 16.5% on cotton T-shirts) were missing | Included from HTS column 1 |
| Country risk scores 9.2 / 6.8 / 4.5 / 2.8 | Presented as model output | Hand-set; no calculation; composite took 8 distinct values | Data-derived score per line (rate level + rise since Jan 2025) |
| Scenarios | +25% and -10% multipliers | Not policy scenarios | Two real, dated regimes: January 1, 2025 and April 15, 2026 |
| Margin impact | "35% of tariff cost absorbed" | No source | Removed |
| BLS spikes | 125 | Month names parsed to 0, so months were ordered backwards within each year | Month from the period code; 114 spikes |
| Federal Register | Described as feeding the analysis | Only counted; capped at 100 by the page size; query starts 2023, not 2024 | Described as context only |
| Briefing finding 3 | "Diversify toward Mexico for steel" | Steel and aluminum were 100% of Mexico's modelled exposure | Finding rewritten from the data |
| Reproducibility | Script 03 changed into `/home/user/workspace/...`; Census API now needs a key | Pipeline did not rerun | Paths relative to the repo; `CENSUS_API_KEY` supported |

## How version 2 was checked

- `scripts/verify.py`: totals reconcile across all output files; each line's rate equals the sum of its layers;
  nine known products match a hand calculation from the notes (smartphones, laptops, toys, EVs, wooden beds,
  Vietnamese phones, Indian gold jewelry, Mexican cars and computers).
- Section 301 list sizes match the scale of the published lists (list 1: 856 subheadings, list 2: 283, list 3: 5,906,
  list 4A: 2,960).
- Every rate's heading was read in the Rev 5 text with its status note (for example, 9903.01.63 "suspended",
  9903.01.84 "terminated as of February 7, 2026").

## Known limits

See "What the Model Does Not Do" in the [README](../README.md).
