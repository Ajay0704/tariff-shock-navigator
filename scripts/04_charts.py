"""
Script: 04_charts.py
Purpose: Generate the 6 PNG charts from the processed Census, HTS and BLS data.
Charts:
  1. chart_01_tariff_exposure_heatmap.png    - April 2026 tariffs by HS chapter and country
  2. chart_02_country_exposure_bar.png       - April 2026 tariffs by country, split by duty layer
  3. chart_03_scenario_comparison.png        - January 2025 vs April 2026 tariffs by country
  4. chart_04_monthly_trends.png             - Monthly 2023 imports by country
  5. chart_05_bls_price_index.png            - BLS import price indexes, 2020-2025
  6. chart_06_risk_quadrant.png              - Imports vs April 2026 tariffs, bubble size = risk score

Charts are sized to be read at about 900px wide on a web page: an 11-inch canvas with 14-19pt text, saved at
200 dpi. Colours: a light surface matching the portfolio pages and a colourblind-checked categorical order
(validated adjacent-pair CVD and normal-vision separation); every series is also labelled directly.
"""

import os

import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.dates
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # run from the repo root
os.makedirs("charts", exist_ok=True)

# Palette
SURFACE = "#faf9f6"
INK = "#0b0b0b"
INK_2 = "#52514e"
INK_3 = "#8a8984"
GRID = "#e4e2dc"
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]  # fixed order, never cycled
COUNTRY_COLORS = {"China": SLOTS[0], "Mexico": SLOTS[1], "Vietnam": SLOTS[2], "India": SLOTS[3]}
BLUE_RAMP = ["#faf9f6", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
W = 11  # inches; every chart shares this width so text renders at the same size on the page
DPI = 200

plt.rcParams.update({
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 15,
    "text.color": INK,
    "axes.labelcolor": INK_2,
    "axes.labelsize": 15,
    "axes.edgecolor": GRID,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "xtick.labelsize": 14,
    "ytick.labelsize": 14,
    "axes.grid": False,
    "grid.color": GRID,
    "grid.linewidth": 1,
    "legend.frameon": False,
    "legend.fontsize": 14,
    "text.parse_math": False,  # dollar signs are currency, not math
})


def header(ax, title, subtitle, legend_room=False):
    """Bold title and a grey subtitle, left-aligned above the plot; leaves a row for a legend when asked."""
    top = 70 if legend_room else 44
    ax.annotate(title, (0, 1), xycoords=("figure fraction", "axes fraction"), xytext=(0, top),
                textcoords="offset points", fontsize=20, fontweight="bold", ha="left", va="bottom")
    ax.annotate(subtitle, (0, 1), xycoords=("figure fraction", "axes fraction"), xytext=(0, top - 24),
                textcoords="offset points", fontsize=14, color=INK_2, ha="left", va="bottom")


def top_legend(ax, handles, ncol):
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=ncol, borderaxespad=0.4,
              handlelength=1.1, handletextpad=0.5, columnspacing=1.6)


def clean(ax, grid_axis="y"):
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK_3)
    ax.tick_params(length=0, pad=8)
    if grid_axis:
        ax.grid(axis=grid_axis)
        ax.set_axisbelow(True)


def save(fig, name):
    path = f"charts/{name}.png"
    fig.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.35)
    plt.close(fig)
    print(f"Saved: {path} ({os.path.getsize(path):,} bytes)")


cs = pd.read_csv("data/processed/country_summary.csv").set_index("country_clean")
COUNTRIES = cs.sort_values("tariff_exposure_B", ascending=False).index.tolist()  # China, Mexico, Vietnam, India

