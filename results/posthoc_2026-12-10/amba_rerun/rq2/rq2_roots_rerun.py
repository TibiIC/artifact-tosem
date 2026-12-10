"""
RQ2 over Buckworth et al.'s five runs (B4 + rep1-4), with the root-factored comparison (compare_roots.py), no time limit.

    python buckworth_phi.py <S> <wt_red> <workers> [cases...]

Per (case, trace, learner):
  1. Phi_b: his distinct answers over the five runs, up to equivalence (both ASM and GAR "=").
  2. Each distinct answer checked as a solution of our problem: realisable, admits the trace,
     original A => his A and original G => his G.
  3. Every final of ours (final step output) against every distinct answer.
His run times are recorded per run (not presented as time estimates: user, 12-02).
Writes buckworth_phi.jsonl, one record per (case, trace, learner); reruns skip done keys.
"""
import glob, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
S, R, WORKERS = sys.argv[1], sys.argv[2], int(sys.argv[3])
CASES = sys.argv[4:] or "amba colorsort elevator genbuf gyro minepump minepump_liveness pcar traffic_single traffic_updated".split()
DIRS = [f"{S}/cluster/exp_2026-12-09_buckworth_amba_r{k}" for k in range(1, 6)]   # AMBA rerun on the corrected input (12-09, option (a))
ORIG = f"{R}/input-files/case-studies/spectra/case_study_3"
OUT = f"{S}/rq2_amba_rerun.jsonl"   # AMBA rerun (12-10)
have = {json.loads(l)["key"] for l in open(OUT)} if os.path.exists(OUT) else set()


def cmp(left, right, lt, rt):
    cmd = [sys.executable, f"{R}/scripts/compare_roots.py", left, right] + (["--left-theirs"] if lt else []) + (["--right-theirs"] if rt else [])
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=R)
    line = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
    if not line:
        raise RuntimeError(f"{left} vs {right}: {p.stderr[-400:]}")
    return json.loads(line[0][7:])


def times(case, t, L):
    out = []
    for d in DIRS:
        for row in open(f"{d}/buckworth.tsv") if os.path.exists(f"{d}/buckworth.tsv") else []:
            f = row.rstrip("\n").split("\t")
            if f[:3] == [L, case, str(t)]:
                out.append({"dir": os.path.basename(d), "job": f[4], "seconds": float(f[5]), "rc": int(f[6]), "line": f[7] if len(f) > 7 else ""})
    return out


def one(task):
    case, t, learner = task
    L = "FastLAS" if learner == "fastlas" else "ILASP"
    key = f"{case}|{t}|{learner}"
    answers = [f"{d}/out/{case}_{t}_{L}/final.spectra" for d in DIRS if os.path.exists(f"{d}/out/{case}_{t}_{L}/final.spectra")]
    reps = []                      # [path, [indices of the runs it stands for]]
    for i, a in enumerate(answers):
        for r in reps:
            if cmp(r[0], a, True, True)["preference"] == "equiv":
                r[1].append(i); break
        else:
            reps.append([a, [i]])
    trace = f"{ORIG}/{case}/violation_trace_{t}.txt"
    phi = []
    for path, runs in reps:
        o = cmp(f"{ORIG}/{case}/original.spectra", path, False, True)
        p = subprocess.run([sys.executable, f"{S}/sol_check.py", R, path, trace], capture_output=True, text=True, cwd=R)
        sc = [l for l in p.stdout.splitlines() if l.startswith("SOLCHECK ")]
        if not sc:
            raise RuntimeError(f"solution check of {path}: {p.stderr[-400:]}")
        sc = json.loads(sc[0][9:]); realisable, admits = sc["realisable"], sc["admits_trace"]
        phi.append({"answer": path, "runs": runs, "realisable": realisable, "admits_trace": admits,
                    "orig_asm": o["asm"], "orig_gar": o["gar"],
                    "solution": None})
        p = phi[-1]
        p["solution"] = bool(p["realisable"] and p["admits_trace"] and o["asm"] in "<=" and o["gar"] in "<=")
    tag = "_fastlas" if learner == "fastlas" else ""
    # Phi_l (user 12-02): our distinct finals over our five runs, from phi_l.py.
    ours = [c["rep"] for c in json.load(open(f"{S}/phi_l.json")).get(key, [])]
    verdict = {"left": "ours_preferred", "right": "theirs_preferred", "equiv": "equivalent", "incomparable": "incomparable"}
    rq2 = [{"ours": o, "theirs": p["answer"], "verdict": verdict[(c := cmp(o, p["answer"], False, True))["preference"]],
            "pref": c["preference"], "asm": c["asm"], "gar": c["gar"], "counts": c["counts"]} for o in ours for p in phi]
    # RQ2's class (user 12-02): as RQ1, against the elements of Phi_b that are solutions of our problem.
    sys.path.insert(0, S)
    from classify import classify
    sols = [p["answer"] for p in phi if p["solution"]]
    rel = {(v["ours"], v["theirs"]): v["pref"] for v in rq2}
    rec = {"key": key, "runs": len(answers), "distinct": len(phi), "distinct_solutions": len(sols),
           "phi_l": len(ours), "rq2_class": classify(ours, sols, rel), "phi": phi, "rq2": rq2, "times": times(case, t, L)}
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(key, "runs", len(answers), "|Phi_b|", len(phi), "solutions", len(sols), "|Phi_l|", len(ours), rec["rq2_class"], flush=True)


sys.path.insert(0, R)
LEARNERS = os.environ.get("LEARNERS", "fastlas ilasp").split()
tasks = [(c, t, l) for c in CASES for t in map(int, os.environ.get('TRACES', '0 1 2 3 4').split()) for l in LEARNERS if f"{c}|{t}|{l}" not in have]
with ThreadPoolExecutor(WORKERS) as ex:
    list(ex.map(one, tasks))
print("all done", flush=True)
