"""Data processing flow diagram: PNG (matplotlib), Mermaid (.mmd) and plain-text version from ONE definition, so the three cannot drift.
Every number is copied from docs/eda_log.md or outputs/tables (sources in the one-pager's table below the diagram); nothing is estimated.
Writes NEW files only: outputs/figures/11_data_processing_flow.{png,mmd} and outputs/figures/11_data_processing_flow.txt.
Usage: python -I scripts/19_pipeline_diagram.py <project_root>"""
import sys, textwrap
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

root = Path(sys.argv[1]).resolve()
F = root / "outputs/figures"
outs = {e: F / f"11_data_processing_flow.{e}" for e in ("png", "mmd", "txt")}
for p in outs.values():
    if p.exists():
        sys.exit(f"{p} exists; refusing to overwrite")

STAGES = [
 ("1. RAW SOURCES", ["Part B by Provider and Service 2013-2024: 99,948 class-code rows (33 codes)",
                     "Open Payments general payments 2015-2024: 117,174,368 rows (sum of 10 yearly files, 91 columns each)",
                     "ASP quarterly files: 16,363 rows (2019Q1-2024Q4, 24 quarters, continuous)",
                     "FDA Purple Book (October 2026 file): 2,256 rows in the full table"]),
 ("2. CONVERT AND CLEAN", ["Open Payments CSV to Parquet, 31 of 91 columns kept; 2014 skipped (no NPI); 2015 columns renamed",
                           "Part B: individual providers only, legacy units converted (J2505 x12, J9310 x10)",
                           "ASP: flags read from the Notes text; spread = limit x 6/106",
                           "S3 copy of analysis/: 246 objects, 41,863,953 bytes, equal to local"]),
 ("3. LOOKUPS", ["lookup_class_codes: 31 rows", "lookup_manufacturers: 153 maker x class rows (138 + 15 new from 2015-2018)"]),
 ("4. JOINS", ["Part B to ASP on HCPCS code: 100% of codes and units matched in every year 2019-2024",
               "Part B to Open Payments on NPI: 79.5% to 89.1% of class doctors have a payment row in the same year (2020 lowest)",
               "Payments to drug classes by paying manufacturer: only 0.08% of 2024 payment rows name a class drug"]),
 ("5. ANALYSIS TABLES", ["doctor_class_year: 97,666 rows (13,292 doctors); payments_doctor_year: 98,365; payments_doctor_class_year: 590,190",
                         "product_year: 181; class_year: 71; asp_quarterly: 16,363 (earlier ASP tables kept: 9,627 and 14,416 rows)"]),
 ("6. EDA OUTPUTS", ["One-pager, figures, QA report: 22 checks pass, 0 fail; 30 tests pass"]),
 ("7. PLANNED SPARK RUN", ["Milestone 2 (not yet run): same tables, multi-instance cluster vs timed single machine"]),
 ("8. DESIGNS (proposed, not estimated)", ["H3: discrete-time hazard (main) and exposure-gradient comparison (robustness)",
                                           "H2/H4: descriptive analysis of the Oct 2022 add-on change (no causal design)"]),
]
ARROWS = ["CSV rows = Parquet rows for every year (checked in the job)", "class codes and Purple Book roles, matched to payers",
          "keys: HCPCS, NPI, paying manufacturer", "built from the joins; keys unique, sensitivity columns never below main",
          "tables feed the summaries", "same code, run on a cluster", "tables feed the models"]

# ---- plain text
W = 100
txt = []
for i, (t, ls) in enumerate(STAGES):
    txt.append("+" + "-" * (W - 2) + "+")
    txt.append("| " + t.ljust(W - 4) + " |")
    for l in ls:
        for j, w in enumerate(textwrap.wrap(l, W - 8)):
            txt.append("|   " + (("- " if j == 0 else "  ") + w).ljust(W - 6) + " |")
    txt.append("+" + "-" * (W - 2) + "+")
    if i < len(ARROWS):
        txt += ["        |", f"        |  {ARROWS[i]}", "        v"]
outs["txt"].write_text("\n".join(txt) + "\n")

# ---- mermaid
m = ["flowchart TD"]
for i, (t, ls) in enumerate(STAGES):
    body = "<br/>".join(l.replace('"', "'") for l in ls)
    m.append(f'  S{i}["<b>{t}</b><br/>{body}"]')
for i, a in enumerate(ARROWS):
    m.append(f'  S{i} -->|"{a}"| S{i+1}')
outs["mmd"].write_text("\n".join(m) + "\n")

# ---- PNG (neutral surface, one accent; text only)
INK, INK2, SURF, GRID, BLUE = "#0b0b0b", "#52514e", "#fcfcfb", "#e3e2de", "#2a78d6"
heights = [0.55 + 0.34 * sum(len(textwrap.wrap(l, 105)) for l in ls) for _, ls in STAGES]
gap = 0.42
H = sum(heights) + gap * len(ARROWS) + 0.9
fig = plt.figure(figsize=(11, H), facecolor=SURF)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 11); ax.set_ylim(0, H); ax.axis("off")
ax.text(0.3, H - 0.35, "Data processing flow: from raw files to the two designs", fontsize=13, fontweight="bold", color=INK, va="center")
y = H - 0.8
for i, ((t, ls), h) in enumerate(zip(STAGES, heights)):
    ax.add_patch(FancyBboxPatch((0.3, y - h), 10.4, h, boxstyle="round,pad=0,rounding_size=0.08", fc="white", ec=GRID, lw=1.2))
    ax.add_patch(FancyBboxPatch((0.3, y - h), 0.09, h, boxstyle="square,pad=0", fc=BLUE, ec=BLUE, lw=0))
    ax.text(0.55, y - 0.27, t, fontsize=10.5, fontweight="bold", color=INK, va="center")
    yy = y - 0.6
    for l in ls:
        for j, w in enumerate(textwrap.wrap(l, 105)):
            ax.text(0.65, yy, ("- " if j == 0 else "  ") + w, fontsize=8.6, color=INK2, va="center"); yy -= 0.34
    y -= h
    if i < len(ARROWS):
        ax.annotate("", xy=(1.0, y - gap + 0.02), xytext=(1.0, y - 0.02), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.3))
        ax.text(1.2, y - gap / 2, ARROWS[i], fontsize=8.2, color=INK2, va="center", style="italic")
        y -= gap
fig.savefig(outs["png"], dpi=150, facecolor=SURF)
print("wrote", [p.name for p in outs.values()])
