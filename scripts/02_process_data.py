"""
Script: 02_process_data.py
Purpose: Give every 2023 import line the tariff rate that applied to it on April 15, 2026, built layer by
         layer from the official tariff schedule, and compare it with the rate before the 2025 changes
         (January 1, 2025). Also processes monthly imports and BLS import prices.
Inputs:  data/raw/census_hs10_imports.csv        (2023 imports, HS10 x country, Census API)
         data/raw/census_monthly_hs4.csv         (2023 monthly imports, HS4 x country)
         data/raw/bls_import_prices.csv          (BLS import price indexes 2020-2025)
         data/raw/hts/lists_rev5.json            (duty layers from HTS 2026 Rev 5 ch. 99, see 00_fetch_hts.py)
         data/raw/hts/mfn_hs8.json               (MFN column 1 general rates per HS8)
Outputs: data/processed/hs10_with_risk.csv       (42,327 rows, one per product line x country, with each layer)
         data/processed/scenario_results.csv     (2 rows per line: jan2025, apr2026)
         data/processed/monthly_trends.csv, bls_trends.csv, country_summary.csv, chapter_summary.csv

Rate stack on April 15, 2026 (HTS 2026 Rev 5):
  MFN column 1 general (ad valorem part)                      all countries; Mexico 0 (USMCA claimed)
  + Section 301 (China): lists 1-3 +25%, list 4A +7.5%; the 2024 four-year-review rates replace the list rate
  + Section 232: vehicles/parts/trucks/buses (notes 33, 38), else metals (note 16), wood (note 37)
  + IEEPA fentanyl: China +10% (9903.01.24); Mexico +25% (9903.01.01) only on non-USMCA goods, so 0 here
  + IEEPA reciprocal: China +10% (9903.01.25), Vietnam +20% (9903.02.69), India +25% (9903.02.26), Mexico 0;
    not on note 2(v)(iii) exempt products, nor on goods paying section 232 metals/vehicles/trucks duties
Before (January 1, 2025): MFN + Section 301 (incl. 2024 increases in force by then) + section 232 steel 25% and
  aluminum 10% (Proclamations 9705 and 9704, 83 FR 11625 / 11619) for all but Mexico (Procs 9893/9894, 2019).
Simplifications (stated in README): specific (per-kg) MFN duties counted as 0; every Mexican good assumed to
  qualify for and claim USMCA (a lower bound for Mexico); vehicle/truck duties on full value (no U.S.-content deduction); metal derivatives assumed
  to meet the 15% metal-weight threshold; product-specific 301 exclusions and semiconductor duties
  (end-use based) not modelled; chapter 98/99 lines duty-free.
"""

import json
import os
import re

import numpy as np
import pandas as pd

print("=" * 60)
print("PHASE 2: DATA PROCESSING")
print("=" * 60)

H = json.load(open("data/raw/hts/lists_rev5.json"))
M = json.load(open("data/raw/hts/mfn_hs8.json"))
LAYERS = H["layers"]


def prefix_set(key):
    return set(LAYERS[key]["codes"])


def hit(code, codes):
    return any(code[:n] in codes for n in (4, 6, 8, 10))


# ----------------------------------------------------------------
# STEP 1: MFN rates
# ----------------------------------------------------------------
def parse_mfn(text):
    """(ad valorem %, kind). Specific per-unit duties have no ad valorem value here, so count as 0."""
    t = (text or "").strip()
    if not t:
        return 0.0, "none"
    if t.lower().startswith("free"):
        return 0.0, "free"
    m = re.fullmatch(r"(\d+(?:\.\d+)?)%", t)
    if m:
        return float(m.group(1)), "ad_valorem"
    pct = re.findall(r"(\d+(?:\.\d+)?)%", t)
    return (float(pct[0]) if pct else 0.0), ("compound" if pct else "specific")


