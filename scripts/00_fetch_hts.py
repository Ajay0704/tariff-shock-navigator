"""
Script: 00_fetch_hts.py
Purpose: Download the official U.S. tariff schedule (USITC Harmonized Tariff Schedule) as it stood in
         April 2026 and extract every list that sets a duty layer, so each product line can be given a
         rate with a citation instead of a hand-typed number.
Source:  HTS 2026 Revision 5, in force April 3-21, 2026 (USITC release list: hts.usitc.gov/reststop/releaseList).
         Chapter 99 PDF:  https://hts.usitc.gov/reststop/file?release=2026HTSRev5&filename=Chapter%2099
         MFN rates (col 1 general): https://hts.usitc.gov/reststop/exportList (chapters 01-97)
Outputs: data/raw/hts/ch99_rev5.txt   - text of chapter 99 (pdftotext -layout), the source of every list below
         data/raw/hts/lists_rev5.json - product lists per duty layer, with the U.S. note each came from
         data/raw/hts/mfn_hs8.json    - MFN general and special rate text per 8-digit subheading
Needs:   pdftotext (poppler) on PATH. The PDF itself is not committed (13.7 MB); the text is.
"""

import json
import os
import re
import subprocess
import time

import requests

OUT = "data/raw/hts"
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0"}
RELEASE = "2026HTSRev5"

# ----------------------------------------------------------------
# STEP 1: download chapter 99 (Rev 5) and the MFN rates
# ----------------------------------------------------------------
pdf = f"{OUT}/ch99_rev5.pdf"
txt = f"{OUT}/ch99_rev5.txt"
if not os.path.exists(txt):
    url = f"https://hts.usitc.gov/reststop/file?release={RELEASE}&filename=Chapter%2099"
    r = requests.get(url, headers=UA, timeout=300)
    r.raise_for_status()
    open(pdf, "wb").write(r.content)
    subprocess.run(["pdftotext", "-layout", pdf, txt], check=True)
print(f"Chapter 99 text: {os.path.getsize(txt):,} bytes")
assert "Revision 5 (2026)" in open(txt).read(2000), "chapter 99 text is not Revision 5"

mfn_path = f"{OUT}/mfn_hs8.json"
if not os.path.exists(mfn_path):
    rows = []
    for lo, hi in [("0101", "2499"), ("2500", "4999"), ("5000", "7299"), ("7300", "8499"), ("8500", "9799")]:
        r = requests.get("https://hts.usitc.gov/reststop/exportList",
                         params={"from": lo, "to": hi, "format": "JSON", "styles": "false"}, headers=UA, timeout=300)
        r.raise_for_status()
        rows += r.json()
        time.sleep(1)
    general, special, desc = {}, {}, {}
    for row in rows:
        code = row["htsno"].replace(".", "")
        g = (row.get("general") or "").strip()
        if len(code) >= 8 and g:                       # rates sit on 8- or 10-digit lines
            general.setdefault(code[:8], g)
            special.setdefault(code[:8], (row.get("special") or "").strip())
        if len(code) in (4, 6):                        # heading / subheading text, used to read list scope
            desc[code] = (row.get("description") or "").strip()
    json.dump({"source": "hts.usitc.gov exportList (current release; MFN column 1 rarely changes)",
               "general": general, "special": special, "desc": desc}, open(mfn_path, "w"))
print(f"MFN rates: {len(json.load(open(mfn_path))['general']):,} subheadings")

# ----------------------------------------------------------------
# STEP 2: extract the product lists from the chapter 99 U.S. notes
# ----------------------------------------------------------------
LINES = open(txt).read().replace("\f", "\n").split("\n")
HDR = re.compile(r"Harmonized Tariff Schedule of the United States Revision 5 \(2026\)|Annotated for Statistical "
                 r"Reporting Purposes|^\s*XXII\s*$|^\s*99 - [IVX]+ - \d+\s*$|^\s*U\.S\. Notes \(con\.\)\s*$")
CODE = re.compile(r"(?<![\d.])(\d{4}(?:\.\d{2}\.\d{4}|\.\d{2}\.\d{2}\.\d{2}|(?:\.\d{2}){1,2})?)(?![\d.])")


