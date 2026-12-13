"""
LaTeX rows for tab:comparisons_ga (Appendix C.3, Table 13): the solutions of Section 6.3 against the baseline solutions,
one row per benchmark and start.

    python tables/fixed_comparison_rows.py <csv dir>

Reads fixed_runs.csv (the class on guarantees of every run, class_g), fixed_baseline.csv (the guarantees that the
baseline solutions remove or degrade: every trivial solution for a trivial start, that learner's start otherwise) and
fixed_guarantees.csv (over Phi_l, the semantically distinct merged solutions of the five runs, one representative per
class from results/posthoc_2026-12-10/sem63; the *_syntactic columns keep the earlier textual counts: the range of the
guarantees a solution removes and keeps only in degraded forms, and how many solutions change a guarantee that no
baseline solution of the row changes). A search whose runs found solutions but whose merges did not finish (Arbiter
with FastLAS: no merged count in fixed_runs.csv) has a dagger in the four Phi_l cells, and in Class unless its runs
have a class. A search whose runs differ in class is reported in the class of its best run (S, B, O, F, in that order).
"""
import csv, sys
from fixed_trace_rows import NAMES, START, runs_by_search, search_keys

D = sys.argv[1]
CLASS = {"S": "S", "B": "B", "O": "O", "O+F": "O, F", "F": "F", "--": "--"}
BEST = ("S", "B", "O", "O+F", "F")     # a search whose runs differ in class is reported in the class of its best run


def rng(a, b):
    return a if a == b else f"{a}--{b}"


base = {}
for r in csv.DictReader(open(f"{D}/fixed_baseline.csv")):
    base[(r["case"], int(r["trace"]), r["start"], r["learner"])] = (int(r["min"]), int(r["max"]), r["total"])
guar = {(r["case"], int(r["trace"]), r["start"], r["learner"]): r for r in csv.DictReader(open(f"{D}/fixed_guarantees.csv"))}


def baseline(c, t, k, learners):
    bs = [base[(c, t, k, "")]] if k == "trivial" else [base[(c, t, k, l)] for l in learners]
    lo, hi, total = min(b[0] for b in bs), max(b[1] for b in bs), bs[0][2]
    return f"{rng(str(lo), str(hi))} of {total}"


def cells(c, t, k, l, rs):
    if not rs:
        return [""] * 5
    classes = [r["class_g"] for r in rs]
    best = min((x for x in classes if x in BEST), key=BEST.index, default=rs[0]["class_g"])
    if len(set(classes)) != 1:
        print(f"warning: {c} {t} {k} {l}: classes differ over the runs: {classes}; the best run's, {best}", file=sys.stderr)
    g = guar[(c, t, k, l)]
    if not any(r["merged"] for r in rs) and any(int(r["found"] or 0) for r in rs):
        # solutions found, merges not finished (Arbiter with FastLAS): no Phi_l; the class when the runs have one
        return [r"\dag"] * 4 + [CLASS[best] if best else r"\dag"]
    if not int(g["phi_l"] or 0):
        return ["--"] * 4 + [CLASS[best]]
    return [g["phi_l"], rng(g["removes_min"], g["removes_max"]), rng(g["degrades_min"], g["degrades_max"]),
            g["outside"], CLASS[best]]


runs = runs_by_search(D)
prev = None
for c, t, k in search_keys(runs):
    if prev is not None and c != prev:
        print(r"\addlinespace[1pt]")
    prev = c
    learners = [l for l in ("fastlas", "ilasp") if (c, t, k, l) in runs]
    row = [f"{NAMES[c]} {t}", START[k], baseline(c, t, k, learners)]
    for l in ("fastlas", "ilasp"):
        row += cells(c, t, k, l, runs.get((c, t, k, l), []))
    print(" & ".join(row) + r" \\")