hs10 = pd.read_csv("data/raw/census_hs10_imports.csv", dtype={"I_COMMODITY": str})
hs10["country_clean"] = hs10["intended_country"].str.strip()
hs10["chapter_clean"] = hs10["I_COMMODITY"].str[:2]
hs10["import_value_usd"] = pd.to_numeric(hs10["GEN_VAL_YR"], errors="coerce").fillna(0.0)
hs10["hs8"] = hs10["I_COMMODITY"].str[:8]
mfn = hs10["hs8"].map(lambda c: parse_mfn(M["general"].get(c)))
hs10["mfn_pct"] = [m[0] for m in mfn]
hs10["mfn_kind"] = [m[1] for m in mfn]
# Assumption: every Mexican good qualifies for and claims USMCA. Census data has no claim flag, so this is the
# lower bound for Mexico (non-qualifying goods would pay MFN plus the 25% fentanyl duty).
hs10["usmca_rate"] = hs10["country_clean"] == "Mexico"
hs10.loc[hs10["usmca_rate"], "mfn_pct"] = 0.0
print(f"Loaded {len(hs10):,} lines; MFN kinds: {hs10['mfn_kind'].value_counts().to_dict()}")

# ----------------------------------------------------------------
# STEP 2: classify each line against the chapter 99 lists
# ----------------------------------------------------------------
S301 = [("s301_list1", 25), ("s301_list2", 25), ("s301_list3", 25), ("s301_list3b", 25), ("s301_list4a", 7.5)]
S301_4YR = {"s301_4yr_b": (25, "2024-09-27"), "s301_4yr_c": (50, "2024-09-27"), "s301_4yr_d": (100, "2024-09-27"),
            "s301_4yr_f": (50, "2025-01-01"), "s301_4yr_g": (25, "2026-01-01"), "s301_4yr_h": (50, "2026-01-01"),
            "s301_4yr_i": (100, "2026-01-01"), "s301_4yr_j": (25, "2025-01-01")}
sets = {k: prefix_set(k) for k in LAYERS}


def vehicle_scope(code):
    """Note 33(g)/(h): the parts duty applies only to parts of passenger vehicles and light trucks. Broad 4/6-digit
    entries outside chapter 87 are counted only when their HTS text names vehicles."""
    for n in (8, 10):
        if code[:n] in sets["a232_parts"]:
            return True
    for n in (4, 6):
        if code[:n] in sets["a232_parts"]:
            if code[:2] == "87":
                return True
            d = (M["desc"].get(code[:n], "") + " " + M["desc"].get(code[:4], "")).lower()
            return "vehicle" in d
    return False


def classify(code):
    s301 = max([r for k, r in S301 if hit(code, sets[k])], default=0.0)
    four = [(r, d) for k, (r, d) in S301_4YR.items() if hit(code, sets[k])]
    s301_apr = max([s301] + [r for r, d in four])
    s301_jan = max([s301] + [r for r, d in four if d <= "2025-01-01"])
    if hit(code, sets["a232_vehicles"]):
        k232 = ("vehicles", 25.0)
    elif hit(code, sets["t232_trucks"]):
        k232 = ("trucks", 25.0)
    elif hit(code, sets["t232_buses"]):
        k232 = ("buses", 10.0)
    elif hit(code, sets["t232_parts"]):
        k232 = ("truck_parts", 25.0)
    elif vehicle_scope(code):
        k232 = ("auto_parts", 25.0)
    elif any(hit(code, sets[f"m232_c_{x}"]) for x in ("i", "ii", "iii", "iv", "v")):
        k232 = ("metals_50", 50.0)
    elif any(hit(code, sets[f"m232_c_{x}"]) for x in ("vi", "vii", "viii")):
        k232 = ("metals_25", 25.0)
    elif any(hit(code, sets[f"m232_c_{x}"]) for x in ("ix", "x")):
        k232 = ("metals_floor15", 15.0)
    elif hit(code, sets["w232_lumber"]):
        k232 = ("lumber", 10.0)
    elif hit(code, sets["w232_furniture"]) or hit(code, sets["w232_cabinets"]):
        k232 = ("furniture", 25.0)
    else:
        k232 = ("none", 0.0)
    steel18 = hit(code, sets["m232_c_iii"])
    alu18 = hit(code, sets["m232_c_i"])
    exempt = hit(code, sets["recip_exempt_a"]) or hit(code, sets["recip_exempt_b"])
    return s301_jan, s301_apr, k232[0], k232[1], steel18, alu18, exempt