def find(pattern, start=0):
    for i in range(start, len(LINES)):
        if re.search(pattern, LINES[i]):
            return i
    raise ValueError(f"not found: {pattern}")


def block(note, label, nxt, label_re=None):
    a = find(note)
    s = find(label_re or rf"^ {{0,20}}\({label}\) ", a)
    e = find(rf"^ {{0,20}}\({nxt}\) ", s + 1)
    return [l for l in LINES[s:e] if not HDR.search(l)]


def flat(lines):
    return re.sub(r"\s+", " ", " ".join(l.strip() for l in lines))


def codes(lines):
    """Codes printed in list rows (rows made up mostly of tariff numbers), dots removed."""
    out = set()
    for l in lines:
        s = l.strip()
        toks = CODE.findall(s)
        if toks and sum(len(t) for t in toks) >= 0.55 * len(s.replace(" ", "")):
            out.update(t.replace(".", "") for t in toks)
    return sorted(out)


N2V, N16, N20, N31 = r"^ *\(v\) \(i\) +Except as provided in headings 9903\.01\.26", r"^ {0,4}16\. *\(a\)", \
    r"^20\. *\(a\)", r"^31\. *\(a\)"
N33, N37, N38 = r"^33\. *\(a\)", r"^37\.\s*$", r"^38\.\s*$"

layers = {}


def add(key, rate, note, heading, items, kind="additional"):
    layers[key] = {"rate_pct": rate, "kind": kind, "source": f"HTS 2026 Rev 5, ch. 99 {note}; heading {heading}",
                   "codes": items}


# Section 301 (China only). Lists 1-4A, and the 2024 four-year-review increases ("Increase rate to X",
# USTR, 89 FR 76581), which set the product's total section 301 rate.
add("s301_list1", 25, "U.S. note 20(b)", "9903.88.01", codes(block(N20, "b", "c")))
add("s301_list2", 25, "U.S. note 20(d)", "9903.88.02", codes(block(N20, "d", "e")))
add("s301_list3", 25, "U.S. note 20(f)", "9903.88.03", codes(block(N20, "f", "g")))
add("s301_list3b", 25, "U.S. note 20(g)", "9903.88.04", codes(block(N20, "g", "h")))
add("s301_list4a", 7.5, "U.S. note 20(s)", "9903.88.15", codes(block(N20, "s", "t")))
add("s301_4yr_b", 25, "U.S. note 31(b)", "9903.91.01", codes(block(N31, "b", "c")), "s301_total")
add("s301_4yr_c", 50, "U.S. note 31(c)", "9903.91.02", codes(block(N31, "c", "d")), "s301_total")
add("s301_4yr_d", 100, "U.S. note 31(d)", "9903.91.03", codes(block(N31, "d", "e")), "s301_total")
add("s301_4yr_f", 50, "U.S. note 31(f)(i)", "9903.91.05",
    codes(block(N31, "i", "ii", label_re=r"^ {0,20}\(i\) +Heading 9903\.91\.05")), "s301_total")
add("s301_4yr_g", 25, "U.S. note 31(g)", "9903.91.06", codes(block(N31, "g", "h")), "s301_total")
add("s301_4yr_h", 50, "U.S. note 31(h)", "9903.91.07",
    sorted({x.replace(".", "") for x in re.findall(r"\d{4}\.\d{2}\.\d{4}", flat(block(N31, "h", "i")))}), "s301_total")
add("s301_4yr_i", 100, "U.S. note 31(i)", "9903.91.08", ["40151210"], "s301_total")
add("s301_4yr_j", 25, "U.S. note 31(j)", "9903.91.11",
    codes(block(N31, "j", "i", label_re=r"^ {0,20}\(j\) +Heading 9903\.91\.11")), "s301_total")

# Reciprocal (IEEPA) product exemptions: note 2(v)(iii)(a) (heading 9903.01.32) and (b) (heading 9903.02.78)
a = find(r"^ *\(a\) +As provided for in heading 9903\.01\.32", find(N2V))
b = find(r"^ *\(b\) +As provided in heading 9903\.02\.78", a)
c = find(r"^ *\(iv\) +As provided in 9903\.01\.26", b)
add("recip_exempt_a", 0, "U.S. note 2(v)(iii)(a)", "9903.01.32", codes([l for l in LINES[a:b] if not HDR.search(l)]),
    "exempt")
