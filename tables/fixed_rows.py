"""
LaTeX rows for tab:guarantee_adaptation (Section 6.3), from the 6.3 CSVs.

    python tables/fixed_rows.py <csv dir>

Reads, in <csv dir>:
  fixed_runs.csv     kind,case,trace,learner,run,status,found,preferred,merged,class_g,class_g_all_phib,first_solution_s
                     one row per target (kind trivial|theirs, case study, trace, learner) and run; class_g is the class on
                     guarantees against the run's own baseline (S, B, O, F, -- for none)
  fixed_targets.csv  kind,case,trace,learner,degrades,guarantees: the targets (degrades: of the start solution only)
A row groups the targets of one case study and start (trivial, Buckworth). Found, Preferred, Merged: per target the
median of its five runs, summed over the row (-- when no run found a solution); Merged takes a dagger when a target of
the row found solutions but has no merged count, its merge not having finished (Arbiter with FastLAS), and then sums
the other targets only. S/B/O/F: the targets of the row in each class (a target whose runs differ in class is counted in the class of
its best run, in the order S, B, O, F, and reported on stderr). Time: median and
(min--max) range, over the targets of the row that found solutions, of the median time of their runs to the first
solution.
"""
import csv, statistics, sys
from collections import Counter, defaultdict

D = sys.argv[1]
NAMES = {"arbiter": "Arbiter", "colorsort": "ColorSort", "genbuf": "GenBuf", "gyro": "Gyro", "lift": "Lift", "minepump": "Minepump",
         "minepump_liveness": "Minepump Liv", "pcar": "PCar", "traffic_single": "Traffic Single"}


BEST = ("S", "B", "O", "F")     # a target whose runs differ in class counts in the class of its best run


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
        found = sum(statistics.median([int(r["found"] or 0) for r in runs[x]]) for x in keys)
        cls, times, pref, merg, unfinished = Counter(), [], [], [], False
        for x in keys:
            cs = [r["class_g"] for r in sorted(runs[x], key=lambda r: int(r["run"]))]
            best = min((c for c in cs if c in BEST), key=BEST.index, default=cs[0])
            if len(set(cs)) > 1:
                print(f"{x}: classes differ over the runs {cs}; counted in its best run's class, {best}", file=sys.stderr)
            if best in BEST:
                cls[best] += 1
            ft = [float(r["first_solution_s"]) for r in runs[x] if r["first_solution_s"]]
            if ft:
                times.append(statistics.median(ft))
            p = [int(r["preferred"]) for r in runs[x] if r["preferred"]]
            m = [int(r["merged"]) for r in runs[x] if r["merged"]]
            if p:
                pref.append(statistics.median(p))
            if m:
                merg.append(statistics.median(m))
            elif any(int(r["found"] or 0) for r in runs[x]):
                unfinished = True
        if found == 0:
            cells = ["--", "--", "--", r"\multicolumn{4}{c|}{--}", "--"]
        else:
            cells = [count(found), count(sum(pref)), count(sum(merg)) + (r"\textsuperscript{\dag}" if unfinished else "")] \
                + [str(cls[c]) if cls[c] else "" for c in "SBOF"] \
                + [med_range(times)]
        out.append(" & ".join([NAMES[case], traces(x[2] for x in keys), "trivial" if kind == "trivial" else "prior"]
                              + cells) + r" \\")
print("\n".join(out))
