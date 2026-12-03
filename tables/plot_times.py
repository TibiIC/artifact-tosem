#!/usr/bin/env python3
"""
fig:learner_times: search time per case study and learner, case studies in increasing |A|.

    python tables/plot_times.py [results/searches.csv] [results/learner_times.pdf]

As images/plots/src/plot_times.py in the paper's sources, but reading results/searches.csv
instead of the LaTeX tables: per case study, the mean and standard deviation over its
traces of the per-trace median search time; a hollow marker at 3600 s where every search
of the case study stopped at the hour. |A| counts the assumptions of each specification.
"""
import csv
import math
import os
import re
import statistics as st
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
CSV = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ART, "results", "searches.csv")
PDF = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ART, "results", "learner_times.pdf")
CS3 = os.path.join(ART, "code", "input-files", "case-studies", "spectra", "case_study_3")
NAMES = {"amba": "AMBA", "colorsort": "ColorSort", "elevator": "Elevator", "genbuf": "GenBuf", "gyro": "Gyro",
         "lift": "Lift", "minepump": "Minepump", "minepump_liveness": "Minepump Liv", "pcar": "PCar",
         "traffic_single": "Traffic Single", "traffic_updated": "Traffic Updated"}


def sizes(case):
    text = open(os.path.join(CS3, case, "original.spectra")).read()
    kinds = re.findall(r"^\s*(assumption|guarantee)\b", text, re.M)
    return kinds.count("assumption"), len(kinds)


T = {}
for r in csv.DictReader(open(CSV)):
    T.setdefault((r["case"], r["learner"]), [])
    if r["status"] == "done" and r["time_median"]:
        T[(r["case"], r["learner"])].append(float(r["time_median"]))
order = sorted(NAMES, key=sizes)
plt.rcParams.update({"font.size": 8, "font.family": "serif"})
fig, ax = plt.subplots(figsize=(5.2, 2.9))
sty = {"fastlas": dict(marker="o", color="#1f77b4", dx=-0.08, label="FastLAS"),
       "ilasp": dict(marker="s", color="#d62728", dx=0.08, label="ILASP")}
for L, s in sty.items():
    xs, ms, sd = [], [], []
    for i, k in enumerate(order):
        v = T.get((k, L), [])
        xs.append(i + s["dx"])
        if v:
            ms.append(st.mean(v)); sd.append(st.stdev(v) if len(v) > 1 else 0)
        else:
            ms.append(math.nan); sd.append(0)
            ax.scatter([i + s["dx"]], [3600], marker=s["marker"], s=22, facecolors="none", edgecolors=s["color"], zorder=3)
    ax.errorbar(xs, ms, yerr=sd, color=s["color"], marker=s["marker"], ms=4, lw=1.1, capsize=2, elinewidth=.7, label=s["label"])
ax.scatter([], [], marker="s", facecolors="none", edgecolors="grey", label="all searches stopped at the hour")
ax.axhline(3600, color="grey", lw=.6, ls="--")
ax.set_yscale("log", nonpositive="clip"); ax.set_ylabel("Search time (s)")
ax.set_xticks(range(len(order)))
ax.set_xticklabels([f"{NAMES[k]} ({sizes(k)[0]})" for k in order], rotation=35, ha="right")
ax.set_xlabel(r"Case study ($|\mathcal{A}|$), in increasing size")
ax.legend(frameon=False, fontsize=7, loc="upper left")
ax.grid(axis="y", which="major", lw=.3, alpha=.5)
fig.tight_layout(); fig.savefig(PDF)
print("written", PDF)
