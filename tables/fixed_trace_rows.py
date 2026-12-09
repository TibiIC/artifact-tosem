"""
LaTeX rows for tab:searches_ga (Appendix C.3): the searches of Section 6.3, one row per benchmark and start.

    python tables/fixed_trace_rows.py <csv dir>

Reads fixed_runs.csv and fixed_targets.csv (see fixed_rows.py). Per learner: Status over the five runs (cap: stopped at
the hour; OOM: out of memory, which fixed_runs.csv records as "rc=1", or as "no solution" for the ColorSort searches whose
first counter-strategy computation exhausted the heap; "OOM/cap" when the runs differ); Found, Preferred and Merged as
the median of the five runs (Preferred and Merged over the runs that found a solution; -- when none did); First: the
time to the first solution, median and [min, max] over the runs that found one. Degrades: the guarantees that the start
removes or degrades, of how many.
"""
import csv, statistics, sys
from collections import defaultdict

D = sys.argv[1]
NAMES = {"arbiter": "Arbiter", "colorsort": "ColorSort", "genbuf": "GenBuf", "gyro": "Gyro", "lift": "Lift",
         "minepump": "Minepump", "minepump_liveness": "Minepump Liv", "pcar": "PCar",
         "traffic_single": "Traffic Single"}
START = {"trivial": "trivial", "theirs": "Buckworth"}
STATUS = {"cap": "cap", "rc=1": "OOM", "no solution": "OOM"}


def num(x):
    return f"{x:.0f}" if x >= 100 else f"{x:.1f}"


def med(xs):
    m = statistics.median(xs)
    return f"{m:.0f}" if m == int(m) else f"{m:.1f}"


runs = defaultdict(list)
for r in csv.DictReader(open(f"{D}/fixed_runs.csv")):
    runs[(r["case"], int(r["trace"]), r["kind"], r["learner"])].append(r)
degrades = {}
for r in csv.DictReader(open(f"{D}/fixed_targets.csv")):
    degrades[(r["case"], int(r["trace"]), r["kind"], r["learner"])] = f'{r["degrades"]} of {r["guarantees"]}'


def cells(rs):
    if not rs:
        return [""] * 5
    if len(rs) != 5:
        print(f"warning: {rs[0]['case']} {rs[0]['trace']} {rs[0]['kind']} {rs[0]['learner']}: {len(rs)} runs",
              file=sys.stderr)
    status = "/".join(sorted({STATUS[r["status"]] for r in rs}, reverse=True))
    with_sol = [r for r in rs if r["merged"] not in ("", None)]
    if not with_sol:
        return [status, "0", "--", "--", "--"]
    firsts = [float(r["first_solution_s"]) for r in with_sol]
    first = num(firsts[0]) if num(min(firsts)) == num(max(firsts)) else \
        f"{num(statistics.median(firsts))} [{num(min(firsts))}, {num(max(firsts))}]"
    return [status, med([int(r["found"]) for r in rs]), med([int(r["preferred"]) for r in with_sol]),
            med([int(r["merged"]) for r in with_sol]), first]


keys = sorted({(c, t, k) for (c, t, k, _) in runs}, key=lambda x: (NAMES[x[0]], x[1], x[2] != "trivial"))
prev = None
for c, t, k in keys:
    if prev is not None and c != prev:
        print(r"\addlinespace[1pt]")
    prev = c
    deg = degrades.get((c, t, k, "fastlas")) or degrades.get((c, t, k, "ilasp"))
    row = [f"{NAMES[c]} {t}", START[k], deg] + cells(runs.get((c, t, k, "fastlas"), [])) \
        + cells(runs.get((c, t, k, "ilasp"), []))
    print(" & ".join(row) + r" \\")
