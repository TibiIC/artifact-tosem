#!/usr/bin/env python3
"""
The CSVs behind the paper's tables, from the outputs of experiments/run_all.sh and
experiments/run_comparisons.py.

    python tables/build_csvs.py            # writes results/{searches,classes,rq4}.csv

The runs read are run1..run5 (those present), or the labels in SPEC_REPAIR_RUNS, or, if neither, every label found
in the output directory except smoke (see run_labels).

searches.csv  per benchmark and learner: status of the first run, unrealisable candidates
              explored (Unreal.), realisable specifications the search returned (Found), search time median/min/max over
              the runs that finished, Sets (FastLAS: distinct sets of specifications it returned
              over the five runs), and the baseline (number of trivial solutions, time).
classes.csv   |Phi_l|, the RQ1 class, |Phi_b| and the RQ2 class (classes of Section 6.1.4,
              the first that holds; empty = no comparison because one side returned nothing).
rq4.csv       one row per pair of traces: equivalent / weaker / incomparable (rule A).
"""
import csv, glob, json, os, re, statistics, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from classify import classify  # noqa: E402

OUT = os.path.join(ART, "code", "tests", "test_files", "out")
CS3 = os.path.join(ART, "code", "input-files", "case-studies", "spectra", "case_study_3")
RES = os.path.join(ART, "results")
CASES = "amba arbiter colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated".split()
BASELINE_RUN = os.environ.get("BASELINE_RUN", "baseline")


def run_labels():
    """The run labels to read: SPEC_REPAIR_RUNS (comma-separated) if set; else run1..run5, those of them that exist;
    else every label found in the search output directories (rounds run under other SPEC_REPAIR_RUN labels; smoke excluded)."""
    env = os.environ.get("SPEC_REPAIR_RUNS", "").strip()
    if env:
        return [x for x in env.split(",") if x]
    found = sorted({os.path.basename(d).rsplit("_ogis_", 1)[1] for d in glob.glob(f"{OUT}/case_study_3/*_ogis_*")})
    paper = [r for r in (f"run{k}" for k in range(1, 6)) if r in found]
    return paper or [r for r in found if r != "smoke"] or ["run1"]


RUNS = run_labels()
SPEC_RE = re.compile(r"^(assumption|guarantee)\s*--\s*\S+\s*\n\s*(.+?);\s*$", re.M | re.S)


def run_dir(case, t, learner, run):
    return f"{OUT}/case_study_3/{case}_trace{t}{'_fastlas' if learner == 'fastlas' else ''}_ogis_{run}"


def perf(log):
    """Unrealisable candidates explored, from the search log's PERF lines."""
    p = defaultdict(float)
    for line in open(log, errors="replace") if os.path.exists(log) else []:
        if line.startswith("PERFCOUNT "):
            k, v = line.split()[1].split("=", 1)
            p[k] = float(v)
    return int(p["ogis_asm_unrealisable"] + p["ogis_gar_candidates"] - p["ogis_gar_solutions"]) if p else ""


def canon_set(d):
    return frozenset(frozenset((k, re.sub(r"\s+", "", f)) for k, f in SPEC_RE.findall(open(p).read()))
                     for p in glob.glob(f"{d}/final_specs/*.spectra"))


searches = defaultdict(dict)                     # (case, t, learner) -> run -> (secs, rc, n)
for line in open(f"{OUT}/searches.tsv") if os.path.exists(f"{OUT}/searches.tsv") else []:
    run, learner, case, t, secs, rc, n = line.split()
    if run in RUNS:
        searches[(case, int(t), learner)][run] = (float(secs), int(rc), int(n))
baseline = {}
for line in open(f"{OUT}/baseline.tsv") if os.path.exists(f"{OUT}/baseline.tsv") else []:
    case, t, secs, rc, n = line.split()
    baseline[(case, int(t))] = (int(secs), int(rc), int(n))
