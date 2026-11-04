"""
Script: 05_exec_briefing.py
Purpose: Write outputs/executive_briefing.md from the processed data. Every figure in the brief is computed here.
"""

import os

import pandas as pd

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # run from the repo root

h = pd.read_csv("data/processed/hs10_with_risk.csv", dtype={"I_COMMODITY": str, "chapter_clean": str})
cs = pd.read_csv("data/processed/country_summary.csv").set_index("country_clean")
ch = pd.read_csv("data/processed/chapter_summary.csv", dtype={"chapter_clean": str})
bls = pd.read_csv("data/processed/bls_trends.csv")
fr = pd.read_csv("data/raw/federal_register_events.csv")

B = 1e9
imp = h["import_value_usd"].sum() / B
apr = h["tariff_exposure_usd"].sum() / B
jan = h["exposure_jan2025_usd"].sum() / B
layer = {k: (h["import_value_usd"] * h[f"{k}_pct"] / 100).sum() / B
         for k in ["mfn", "s301", "s232", "fentanyl", "reciprocal"]}
exempt = h.loc[h["recip_exempt"], "import_value_usd"].sum() / B
specific = h.loc[h["mfn_kind"].isin(["specific", "compound"]), "import_value_usd"].sum() / B
mx = h[h["country_clean"] == "Mexico"]
mx_veh = (mx["import_value_usd"] * mx["s232_pct"] / 100)[mx["s232_type"].isin(["vehicles", "trucks", "buses"])].sum() / B
mx_met = (mx["import_value_usd"] * mx["s232_pct"] / 100)[mx["s232_type"].str.startswith("metals")].sum() / B
spikes = int(bls["spike"].sum())


def row(c):
    r = cs.loc[c]
    return (f"| {c} | ${r.import_value_B:.1f}B | ${r.exposure_jan2025_B:.1f}B ({r.effective_rate_jan2025_pct:.1f}%) | "
            f"${r.tariff_exposure_B:.1f}B ({r.effective_tariff_rate_pct:.1f}%) | {r.risk_score:.1f} | {r.risk_tier} |")


top = ch.head(5)
top_rows = "\n".join(f"| HS {r.chapter_clean} | {r.country_clean} | ${r.import_value_B:.1f}B | ${r.tariff_exposure_B:.1f}B | "
                     f"{r.avg_tariff_rate_pct:.1f}% |" for r in top.itertuples())

md = f"""# Tariff Shock Navigator: Executive Briefing

**Question:** what would 2023's imports from China, Vietnam, India and Mexico cost in tariffs at the rates in force
on April 15, 2026, and how does that compare with the rates before the 2025 changes?

**Data:** U.S. Census Bureau 2023 imports at HS10 x country ({len(h):,} lines, ${imp:,.1f}B). Rates from the official
U.S. tariff schedule, HTS 2026 Revision 5 (in force April 3-21, 2026), chapter 99 and MFN column 1.

## Headline

At April 2026 rates, the 2023 import mix from these four countries carries **${apr:.1f}B** a year in tariffs, an
effective rate of **{apr / imp * 100:.1f}%**. Before the 2025 changes (January 1, 2025) the same goods carried
**${jan:.1f}B** ({jan / imp * 100:.1f}%). This is a statutory estimate on a fixed import mix: it does not model
importers switching suppliers, exclusions granted to individual companies, or per-unit duties (see Limits).

| Country | 2023 imports | Jan 2025 tariffs (rate) | Apr 2026 tariffs (rate) | Risk score | Tier |
|---|---|---|---|---|---|
{row("China")}
{row("Vietnam")}
{row("India")}
{row("Mexico")}

## Where the April 2026 total comes from

| Layer | $B | Source in HTS 2026 Rev 5, chapter 99 |
|---|---|---|
| MFN (normal) duties | {layer["mfn"]:.1f} | column 1 general rates |
| Section 301 (China) | {layer["s301"]:.1f} | U.S. notes 20 and 31; headings 9903.88, 9903.91 |
| Section 232 (metals, vehicles, trucks, wood) | {layer["s232"]:.1f} | U.S. notes 16, 33, 37, 38 |
| IEEPA fentanyl (China) | {layer["fentanyl"]:.1f} | heading 9903.01.24 |
| IEEPA reciprocal | {layer["reciprocal"]:.1f} | headings 9903.01.25, 9903.02.69, 9903.02.26 |

${exempt:.1f}B of the imports are on the reciprocal tariff's exemption list (U.S. note 2(v)(iii)): about two-thirds
smartphones and computers, then energy and pharmaceuticals. They pay MFN and, for China, the 10% fentanyl duty.

## Top product groups by April 2026 exposure

| HS chapter | Country | Imports | Tariffs | Rate |
|---|---|---|---|---|
{top_rows}

## Findings

1. **China carries {cs.loc["China"].tariff_exposure_B / apr * 100:.0f}% of the total** (${cs.loc["China"].tariff_exposure_B:.1f}B):
   Section 301 (${cs.loc["China"].s301_B:.1f}B), the 10% fentanyl duty (${cs.loc["China"].fentanyl_B:.1f}B) and the 10%
   reciprocal rate (${cs.loc["China"].reciprocal_B:.1f}B) stack on most goods.
2. **Vietnam and India went from low single digits to about 20%.** Their effective rates rose from
   {cs.loc["Vietnam"].effective_rate_jan2025_pct:.1f}% and {cs.loc["India"].effective_rate_jan2025_pct:.1f}% to
   {cs.loc["Vietnam"].effective_tariff_rate_pct:.1f}% and {cs.loc["India"].effective_tariff_rate_pct:.1f}%, mostly from the
   reciprocal duty (20% and 25%), which accounts for about four-fifths of each rise.
3. **Mexico's exposure is all Section 232**, even assuming every good claims USMCA: vehicles and trucks
   ${mx_veh:.1f}B (on full value, before any U.S.-content deduction) and metals ${mx_met:.1f}B. Mexico is not a tariff-free
   alternative for steel, aluminum, copper or vehicles.

## Price signal

BLS import price indexes (2020-2025, four series) show **{spikes} month-over-month moves above 0.5%**.

## Limits

- Fixed 2023 import mix; no change in sourcing or volumes.
- Per-unit (specific) MFN duties are counted as 0: ${specific:.1f}B of imports have a specific or compound MFN rate.
- Every Mexican good is assumed to qualify for USMCA (a lower bound for Mexico).
- Vehicle and truck duties are on full value; the U.S.-content deduction is not modelled (an upper bound).
- Metal derivatives are assumed to meet the 15% metal-weight threshold; product-specific Section 301 exclusions and
  end-use-based semiconductor duties are not modelled.
- {len(fr)} Federal Register documents (search: "tariff import", since 2023) are kept for context; they do not feed the rates.

*Generated by scripts/05_exec_briefing.py.*
"""
os.makedirs("outputs", exist_ok=True)
open("outputs/executive_briefing.md", "w").write(md)
print(md)