codes = hs10["I_COMMODITY"].unique()
cls = pd.DataFrame([classify(c) for c in codes], index=codes,
                   columns=["s301_jan", "s301_apr", "s232_type", "s232_rate", "steel_2018", "alu_2018", "recip_exempt"])
hs10 = hs10.join(cls, on="I_COMMODITY")

# ----------------------------------------------------------------
# STEP 3: stack the layers
# ----------------------------------------------------------------
cty = hs10["country_clean"]
china, mexico = cty == "China", cty == "Mexico"
vehicle_types = hs10["s232_type"].isin(["vehicles", "trucks", "buses", "truck_parts", "auto_parts"])
metal_types = hs10["s232_type"].str.startswith("metals")

hs10["s301_pct"] = np.where(china, hs10["s301_apr"], 0.0)
s232 = hs10["s232_rate"].copy()
s232[hs10["s232_type"] == "metals_floor15"] = (15.0 - hs10["mfn_pct"]).clip(lower=0)  # total raised to 15%
# USMCA-qualifying auto parts and truck parts pay no 232 duty (notes 33(h)(i), 38(k)); USMCA lines assumed qualifying
usmca_parts = hs10["usmca_rate"] & hs10["s232_type"].isin(["auto_parts", "truck_parts"])
s232[usmca_parts] = 0.0
hs10["s232_pct"] = s232
hs10["fentanyl_pct"] = np.select([china, mexico & ~hs10["usmca_rate"] & ~vehicle_types], [10.0, 25.0], 0.0)
recip_rate = cty.map({"China": 10.0, "Vietnam": 20.0, "India": 25.0, "Mexico": 0.0}).fillna(0.0)
recip_off = hs10["recip_exempt"] | vehicle_types | metal_types
hs10["reciprocal_pct"] = np.where(recip_off, 0.0, recip_rate)
hs10.loc[hs10["chapter_clean"].isin(["98", "99"]), ["mfn_pct", "s301_pct", "s232_pct", "fentanyl_pct",
                                                    "reciprocal_pct"]] = 0.0
hs10["tariff_rate_pct"] = hs10[["mfn_pct", "s301_pct", "s232_pct", "fentanyl_pct", "reciprocal_pct"]].sum(axis=1)

# January 1, 2025: MFN + section 301 in force then + 2018 steel/aluminum duties (not Mexico)
jan232 = np.select([hs10["steel_2018"] & ~mexico, hs10["alu_2018"] & ~mexico], [25.0, 10.0], 0.0)
hs10["rate_jan2025_pct"] = hs10["mfn_pct"] + np.where(china, hs10["s301_jan"], 0.0) + jan232
hs10.loc[hs10["chapter_clean"].isin(["98", "99"]), "rate_jan2025_pct"] = 0.0

hs10["tariff_exposure_usd"] = (hs10["import_value_usd"] * hs10["tariff_rate_pct"] / 100).round(2)
hs10["exposure_jan2025_usd"] = (hs10["import_value_usd"] * hs10["rate_jan2025_pct"] / 100).round(2)

# ----------------------------------------------------------------
# STEP 4: risk score, from the data (design choice: equal weight on level and on change)
#   level  = April 2026 rate, capped at 50%      -> 0-5 points
#   change = rise since January 2025, capped at 50 percentage points -> 0-5 points
# ----------------------------------------------------------------
level = (hs10["tariff_rate_pct"] / 50).clip(upper=1) * 5
change = ((hs10["tariff_rate_pct"] - hs10["rate_jan2025_pct"]).clip(lower=0) / 50).clip(upper=1) * 5
hs10["composite_risk"] = (level + change).round(3)
TIERS = [(7.5, "Critical"), (5.0, "High"), (2.5, "Medium"), (0.0, "Low")]


def tier(score):
    return next(name for cut, name in TIERS if score >= cut)


wscore = hs10.groupby("country_clean").apply(
    lambda d: np.average(d["composite_risk"], weights=d["import_value_usd"]), include_groups=False)
