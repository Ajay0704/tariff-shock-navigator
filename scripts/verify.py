"""
Script: verify.py
Purpose: Re-check the processed outputs: totals reconcile across files, and the rate stack for a set of known
         products matches what the HTS 2026 Rev 5 notes say. Exits non-zero on any failure.
"""

import os
import sys

import pandas as pd

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # run from the repo root
h = pd.read_csv("data/processed/hs10_with_risk.csv", dtype={"I_COMMODITY": str, "chapter_clean": str})
sc = pd.read_csv("data/processed/scenario_results.csv")
cs = pd.read_csv("data/processed/country_summary.csv")
ch = pd.read_csv("data/processed/chapter_summary.csv")
bls = pd.read_csv("data/processed/bls_trends.csv")
fails = []


def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if not ok:
        fails.append(name)


B = 1e9
apr = h["tariff_exposure_usd"].sum()
check("42,327 lines, no duplicate product-country rows",
      len(h) == 42327 and not h.duplicated(["I_COMMODITY", "country_clean"]).any())
check("April 2026 total equal in lines, scenario, country and chapter files",
      max(abs(apr - x) for x in [sc[sc.scenario == "apr2026"]["adjusted_tariff_exposure_usd"].sum(),
                                 cs["total_tariff_exposure_usd"].sum(), ch["total_tariff_exposure_usd"].sum()]) < 1)
check("January 2025 total equal in lines and scenario file",
      abs(h["exposure_jan2025_usd"].sum() - sc[sc.scenario == "jan2025"]["adjusted_tariff_exposure_usd"].sum()) < 1)
layers = h[["mfn_pct", "s301_pct", "s232_pct", "fentanyl_pct", "reciprocal_pct"]].sum(axis=1)
check("every line's rate is the sum of its layers", (layers - h["tariff_rate_pct"]).abs().max() < 1e-9)
check("non-China lines carry no Section 301", (h.loc[h.country_clean != "China", "s301_pct"] == 0).all())
check("reciprocal-exempt lines pay no reciprocal duty", (h.loc[h.recip_exempt, "reciprocal_pct"] == 0).all())
check("metals and vehicle/truck lines pay no reciprocal duty",
      (h.loc[h.s232_type.str.startswith("metals") | h.s232_type.isin(
          ["vehicles", "trucks", "buses", "truck_parts", "auto_parts"]), "reciprocal_pct"] == 0).all())
check("risk scores within 0-10", h["composite_risk"].between(0, 10).all())

# Known products: expected April 2026 rate from the notes (layer by layer)
known = [
    ("China", "8517130000", 10.0, "smartphones: free MFN, no 301 list (4B suspended), 10% fentanyl, reciprocal-exempt"),
    ("China", "8471300100", 10.0, "laptops: free, 10% fentanyl, reciprocal-exempt, not an auto part"),
    ("China", "9503000073", 20.0, "toys: free, 10% fentanyl + 10% reciprocal"),
    ("China", "8703800060", 137.5, "EVs: 2.5% MFN + 100% 301 (9903.91.03) + 25% 232 vehicles + 10% fentanyl"),
    ("China", "9403509045", 45.0, "wooden beds: free + 25% list 3 + 10% fentanyl + 10% reciprocal"),
    ("Vietnam", "8517130000", 0.0, "smartphones: free, reciprocal-exempt"),
    ("India", "7113195090", 30.5, "gold jewelry: 5.5% MFN + 25% reciprocal"),
    ("Mexico", "8703230140", 25.0, "cars: USMCA 0 + 25% 232 vehicles"),
    ("Mexico", "8471500150", 0.0, "computers: USMCA, no 232, no reciprocal"),
]
for cty, code, rate, why in known:
    r = h[(h.country_clean == cty) & (h.I_COMMODITY == code)]
    check(f"{cty} {code} = {rate}% ({why})", len(r) == 1 and abs(r["tariff_rate_pct"].iloc[0] - rate) < 1e-9)

# BLS: months in true order, spike count
ordered = bls.groupby("series_id")["date"].apply(lambda d: pd.to_datetime(d).is_monotonic_increasing).all()
check("BLS months in date order within each series", bool(ordered))
check("BLS spike count is 114", int(bls["spike"].sum()) == 114)

print(f"\nApril 2026 ${apr / B:.2f}B, January 2025 ${h['exposure_jan2025_usd'].sum() / B:.2f}B")
sys.exit(1 if fails else 0)