add("recip_exempt_b", 0, "U.S. note 2(v)(iii)(b)", "9903.02.78",
    sorted({x.replace(".", "") for x in re.findall(r"classifiable in (?:sub)?headings? (\d{4}(?:\.\d{2}){0,3})",
                                                   flat(LINES[b:c]))}), "exempt")

# Section 232 metals (note 16(c)): (i)-(v) +50% (9903.82.02); (vi)-(viii) +25% (9903.82.09);
# (ix)-(x) raised to a 15% total (9903.82.10, note 16(f)).
for lab, nxt, rate, head, kind in [("i", "ii", 50, "9903.82.02", "m232"), ("ii", "iii", 50, "9903.82.02", "m232"),
                                   ("iii", "iv", 50, "9903.82.02", "m232"), ("iv", "v", 50, "9903.82.02", "m232"),
                                   ("v", "vi", 50, "9903.82.02", "m232"), ("vi", "vii", 25, "9903.82.09", "m232"),
                                   ("vii", "viii", 25, "9903.82.09", "m232"), ("viii", "ix", 25, "9903.82.09", "m232"),
                                   ("ix", "x", 15, "9903.82.10", "m232_floor"), ("x", "d", 15, "9903.82.10", "m232_floor")]:
    add(f"m232_c_{lab}", rate, f"U.S. note 16(c)({lab})", head, codes(block(N16, lab, nxt)), kind)

# Section 232 vehicles and parts (note 33), medium/heavy trucks, buses and parts (note 38), wood (note 37)
add("a232_vehicles", 25, "U.S. note 33(b)", "9903.94.01", codes(block(N33, "b", "c")), "a232")
add("a232_parts", 25, "U.S. note 33(g)", "9903.94.05", codes(block(N33, "g", "h")), "a232")
add("t232_trucks", 25, "U.S. note 38(b)", "9903.74.01", codes(block(N38, "b", "c")), "a232")
add("t232_buses", 10, "U.S. note 38(c)", "9903.74.02", codes(block(N38, "c", "d")), "a232")
add("t232_parts", 25, "U.S. note 38(i)", "9903.74.08", codes(block(N38, "i", "j")), "a232")
add("w232_lumber", 10, "U.S. note 37(b)", "9903.76.01", codes(block(N37, "b", "c")), "w232")
add("w232_furniture", 25, "U.S. note 37(d)", "9903.76.02", codes(block(N37, "d", "e")), "w232")
add("w232_cabinets", 25, "U.S. note 37(f)", "9903.76.03", codes(block(N37, "f", "g")), "w232")

# Country-wide layers in force on April 15, 2026 (headings read from the same chapter 99 text)
country = {
    "China": {"fentanyl": (10, "9903.01.24, U.S. note 2(u), from Nov 10, 2025"),
              "reciprocal": (10, "9903.01.25 (country rate 9903.01.63 suspended)")},
    "Vietnam": {"fentanyl": (0, "none"), "reciprocal": (20, "9903.02.69, from Aug 7, 2025")},
    "India": {"fentanyl": (0, "none"), "reciprocal": (25, "9903.02.26, from Aug 7, 2025; Russian-oil duty "
                                                      "9903.01.84 terminated Feb 7, 2026")},
    "Mexico": {"fentanyl": (25, "9903.01.01, non-USMCA goods only"), "reciprocal": (0, "USMCA partners excluded")},
}
json.dump({"release": RELEASE, "as_of": "2026-04-15", "layers": layers, "country": country},
          open(f"{OUT}/lists_rev5.json", "w"), indent=1)

print()
for k, v in layers.items():
    print(f"  {k:16s} {v['rate_pct']:>5}%  {len(v['codes']):5d} codes   {v['source']}")
assert len(layers["s301_list3"]["codes"]) > 5000 and len(layers["s301_list4a"]["codes"]) > 2500
assert len(layers["recip_exempt_a"]["codes"]) > 1000
print(f"\nSaved {OUT}/lists_rev5.json")