hs10["risk_score"] = hs10["country_clean"].map(wscore).round(2)
hs10["risk_tier"] = hs10["risk_score"].map(tier)
hs10["line_risk_tier"] = hs10["composite_risk"].map(tier)

print(f"Total exposure Apr 2026: ${hs10['tariff_exposure_usd'].sum()/1e9:.2f}B   "
      f"Jan 2025: ${hs10['exposure_jan2025_usd'].sum()/1e9:.2f}B")
keep = ["I_COMMODITY", "I_COMMODITY_LDESC", "CTY_NAME", "intended_country", "country_clean", "chapter_clean", "hs8",
        "import_value_usd", "mfn_pct", "mfn_kind", "usmca_rate", "s301_pct", "s232_type", "s232_pct", "fentanyl_pct",
        "reciprocal_pct", "recip_exempt", "tariff_rate_pct", "tariff_exposure_usd", "rate_jan2025_pct",
        "exposure_jan2025_usd", "composite_risk", "line_risk_tier", "risk_score", "risk_tier"]
os.makedirs("data/processed", exist_ok=True)
hs10[keep].to_csv("data/processed/hs10_with_risk.csv", index=False)
print(f"Saved data/processed/hs10_with_risk.csv: {len(hs10):,} rows")

# ----------------------------------------------------------------
# STEP 5: before/after "scenarios" (both are real, dated rate regimes)
# ----------------------------------------------------------------
sc = []
for key, label, rate, exp in [("jan2025", "January 1, 2025 (before the 2025 changes)", "rate_jan2025_pct",
                               "exposure_jan2025_usd"),
                              ("apr2026", "April 15, 2026 (HTS 2026 Rev 5)", "tariff_rate_pct", "tariff_exposure_usd")]:
    d = hs10[["I_COMMODITY", "country_clean", "chapter_clean", "import_value_usd"]].copy()
    d["scenario"], d["scenario_label"] = key, label
    d["adjusted_tariff_rate_pct"], d["adjusted_tariff_exposure_usd"] = hs10[rate], hs10[exp]
    sc.append(d)
pd.concat(sc).to_csv("data/processed/scenario_results.csv", index=False)
print("Saved data/processed/scenario_results.csv")

# ----------------------------------------------------------------
# STEP 6: monthly imports
# ----------------------------------------------------------------
monthly = pd.read_csv("data/raw/census_monthly_hs4.csv", dtype={"I_COMMODITY": str})
monthly["import_value_usd"] = pd.to_numeric(monthly["GEN_VAL_MO"], errors="coerce").fillna(0.0)
monthly_agg = (monthly.groupby(["year", "month", "intended_country"], as_index=False)
               .agg(total_import_value=("import_value_usd", "sum"), record_count=("I_COMMODITY", "count")))
monthly_agg["year_month"] = monthly_agg["year"].astype(str) + "-" + monthly_agg["month"].astype(int).astype(str).str.zfill(2)
monthly_agg["year_num"], monthly_agg["month_num"] = monthly_agg["year"].astype(int), monthly_agg["month"].astype(int)
monthly_agg.sort_values(["year_month", "intended_country"]).to_csv("data/processed/monthly_trends.csv", index=False)
print("Saved data/processed/monthly_trends.csv")

