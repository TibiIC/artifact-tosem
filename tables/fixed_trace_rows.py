"""
LaTeX rows for tab:searches_ga (Appendix C.3, Table 12): the searches of Section 6.3, one row per benchmark and start.

    python tables/fixed_trace_rows.py <csv dir>

Reads fixed_runs.csv (see fixed_rows.py). Per learner: Found, Preferred and Merged as the median of the five runs
(Preferred and Merged over the runs that found a solution), and First, the median time to the first solution over those
runs. A search without solutions has -- in the three counts and, in First, its status over the five runs: cap (stopped at
the hour), OOM (out of memory, which fixed_runs.csv records as "rc=1", or as "no solution" for the ColorSort searches
whose first counter-strategy computation exhausted the heap), or cap/OOM when the runs differ.
A search whose runs found solutions but whose merges did not finish (Arbiter with FastLAS: no merged count in
fixed_runs.csv) has Found, Preferred and First as above and a dagger for Merged.
"""
import csv, statistics, sys
from collections import defaultdict

D = sys.argv[1]
NAMES = {"arbiter": "Arbiter", "colorsort": "ColorSort", "genbuf": "GenBuf", "gyro": "Gyro", "lift": "Lift",
         "minepump": "Minepump", "minepump_liveness": "Minepump Liv", "pcar": "PCar",
         "traffic_single": "Traffic Single"}
START = {"trivial": "trivial", "theirs": "prior"}
STATUS = {"cap": "cap", "rc=1": "OOM", "no solution": "OOM"}


def med(xs):
    m = statistics.median(xs)
    return f"{m:.0f}" if m == int(m) else f"{m:.1f}"


def runs_by_search(d):
    runs = defaultdict(list)
    for r in csv.DictReader(open(f"{d}/fixed_runs.csv")):
        runs[(r["case"], int(r["trace"]), r["kind"], r["learner"])].append(r)
    return runs


def search_keys(runs):
    """(case, trace, kind) of every search, in the order of the tables: case, trace, trivial start first."""
    return sorted({(c, t, k) for (c, t, k, _) in runs}, key=lambda x: (NAMES[x[0]], x[1], x[2] != "trivial"))


def cells(rs):
    if not rs:
        return [""] * 4
    if len(rs) != 5:
        print(f"warning: {rs[0]['case']} {rs[0]['trace']} {rs[0]['kind']} {rs[0]['learner']}: {len(rs)} runs",
              file=sys.stderr)
    with_sol = [r for r in rs if r["merged"] not in ("", None)]
    if not with_sol and any(int(r["found"] or 0) for r in rs):
        # solutions found and filtered, but the merge did not finish (Arbiter with FastLAS): a dagger for Merged
        first = statistics.median(float(r["first_solution_s"]) for r in rs if r["first_solution_s"])
        return [med([int(r["found"]) for r in rs]), med([int(r["preferred"]) for r in rs if r["preferred"]]),
                r"\dag", f"{first:.1f}"]
    if not with_sol:
        return ["--", "--", "--", "/".join(sorted({STATUS[r["status"]] for r in rs}, reverse=True))]
    first = statistics.median(float(r["first_solution_s"]) for r in with_sol)
    return [med([int(r["found"]) for r in rs]), med([int(r["preferred"]) for r in with_sol]),
            med([int(r["merged"]) for r in with_sol]), f"{first:.1f}"]


if __name__ == "__main__":
    runs = runs_by_search(D)
    prev = None
    for c, t, k in search_keys(runs):
        if prev is not None and c != prev:
            print(r"\addlinespace[1pt]")
        prev = c
        row = [f"{NAMES[c]} {t}", START[k]] + cells(runs.get((c, t, k, "fastlas"), [])) \
            + cells(runs.get((c, t, k, "ilasp"), []))
        print(" & ".join(row) + r" \\")
