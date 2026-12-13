"""
LaTeX rows for the paper's tables (tab:summary_fastlas, tab:summary_ilasp, tab:comparisons, tab:searches),
generated from the final CSVs.

    python paper_rows.py <csv dir>

Reads, in <csv dir>:
  classes.csv   case,trace,learner,phi_l,rq1,phi_b,phi_b_solutions,rq2   (rq1/rq2: success,
                better or equivalent, overshoot, failure, or empty when one side returned nothing)
  rq4.csv       case,learner,trace_i,trace_j,class   (class: equivalent, weaker, incomparable; one row per trace pair)
  searches.csv  case,trace,learner,states,status,unreal,found,runs,time_median,time_min,time_max,sets,numt,baseline_secs,baseline_status
  posthoc_2026-12-10/table11/table11.tsv, table11_arbiter.tsv   per benchmark and learner: the original assumptions
                and guarantees each tool's solutions change, min-max (Asm. and Gar. of tab:comparisons)
and, if present, buckworth_times.csv (case,trace,learner,runs,runs_kept,status_counts,time_median,...: the run times of
the tool of Buckworth et al., which this artifact does not include; without it, those columns of tab:searches are --).

The summary tables count, per case study, the traces in each class of Section 6.1.4, with two columns for the
traces that have no comparison: Phi_l = {} (our search returned no learned solution) and Phi_x = {} (the other
side has none: no trivial solution for RQ1, no answer of Buckworth et al. that is a solution for RQ2). A trace can
count in both. Time is the median and (min--max) range of the per-trace median search times.
"""
import os
import csv, statistics, sys
from collections import Counter, defaultdict

D = sys.argv[1]
CASES = [("amba", "AMBA"), ("arbiter", "Arbiter"), ("colorsort", "ColorSort"), ("elevator", "Elevator"), ("genbuf", "GenBuf"),
         ("gyro", "Gyro"), ("lift", "Lift"), ("minepump", "Minepump"), ("minepump_liveness", "Minepump Liv"),
         ("pcar", "PCar"), ("traffic_single", "Traffic Single"), ("traffic_updated", "Traffic Updated")]
LEARNERS = [("fastlas", "FastLAS"), ("ilasp", "ILASP")]
CLASSES = ["success", "better or equivalent", "overshoot", "failure", "overshoot and failure", ""]   # "" = -- (no comparison)
RQ4 = ["equivalent", "weaker", "incomparable"]


def rows(name):
    return list(csv.DictReader(open(f"{D}/{name}")))


def num(x):
    """One decimal, as in the paper's tables: 847.0, 24.1, 9.3."""
    x = float(x)
    return f"{x:.1f}"




cls = {(r["case"], int(r["trace"]), r["learner"]): r for r in rows("classes.csv")}
for k, r in cls.items():
    for q in ("rq1", "rq2"):
        if r[q] not in CLASSES:
            raise SystemExit(f"{k} {q}: class {r[q]!r} is none of {CLASSES} - resolve it before the table")
srch = {(r["case"], int(r["trace"]), r["learner"]): r for r in rows("searches.csv")}
rq4 = defaultdict(Counter)
for r in rows("rq4.csv"):
    rq4[(r["case"], r["learner"])][r["class"]] += 1

# 1. tab:summary_fastlas and tab:summary_ilasp
def blank0(n, of=None):
    return "" if not n else f"{n}/{of}" if of is not None else str(n)


def med_range(xs):
    """Median and (min--max) range; one value alone; -- for none."""
    if not xs:
        return "--"
    if len(xs) == 1:
        return num(xs[0])
    return f"{num(statistics.median(xs))} ({num(min(xs))}--{num(max(xs))})"


def cell(r, rq, n_other):
    """The summary column a trace falls in for one RQ: its class, or Phi_l={} and/or Phi_x={}."""
    empty = []
    if not int(r["phi_l"] or 0):
        empty.append("phi_l")
    if not n_other:
        empty.append("phi_x")
    if r[rq] == "overshoot and failure":   # counted under both columns
        return empty or ["overshoot", "failure"]
    return empty or [r[rq]]