cmp = {}
for line in open(f"{RES}/comparisons.jsonl") if os.path.exists(f"{RES}/comparisons.jsonl") else []:
    r = json.loads(line)
    cmp[r["key"]] = r["result"]
phi = json.load(open(f"{RES}/phi_l.json")) if os.path.exists(f"{RES}/phi_l.json") else {}

rows_s, rows_c = [], []
for case in CASES:
    for t in range(5):
        trace = open(f"{CS3}/{case}/violation_trace_{t}.txt").read()
        states = len(set(re.findall(r",(\d+),", trace)))
        b = baseline.get((case, t))
        for learner in ("fastlas", "ilasp"):
            runs = searches.get((case, t, learner), {})
            first = runs.get(RUNS[0])
            status = "" if first is None else "done" if first[1] == 0 else "cap" if first[1] in (124, 137) else f"rc={first[1]}"
            times = [r[0] for r in runs.values() if r[1] == 0]
            sets = str(len({canon_set(run_dir(case, t, learner, r)) for r in runs})) if learner == "fastlas" and times else ""
            rows_s.append(dict(case=case, trace=t, learner=learner, states=states, status=status,
                               unreal=perf(f"{OUT}/logs/{case}_{t}_{learner}.log") if first else "",
                               found=first[2] if first else "", runs=len(times),
                               time_median=f"{statistics.median(times):.1f}" if times else "",
                               time_min=f"{min(times):.1f}" if times else "", time_max=f"{max(times):.1f}" if times else "",
                               sets=sets, numt=b[2] if b and b[1] == 0 else "",
                               baseline_secs=b[0] if b else "", baseline_status="finished" if b and b[1] == 0 else "cap"))
            key = f"{case}|{t}|{learner}"
            reps = phi.get(key, [])
            triv = sorted(glob.glob(f"{OUT}/trivial_solutions/{BASELINE_RUN}/all/{case}_trace{t}/spec_*.spectra"))
            rel1 = {(a, x): (cmp.get(f"rq1|{key}|{a}|{x}") or {}).get("preference") for a in reps for x in triv}
            rq1 = classify(reps, triv, rel1) if reps and triv and None not in rel1.values() else ""
            theirs = sorted({k.split("|")[5] for k in cmp if k.startswith(f"rq2|{key}|")})
            rel2 = {(a, x): (cmp.get(f"rq2|{key}|{a}|{x}") or {}).get("preference") for a in reps for x in theirs}
            rq2 = classify(reps, theirs, rel2) if reps and theirs and None not in rel2.values() else ""
            rows_c.append(dict(case=case, trace=t, learner=learner, phi_l=len(reps), rq1=rq1,
                               phi_b=len(theirs), phi_b_solutions="", rq2=rq2))


def pair_class(a, g):
    if a == "=" and g == "=":
        return "eq"
    if a in "<=" and g in "<=":
        return "L"
    if a in ">=" and g in ">=":
        return "R"
    return "inc"


rows_4 = []
for case in CASES:
    for learner in ("fastlas", "ilasp"):
        for i in range(5):
            for j in range(i + 1, 5):
                A, B = phi.get(f"{case}|{i}|{learner}", []), phi.get(f"{case}|{j}|{learner}", [])
                rs = [cmp.get(f"rq4|{case}|{learner}|{i}|{j}|{a}|{b}") for a in A for b in B]
                if not rs or None in rs:
                    continue
                cl = {pair_class(r["asm"], r["gar"]) for r in rs}
                c = "equivalent" if cl == {"eq"} else "weaker" if cl <= {"eq", "L"} or cl <= {"eq", "R"} else "incomparable"
                rows_4.append(dict(case=case, learner=learner, trace_i=i, trace_j=j, **{"class": c}))

for name, rows in (("searches.csv", rows_s), ("classes.csv", rows_c), ("rq4.csv", rows_4)):
    with open(f"{RES}/{name}", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["case", "learner", "trace_i", "trace_j", "class"])
        w.writeheader(); w.writerows(rows)
    print(f"{RES}/{name}: {len(rows)} rows")
