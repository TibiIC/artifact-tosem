"""
LaTeX rows for tab:guarantee_adaptation (Section 6.3), from the 6.3 CSVs.

    python tables/fixed_rows.py <csv dir>

Reads, in <csv dir>:
  fixed_runs.csv     kind,case,trace,learner,run,status,found,preferred,merged,class_g,class_g_all_phib,first_solution_s
                     one row per target (kind trivial|theirs, case study, trace, learner) and run; class_g is the class on
                     guarantees against the run's own baseline (S, B, O, F, -- for none)
  fixed_targets.csv  kind,case,trace,learner,degrades,guarantees: the targets (degrades: of the start solution only)
  fixed_baseline.csv case,trace,start,learner,min,max,total: guarantees the baseline solutions remove or degrade, over
                     every trivial solution for a trivial start, and over that learner's start otherwise
A row groups the targets of one case study and start (trivial, Buckworth). Degrades: min--max over the baseline
solutions of the row, of the case study's guarantees. Found, Preferred, Merged: per target the median of its five runs, summed over the
row (-- when no run found a solution). S/B/O/F: the targets of the row in each class (every target has the same class in
each run; a target whose runs disagree is reported on stderr and counted by its run-1 class). Time: median and
(min--max) range, over the targets of the row that found solutions, of the median time of their runs to the first
solution.
"""
import csv, statistics, sys
from collections import Counter, defaultdict

D = sys.argv[1]
NAMES = {"colorsort": "ColorSort", "genbuf": "GenBuf", "gyro": "Gyro", "lift": "Lift", "minepump": "Minepump",
         "minepump_liveness": "Minepump Liv", "pcar": "PCar", "traffic_single": "Traffic Single"}


def num(x):
    return f"{x:.1f}"


def count(x):
    return f"{x:.0f}" if x == int(x) else f"{x:.1f}"


def med_range(xs):
    if not xs:
        return "--"
    if num(min(xs)) == num(max(xs)):
        return num(xs[0])
    return f"{num(statistics.median(xs))} ({num(min(xs))}--{num(max(xs))})"


def traces(ts):
    ts = sorted(set(ts))
    if len(ts) >= 3 and ts == list(range(ts[0], ts[-1] + 1)):
        return f"{ts[0]}--{ts[-1]}"
    return ", ".join(map(str, ts))


runs = defaultdict(list)
for r in csv.DictReader(open(f"{D}/fixed_runs.csv")):
    runs[(r["kind"], r["case"], int(r["trace"]), r["learner"])].append(r)
targets = {(r["kind"], r["case"], int(r["trace"]), r["learner"]): r for r in csv.DictReader(open(f"{D}/fixed_targets.csv"))}
base = {(r["start"], r["case"], int(r["trace"]), r["learner"]): r for r in csv.DictReader(open(f"{D}/fixed_baseline.csv"))}
rows = defaultdict(list)
for key in targets:
    rows[(key[0], key[1])].append(key)
out = ["% tab:guarantee_adaptation"]
for kind in ("trivial", "theirs"):
    if kind == "theirs":
        out.append(r"\addlinespace[2pt]")
    for (k, case), keys in sorted(rows.items()):
        if k != kind:
            continue
        bs = [base[(k, x[1], x[2], "" if k == "trivial" else x[3])] for x in keys]
        lo, hi = min(int(b["min"]) for b in bs), max(int(b["max"]) for b in bs)
        g = bs[0]["total"]
        deg = f"{lo}--{hi} of {g}" if lo != hi else f"{lo} of {g}"
        found = sum(statistics.median([int(r["found"] or 0) for r in runs[x]]) for x in keys)
        cls, times, pref, merg = Counter(), [], [], []
        for x in keys:
            cs = [r["class_g"] for r in sorted(runs[x], key=lambda r: int(r["run"]))]
            if len(set(cs)) > 1:
                print(f"{x}: classes differ over the runs {cs}; counted as run 1's", file=sys.stderr)
            if cs[0] in ("S", "B", "O", "F"):
                cls[cs[0]] += 1
            ft = [float(r["first_solution_s"]) for r in runs[x] if r["first_solution_s"]]
            if ft:
                times.append(statistics.median(ft))
            p = [int(r["preferred"]) for r in runs[x] if r["preferred"]]
            m = [int(r["merged"]) for r in runs[x] if r["merged"]]
            if p:
                pref.append(statistics.median(p))
            if m:
                merg.append(statistics.median(m))
        if found == 0:
            cells = ["--", "--", "--", r"\multicolumn{4}{c|}{--}", "--"]
        else:
            cells = [count(found), count(sum(pref)), count(sum(merg))] + [str(cls[c]) if cls[c] else "" for c in "SBOF"] \
                + [med_range(times)]
        out.append(" & ".join([NAMES[case], traces(x[2] for x in keys), "trivial" if kind == "trivial" else "Buckworth", deg]
                              + cells) + r" \\")
print("\n".join(out))