# ----------------------------------------------------------------
# STEP 7: BLS import prices. BLS returns months newest-first with period codes M01-M12 (M13 = annual average).
# The month number must come from the period code, not the month name.
# ----------------------------------------------------------------
bls = pd.read_csv("data/raw/bls_import_prices.csv")
bls = bls[bls["period"].str.match(r"M(0[1-9]|1[0-2])$")].copy()
bls["month_num"] = bls["period"].str[1:].astype(int)
bls["year_num"] = bls["year"].astype(int)
bls["value"] = pd.to_numeric(bls["value"], errors="coerce")
bls = bls.sort_values(["series_id", "year_num", "month_num"]).reset_index(drop=True)
bls["date"] = pd.to_datetime(dict(year=bls["year_num"], month=bls["month_num"], day=1))
bls["prev_value"] = bls.groupby("series_id")["value"].shift(1)
bls["prev_date"] = bls.groupby("series_id")["date"].shift(1)
gap = (bls["date"].dt.year - bls["prev_date"].dt.year) * 12 + bls["date"].dt.month - bls["prev_date"].dt.month
bls["mom_change_pct"] = np.where(gap == 1, (bls["value"] / bls["prev_value"] - 1) * 100, np.nan).round(4)
bls["spike"] = bls["mom_change_pct"].abs() > 0.5
bls["prev_year_value"] = bls.groupby(["series_id", "month_num"])["value"].shift(1)
bls["yoy_change_pct"] = ((bls["value"] / bls["prev_year_value"] - 1) * 100).round(4)
bls["year_month"] = bls["date"].dt.strftime("%Y-%m")
bls.drop(columns=["prev_date"]).to_csv("data/processed/bls_trends.csv", index=False)
missing = 12 * 6 - bls.groupby("series_id").size()
print(f"Saved data/processed/bls_trends.csv: {len(bls)} rows, {int(bls['spike'].sum())} spikes "
      f"(|MoM| > 0.5%); months missing per series: {missing.to_dict()}")

# ----------------------------------------------------------------
# STEP 8: country and chapter summaries
# ----------------------------------------------------------------
cs = (hs10.groupby("country_clean", as_index=False)
      .agg(total_import_value_usd=("import_value_usd", "sum"), total_tariff_exposure_usd=("tariff_exposure_usd", "sum"),
           exposure_jan2025_usd=("exposure_jan2025_usd", "sum"), product_count=("I_COMMODITY", "nunique"),
           risk_score=("risk_score", "first"), risk_tier=("risk_tier", "first")))
cs["effective_tariff_rate_pct"] = (cs["total_tariff_exposure_usd"] / cs["total_import_value_usd"] * 100).round(2)
cs["effective_rate_jan2025_pct"] = (cs["exposure_jan2025_usd"] / cs["total_import_value_usd"] * 100).round(2)
cs["import_value_B"] = (cs["total_import_value_usd"] / 1e9).round(3)
cs["tariff_exposure_B"] = (cs["total_tariff_exposure_usd"] / 1e9).round(3)
cs["exposure_jan2025_B"] = (cs["exposure_jan2025_usd"] / 1e9).round(3)
for layer in ["mfn_pct", "s301_pct", "s232_pct", "fentanyl_pct", "reciprocal_pct"]:
    cs[layer.replace("_pct", "_B")] = cs["country_clean"].map(
        hs10.assign(x=hs10["import_value_usd"] * hs10[layer] / 100).groupby("country_clean")["x"].sum() / 1e9).round(3)
cs = cs.sort_values("total_import_value_usd", ascending=False)
cs.to_csv("data/processed/country_summary.csv", index=False)
print(cs[["country_clean", "import_value_B", "exposure_jan2025_B", "tariff_exposure_B", "effective_tariff_rate_pct",
          "risk_score", "risk_tier"]].to_string(index=False))

ch = (hs10.groupby(["chapter_clean", "country_clean"], as_index=False)
      .agg(total_import_value_usd=("import_value_usd", "sum"), total_tariff_exposure_usd=("tariff_exposure_usd", "sum"),
           exposure_jan2025_usd=("exposure_jan2025_usd", "sum"), product_count=("I_COMMODITY", "nunique")))
ch["avg_tariff_rate_pct"] = (ch["total_tariff_exposure_usd"] / ch["total_import_value_usd"] * 100).round(2)
ch["import_value_B"] = (ch["total_import_value_usd"] / 1e9).round(4)
ch["tariff_exposure_B"] = (ch["total_tariff_exposure_usd"] / 1e9).round(4)
ch = ch.sort_values("total_tariff_exposure_usd", ascending=False).reset_index(drop=True)
ch.to_csv("data/processed/chapter_summary.csv", index=False)
print("\nTop 5 chapter-country pairs by April 2026 exposure:")
print(ch.head(5)[["chapter_clean", "country_clean", "import_value_B", "tariff_exposure_B", "avg_tariff_rate_pct"]]
      .to_string(index=False))
print("\n=== DONE ===")