# ----------------------------------------------------------------
# CHART 1: April 2026 tariffs by HS chapter and country
# ----------------------------------------------------------------
# Short forms of the HTS chapter titles, for the chapters that can reach the top 12
CHAPTER_NAMES = {
    "29": "Organic chemicals", "39": "Plastics", "40": "Rubber", "42": "Leather goods, handbags",
    "61": "Knit apparel", "62": "Woven apparel", "63": "Other textile articles", "64": "Footwear",
    "71": "Jewelry, precious metals", "72": "Iron and steel", "73": "Iron or steel articles",
    "76": "Aluminum", "82": "Tools, cutlery", "83": "Misc. base-metal articles",
    "84": "Machinery, computers", "85": "Electrical machinery, phones", "87": "Vehicles and parts",
    "90": "Optical, medical instruments", "94": "Furniture, lighting", "95": "Toys, sports goods",
}
chap = pd.read_csv("data/processed/chapter_summary.csv", dtype={"chapter_clean": str})
chap["chapter_clean"] = chap["chapter_clean"].str.zfill(2)
pivot = chap.pivot_table(index="chapter_clean", columns="country_clean", values="tariff_exposure_B",
                         aggfunc="sum", fill_value=0)[COUNTRIES]
pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index[:12]]
labels = [f"{c}  {CHAPTER_NAMES.get(c, 'HS chapter')}" for c in pivot.index]
vals = pivot.values

fig, ax = plt.subplots(figsize=(W, 8.4))
cmap = LinearSegmentedColormap.from_list("blue", BLUE_RAMP)
vmax = vals.max()
ax.pcolormesh(vals, cmap=cmap, vmin=0, vmax=vmax, edgecolors=SURFACE, linewidth=3)
for i in range(vals.shape[0]):
    for j in range(vals.shape[1]):
        v = vals[i, j]
        txt = "–" if v < 0.05 else f"${v:.1f}B"
        ax.text(j + 0.5, i + 0.5, txt, ha="center", va="center", fontsize=15,
                fontweight="bold" if v >= 5 else "normal",
                color="white" if v / vmax > 0.45 else (INK_3 if v < 0.05 else INK))
ax.set_xticks(np.arange(len(COUNTRIES)) + 0.5)
ax.set_xticklabels(COUNTRIES, fontsize=15, color=INK, fontweight="bold")
ax.xaxis.tick_top()
ax.set_yticks(np.arange(len(labels)) + 0.5)
ax.set_yticklabels(labels, fontsize=14, color=INK)
ax.invert_yaxis()
ax.tick_params(length=0, pad=8)
for s in ax.spines.values():
    s.set_visible(False)
ax.annotate("Where the April 2026 tariffs fall", (0, 1), xycoords=("figure fraction", "axes fraction"),
            xytext=(0, 62), textcoords="offset points", fontsize=20, fontweight="bold", ha="left", va="bottom")
ax.annotate("Tariffs a year on 2023 imports, top 12 HS chapters  ·  darker = more",
            (0, 1), xycoords=("figure fraction", "axes fraction"), xytext=(0, 38), textcoords="offset points",
            fontsize=14, color=INK_2, ha="left", va="bottom")
save(fig, "chart_01_tariff_exposure_heatmap")

# ----------------------------------------------------------------
# CHART 2: April 2026 tariffs by country, split by duty layer
# ----------------------------------------------------------------
LAYERS = [("mfn_B", "MFN (normal) duty"), ("s301_B", "Section 301"), ("s232_B", "Section 232"),
          ("fentanyl_B", "IEEPA fentanyl"), ("reciprocal_B", "IEEPA reciprocal")]
order = COUNTRIES[::-1]  # largest at the top of a horizontal chart
fig, ax = plt.subplots(figsize=(W, 5.6))
left = np.zeros(len(order))
for (col, name), color in zip(LAYERS, SLOTS):
    w = cs.loc[order, col].values
    ax.barh(order, w, left=left, color=color, height=0.62, edgecolor=SURFACE, linewidth=2)
    for k, (x0, wk) in enumerate(zip(left, w)):
        if wk >= 9:
            ax.text(x0 + wk / 2, k, f"{wk:.0f}", ha="center", va="center", fontsize=13, color=INK)
    left += w
for k, c in enumerate(order):
    ax.text(left[k] + 2.5, k, f"${cs.loc[c, 'tariff_exposure_B']:.1f}B", ha="left", va="center",
            fontsize=16, fontweight="bold")
    ax.text(left[k] + 2.5, k - 0.3, f"{cs.loc[c, 'effective_tariff_rate_pct']:.1f}% of imports", ha="left",
            va="center", fontsize=12.5, color=INK_2)