COLS = ["success", "better or equivalent", "overshoot", "failure", "phi_l", "phi_x"]
N = 5 * len(CASES)
out = []
for l, lname in LEARNERS:
    out += [f"% tab:summary_{l}"]
    t1, t2, t4, all_meds = Counter(), Counter(), Counter(), []
    for case, cname in CASES:
        c1, c2 = Counter(), Counter()
        for t in range(5):
            r = cls[(case, t, l)]
            c1.update(cell(r, "rq1", int(srch[(case, t, l)]["numt"] or 0)))
            c2.update(cell(r, "rq2", int(r["phi_b_solutions"] or 0)))
        meds = [float(srch[(case, t, l)]["time_median"]) for t in range(5) if srch[(case, t, l)]["time_median"]]
        r4 = rq4[(case, l)]
        assert sum(r4.values()) <= 10, (case, l, r4)   # fewer when some trace has no learned solution
        t1.update(c1); t2.update(c2); t4.update(r4); all_meds += meds
        cells = [cname] + [blank0(c1[k]) for k in COLS] + [blank0(c2[k]) for k in COLS] + [med_range(meds)] \
            + ([str(r4[k]) for k in RQ4] if sum(r4.values()) else ["--"] * 3)
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\midrule")
    n4 = sum(t4.values())
    cells = ["Total"] + [blank0(t1[k], N) for k in COLS] + [blank0(t2[k], N) for k in COLS] + [med_range(all_meds)] \
        + [f"{t4[k]}/{n4}" for k in RQ4]
    out += [" & ".join(cells) + r" \\", ""]

# 2. tab:comparisons (Appendix C.3, Table 11): per tool, the original assumptions (Asm.) and guarantees (Gar.) its
# solutions change, as a min--max range (for ours, the formulas that replace the degraded assumptions in brackets), then
# RQ1 and RQ2 per learner. The counts come from the solution specifications, through posthoc_2026-12-10/table11/.
T11 = {(r["case"], int(r["trace"]), r["learner"]): r
       for f in ("table11.tsv", "table11_arbiter.tsv")
       for r in csv.DictReader(open(f"{D}/posthoc_2026-12-10/table11/{f}"), delimiter="\t")}
LETTER = {"success": "S", "better or equivalent": "B", "overshoot": "O", "failure": "F", "overshoot and failure": "O, F", "": "--"}


def span(lo, hi):
    return lo if lo == hi else f"{lo}--{hi}"


out += ["% tab:comparisons"]
for case, cname in CASES:
    for t in range(5):
        x = T11[(case, t, "fastlas")]          # the trivial solutions do not depend on the learner
        assert int(x["triv_n"]) == int(srch[(case, t, "fastlas")]["numt"] or 0), (case, t)
        cells = [f"{cname} {t}"] + ([span(x["triv_a_min"], x["triv_a_max"]), span(x["triv_g_min"], x["triv_g_max"])]
                                    if int(x["triv_n"]) else ["--", "--"])
        for l, _ in LEARNERS:
            r, x = cls[(case, t, l)], T11[(case, t, l)]
            assert (int(x["ours_n"]), int(x["theirs_n"])) == (int(r["phi_l"] or 0), int(r["phi_b_solutions"] or 0)), (case, t, l)
            cells += [f'{span(x["ours_a_min"], x["ours_a_max"])} ({span(x["ours_forms_min"], x["ours_forms_max"])})',
                      x["ours_g_changed_max"]] if int(x["ours_n"]) else ["--", "--"]
            cells += [span(x["theirs_a_min"], x["theirs_a_max"]), span(x["theirs_g_min"], x["theirs_g_max"])] \
                if int(x["theirs_n"]) else ["--", "--"]
            cells += [LETTER[r["rq1"]], LETTER[r["rq2"]]]
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\addlinespace[1pt]")

# 3. tab:searches (Appendix C.3, Table 10): Found and Time of every tool
BW = {(r["case"], int(r["trace"]), r["learner"]): r for r in rows("buckworth_times.csv")} \
    if os.path.exists(f"{D}/buckworth_times.csv") else {}


def bw_cells(case, t, l):
    """Found: distinct solutions among their answers before its own learning timeout, over the five runs (classes.csv);
    Time: median over the runs that answered before that timeout, else OOM (every run out of memory) or cap."""
    found = cls[(case, t, l)]["phi_b_solutions"]
    r = BW.get((case, t, l))
    if r is None:
        return ["--", "--"]
    if int(r["runs_kept"]):
        time = num(r["time_median"])
    else:
        time = "OOM" if r["status_counts"] == f'oom={r["runs"]}' else "cap"
    return [found if found not in ("", "0") else "--", time]


def ours(r):
    """Found (median of the five runs; -- for none) and the median search time, or cap/OOM."""
    time = num(r["time_median"]) if r["status"] == "done" else r["status"]
    return [r["found"] if r["found"] not in ("", "0") else "--", time]


out += ["", "% tab:searches"]
for case, cname in CASES:
    for t in range(5):
        f, i = srch[(case, t, "fastlas")], srch[(case, t, "ilasp")]
        base = [f["numt"] or "--", f["baseline_secs"] if f["baseline_status"] == "finished" else "cap"]
        theirs = bw_cells(case, t, "fastlas") + bw_cells(case, t, "ilasp")
        out.append(" & ".join([f"{cname} {t}", f["states"]] + ours(f) + ours(i) + base + theirs) + r" \\")
    out.append(r"\addlinespace[1pt]")
print("\n".join(out))
