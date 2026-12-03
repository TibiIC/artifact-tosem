"""
LaTeX rows for the paper's tables (tab:summary_fastlas, tab:summary_ilasp, tab:comparisons, tab:searches),
generated from the final CSVs.

    python paper_rows.py <csv dir>

Reads, in <csv dir>:
  classes.csv   case,trace,learner,phi_l,rq1,phi_b,phi_b_solutions,rq2   (rq1/rq2: success,
                better or equivalent, overshoot, failure, or empty when one side returned nothing)
  rq4.csv       case,learner,trace_i,trace_j,class   (class: equivalent, weaker, incomparable; one row per trace pair)
  searches.csv  case,trace,learner,states,status,unreal,found,runs,time_median,time_min,time_max,sets,numt,baseline_secs,baseline_status
"""
import csv, statistics, sys
from collections import Counter, defaultdict

D = sys.argv[1]
CASES = [("amba", "AMBA"), ("colorsort", "ColorSort"), ("elevator", "Elevator"), ("genbuf", "GenBuf"),
         ("gyro", "Gyro"), ("lift", "Lift"), ("minepump", "Minepump"), ("minepump_liveness", "Minepump Liv"),
         ("pcar", "PCar"), ("traffic_single", "Traffic Single"), ("traffic_updated", "Traffic Updated")]
LEARNERS = [("fastlas", "FastLAS"), ("ilasp", "ILASP")]
CLASSES = ["success", "better or equivalent", "overshoot", "failure", ""]   # "" = -- (no comparison)
RQ4 = ["equivalent", "weaker", "incomparable"]


def rows(name):
    return list(csv.DictReader(open(f"{D}/{name}")))


def num(x):
    """Three significant figures, as in the paper's tables: 847, 24.1, 9.3."""
    x = float(x)
    return f"{x:.0f}" if x >= 100 else f"{x:.1f}" if x >= 10 else f"{x:.1f}"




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


def mean_sd(xs):
    """Mean and sample standard deviation at the mean's precision; one value alone; -- for none."""
    if not xs:
        return "--"
    m = statistics.mean(xs)
    if len(xs) == 1:
        return num(m)
    fmt = "{:.0f}" if m >= 100 else "{:.1f}"
    return f"${fmt.format(m)}\\pm{fmt.format(statistics.stdev(xs))}$"


out = []
for l, lname in LEARNERS:
    out += [f"% tab:summary_{l}"]
    t1, t2, t4, all_meds = Counter(), Counter(), Counter(), []
    for case, cname in CASES:
        c1 = Counter(cls[(case, t, l)]["rq1"] for t in range(5))
        c2 = Counter(cls[(case, t, l)]["rq2"] for t in range(5))
        meds = [float(srch[(case, t, l)]["time_median"]) for t in range(5) if srch[(case, t, l)]["time_median"]]
        r4 = rq4[(case, l)]
        assert sum(r4.values()) <= 10, (case, l, r4)   # fewer when some trace has no learned solution
        t1.update(c1); t2.update(c2); t4.update(r4); all_meds += meds
        cells = [cname] + [blank0(c1[k]) for k in CLASSES] + [blank0(c2[k]) for k in CLASSES] + [mean_sd(meds)] \
            + ([str(r4[k]) for k in RQ4] if sum(r4.values()) else ["--"] * 3)
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\midrule")
    n1, n2, n4 = sum(t1[k] for k in CLASSES[:-1]), sum(t2[k] for k in CLASSES[:-1]), sum(t4.values())
    cells = ["Total"] + [blank0(t1[k], n1) for k in CLASSES[:-1]] + [blank0(t1[""], 5 * len(CASES))] \
        + [blank0(t2[k], n2) for k in CLASSES[:-1]] + [blank0(t2[""], 5 * len(CASES))] + [mean_sd(all_meds)] \
        + [f"{t4[k]}/{n4}" for k in RQ4]
    out += [" & ".join(cells) + r" \\", ""]

# 2. tab:comparisons
out += ["% tab:comparisons"]
for case, cname in CASES:
    for t in range(5):
        cells = [f"{cname} {t}"]
        for l, _ in LEARNERS:
            r = cls[(case, t, l)]
            cells += [r["phi_l"] or "0", r["rq1"] or "--", r["phi_b"] or "0", r["rq2"] or "--"]
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\addlinespace[1pt]")

# 3. tab:searches
out += ["", "% tab:searches"]
for case, cname in CASES:
    for t in range(5):
        f, i = srch[(case, t, "fastlas")], srch[(case, t, "ilasp")]
        def part(r, with_sets):
            time = f"{num(r['time_median'])} [{num(r['time_min'])}, {num(r['time_max'])}]" if r["time_median"] else "--"
            cells = [r["status"], r["unreal"] or "--", r["found"] or "0", time]
            return cells + ([r["sets"] or "--"] if with_sets else [])
        base = [f["numt"] or "--", f["baseline_secs"] if f["baseline_status"] == "finished" else "cap"]
        out.append(" & ".join([f"{cname} {t}", f["states"]] + part(f, True) + part(i, False) + base) + r" \\")
    out.append(r"\midrule")
print("\n".join(out))
