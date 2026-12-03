#!/usr/bin/env python3
"""
The paper's comparisons, on the outputs of experiments/run_all.sh.

    python experiments/run_comparisons.py [--jobs N] [--buckworth DIR]

1. Phi_l per benchmark (case study, trace, learner): the distinct learned solutions over
   the five runs, one per equivalence class (equivalent assumptions and guarantees).
2. RQ1: every element of Phi_l against every trivial solution of the baseline.
3. RQ4: every element of Phi_l(t_i) against every element of Phi_l(t_j), same case study and learner.
4. RQ2, only with --buckworth DIR: Buckworth et al.'s answers, which this artifact does not
   include (see QUICKSTART.md). DIR/<case>_<trace>_<FastLAS|ILASP>[_<run>]/final.spectra.

Every comparison runs to a verdict. It first runs unreduced (scripts/compare_pair.py); if
that has no verdict within an hour it switches to the reduced comparison
(scripts/compare_reduced.py), which gives the same verdict on smaller formula sets, with no
time limit. Results are appended to results/comparisons.jsonl (resumable: done keys are skipped).
"""
import argparse
import glob
import itertools
import json
import os
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
CODE = os.path.join(ART, "code")
OUT = os.path.join(CODE, "tests", "test_files", "out")
RESULTS = os.path.join(ART, "results", "comparisons.jsonl")
CASES = "amba colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated".split()
RUNS = [f"run{k}" for k in range(1, 6)]
BASELINE_RUN = os.environ.get("BASELINE_RUN", "baseline")
PHASE1_SECONDS = 3600


def run(cmd, timeout):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=CODE, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return None
    line = [l for l in out.splitlines() if l.startswith("RESULT ")]
    return json.loads(line[-1][7:]) if line else None


def compare(left, right, right_theirs=False):
    """(result, method): unreduced first, the reduced comparison after an hour without a verdict."""
    if not right_theirs:
        r = run([sys.executable, "scripts/compare_pair.py", left, right], PHASE1_SECONDS)
        if r is not None:
            return r, "unreduced"
    r = run([sys.executable, "scripts/compare_reduced.py", left, right] + (["--right-theirs"] if right_theirs else []), None)
    return r, "reduced"


def finals(case, t, learner, run):
    tag = "_fastlas" if learner == "fastlas" else ""
    return sorted(glob.glob(f"{OUT}/case_study_3/{case}_trace{t}{tag}_ogis_{run}/preferred_merged_specs/*.spectra"))


def load_done():
    done = {}
    if os.path.exists(RESULTS):
        for l in open(RESULTS):
            r = json.loads(l)
            done[r["key"]] = r
    return done


def record(key, left, right, result, method, t0):
    rec = {"key": key, "left": os.path.relpath(left, ART), "right": os.path.relpath(right, ART),
           "result": result, "method": method, "seconds": round(time.time() - t0)}
    with open(RESULTS, "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def task(key, left, right, theirs=False):
    t0 = time.time()
    result, method = compare(left, right, theirs)
    return record(key, left, right, result, method, t0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--buckworth", help="directory of Buckworth et al.'s outputs (not included)")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    done = load_done()
    ex = ThreadPoolExecutor(args.jobs)

    # 1. Phi_l: classes of equivalent finals over the five runs (identical files need no check).
    phi = {}
    for case, t, learner in itertools.product(CASES, range(5), ("fastlas", "ilasp")):
        files = [f for r in RUNS for f in finals(case, t, learner, r)]
        pairs = [(a, b) for a, b in itertools.combinations(files, 2) if open(a).read() != open(b).read()]
        futs = {(a, b): ex.submit(task, f"phi|{case}|{t}|{learner}|{a}|{b}", a, b)
                for a, b in pairs if f"phi|{case}|{t}|{learner}|{a}|{b}" not in done}
        equiv = {(a, b): (done.get(f"phi|{case}|{t}|{learner}|{a}|{b}") or futs[(a, b)].result())["result"]["preference"] == "equiv"
                 for a, b in pairs}
        classes = []
        for f in files:
            for c in classes:
                if open(c[0]).read() == open(f).read() or equiv.get((c[0], f)):
                    c.append(f)
                    break
            else:
                classes.append([f])
        if classes:
            phi[f"{case}|{t}|{learner}"] = [c[0] for c in classes]
        print(f"Phi_l {case} t{t} {learner}: {len(files)} finals over {len(RUNS)} runs -> {len(classes)} class(es)", flush=True)
    json.dump(phi, open(os.path.join(ART, "results", "phi_l.json"), "w"), indent=1)

    # 2. RQ1 and 3. RQ4, and 4. RQ2 if Buckworth et al.'s outputs are supplied.
    jobs = []
    for key, reps in phi.items():
        case, t, learner = key.split("|")
        trivial = sorted(glob.glob(f"{OUT}/trivial_solutions/{BASELINE_RUN}/all/{case}_trace{t}/spec_*.spectra"))
        jobs += [(f"rq1|{key}|{a}|{x}", a, x, False) for a in reps for x in trivial]
        if args.buckworth:
            L = "FastLAS" if learner == "fastlas" else "ILASP"
            theirs = sorted(glob.glob(f"{args.buckworth}/{case}_{t}_{L}*/final.spectra"))
            jobs += [(f"rq2|{key}|{a}|{x}", a, x, True) for a in reps for x in theirs]
    for case, learner in itertools.product(CASES, ("fastlas", "ilasp")):
        for i, j in itertools.combinations(range(5), 2):
            for a in phi.get(f"{case}|{i}|{learner}", []):
                for b in phi.get(f"{case}|{j}|{learner}", []):
                    jobs.append((f"rq4|{case}|{learner}|{i}|{j}|{a}|{b}", a, b, False))
    jobs = [j for j in jobs if j[0] not in done]
    print(f"{len(jobs)} comparisons to run", flush=True)
    for rec in ex.map(lambda j: task(*j), jobs):
        print(rec["key"].split("|")[0], rec["method"], (rec["result"] or {}).get("preference"), rec["seconds"], "s", flush=True)
    print("all comparisons done:", RESULTS, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