ax.set_xlim(0, left.max() * 1.22)
ax.set_xlabel("Tariffs a year ($ billions)")
ax.tick_params(axis="y", labelsize=16, labelcolor=INK)
clean(ax, "x")
header(ax, "April 2026 tariffs by country and duty",
       "Tariffs a year on 2023 imports, $ billions  ·  inside each bar: $ billions from each duty", legend_room=True)
top_legend(ax, [Patch(color=c, label=n) for (_, n), c in zip(LAYERS, SLOTS)], ncol=5)
save(fig, "chart_02_country_exposure_bar")

# ----------------------------------------------------------------
# CHART 3: January 2025 vs April 2026
# ----------------------------------------------------------------
x = np.arange(len(COUNTRIES))
bw = 0.36
JAN, APR = INK_3, SLOTS[0]
fig, ax = plt.subplots(figsize=(W, 6))
for off, col, color, name in [(-bw / 2 - 0.01, "exposure_jan2025_B", JAN, "January 1, 2025"),
                              (bw / 2 + 0.01, "tariff_exposure_B", APR, "April 15, 2026")]:
    v = cs.loc[COUNTRIES, col].values
    ax.bar(x + off, v, bw, color=color, label=name)
    for xi, vi in zip(x + off, v):
        ax.text(xi, vi + 2.5, f"${vi:.1f}B", ha="center", va="bottom", fontsize=14,
                fontweight="bold" if col == "tariff_exposure_B" else "normal",
                color=INK if col == "tariff_exposure_B" else INK_2)
ax.set_xticks(x)
ax.set_xticklabels([f"{c}\n{cs.loc[c, 'effective_rate_jan2025_pct']:.1f}% → {cs.loc[c, 'effective_tariff_rate_pct']:.1f}%"
                    for c in COUNTRIES], fontsize=15, color=INK)
ax.set_ylim(0, cs["tariff_exposure_B"].max() * 1.08)
ax.set_ylabel("Tariffs a year ($ billions)")
clean(ax, "y")
header(ax, f"Same goods, new rates: ${cs['exposure_jan2025_B'].sum():.1f}B became ${cs['tariff_exposure_B'].sum():.1f}B",
       "Tariffs on 2023 imports at January 2025 vs April 2026 rates  ·  effective rate under each country",
       legend_room=True)
top_legend(ax, [Patch(color=JAN, label="January 1, 2025"), Patch(color=APR, label="April 15, 2026")], ncol=2)
save(fig, "chart_03_scenario_comparison")

# ----------------------------------------------------------------
# CHART 4: Monthly 2023 imports by country
# ----------------------------------------------------------------
mt = pd.read_csv("data/processed/monthly_trends.csv")
fig, ax = plt.subplots(figsize=(W, 6))
for c in COUNTRIES:
    sub = mt[mt["intended_country"] == c].sort_values("month_num")
    v = sub["total_import_value"].values / 1e9
    ax.plot(sub["month_num"], v, color=COUNTRY_COLORS[c], linewidth=2.6, marker="o", markersize=6,
            markeredgecolor=SURFACE, markeredgewidth=1.5)
    ax.text(12.35, v[-1], f"{c}  ${v[-1]:.1f}B", va="center", fontsize=14, color=INK)
ax.set_xticks(range(1, 13))
ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
ax.set_xlim(0.7, 14.2)
ax.set_ylim(0, mt["total_import_value"].max() / 1e9 * 1.12)
ax.set_ylabel("Imports a month ($ billions)")
clean(ax, "y")
header(ax, "The import base: 2023, month by month",
       "U.S. imports by country, $ billions a month  ·  U.S. Census Bureau", legend_room=True)
top_legend(ax, [Line2D([], [], color=COUNTRY_COLORS[c], lw=2.6, marker="o", label=c) for c in COUNTRIES], ncol=4)
save(fig, "chart_04_monthly_trends")

# ----------------------------------------------------------------
# CHART 5: BLS import price indexes
# ----------------------------------------------------------------
bls = pd.read_csv("data/processed/bls_trends.csv", parse_dates=["date"])
SERIES = [("EIUIR", "All imports"), ("EIUIR100", "Industrial supplies"),
          ("EIUIR300", "Capital goods"), ("EIUIR400", "Consumer goods")]
months = pd.date_range(bls["date"].min(), bls["date"].max(), freq="MS")
fig, axes = plt.subplots(2, 2, figsize=(W, 7.4), sharex=True)
fig.subplots_adjust(hspace=0.55, wspace=0.18)
for ax, (sid, name), color in zip(axes.flat, SERIES, SLOTS):  # one panel per series, each on its own scale
    sub = bls[bls["series_id"] == sid].set_index("date").reindex(months)  # a missing month leaves a gap
    idx = sub["value"] / sub["value"].dropna().iloc[0] * 100  # rebased so every series starts at 100 in January 2020
    ax.axhline(100, color=INK_3, linewidth=1, linestyle=(0, (4, 3)))
    ax.plot(sub.index, idx, color=color, linewidth=2.4)
    sp = sub["spike"] == True
    ax.scatter(sub.index[sp], idx[sp], s=22, color=color, edgecolors=SURFACE, linewidths=1, zorder=3)
    last = idx.dropna()
    ax.set_title(f"{name}  ·  {last.iloc[-1]:.0f} in {last.index[-1]:%b %Y}  ·  {int(sp.sum())} dots",
                 loc="left", fontsize=15, fontweight="bold", pad=10)
    ax.set_xticks(pd.date_range("2020-01-01", "2025-01-01", freq="YS"))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    ax.tick_params(labelsize=13)
    clean(ax, "y")
header(axes[0, 0], "Import prices, 2020–2025",
       f"BLS import price indexes, rebased to January 2020 = 100 (dashed line)  ·  dots = monthly moves above 0.5% "
       f"({int(bls['spike'].sum())} in all)", legend_room=True)
save(fig, "chart_05_bls_price_index")

# ----------------------------------------------------------------
# CHART 6: Imports vs April 2026 tariffs, bubble size = risk score
# ----------------------------------------------------------------
LABEL_AT = {"China": (-46, 0, "right"), "Mexico": (-26, 58, "right"),
            "Vietnam": (34, 40, "left"), "India": (96, -12, "left")}
fig, ax = plt.subplots(figsize=(W, 7))
for c in COUNTRIES:
    r = cs.loc[c]
    ax.scatter(r.import_value_B, r.tariff_exposure_B, s=r.risk_score * 650, color=COUNTRY_COLORS[c], alpha=0.9,
               edgecolors=SURFACE, linewidths=2, zorder=3)
    dx, dy, ha = LABEL_AT[c]
    ax.annotate(f"{c}", (r.import_value_B, r.tariff_exposure_B), xytext=(dx, dy + 9), textcoords="offset points",
                ha=ha, va="center", fontsize=16, fontweight="bold")
    ax.annotate(f"${r.tariff_exposure_B:.1f}B tariffs  ·  risk {r.risk_score:.1f} ({r.risk_tier})",
                (r.import_value_B, r.tariff_exposure_B), xytext=(dx, dy - 10), textcoords="offset points",
                ha=ha, va="center", fontsize=13, color=INK_2)
ax.set_xlim(0, cs["import_value_B"].max() * 1.12)
ax.set_ylim(0, cs["tariff_exposure_B"].max() * 1.25)
ax.set_xlabel("2023 imports ($ billions)")
ax.set_ylabel("April 2026 tariffs a year ($ billions)")
clean(ax, "both")
ax.spines["left"].set_visible(True)
ax.spines["left"].set_color(INK_3)
header(ax, "Mexico ships the most; China pays the most",
       "Bubble size = risk score (0–10): half the April 2026 rate, half the rise since January 2025")
save(fig, "chart_06_risk_quadrant")

print("\n=== DONE: 6 charts in charts/ ===")
