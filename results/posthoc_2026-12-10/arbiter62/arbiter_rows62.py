"""
Arbiter, Section 6.2 rows (thesis session, 10 Dec; Arbiter as the 12th case study, approved 9 Dec). The published
row rules applied to Arbiter's wave A, unchanged:
  searches   build_final.py:150-185 (status/Unreal./Found from run 1's log and searches.tsv, times over the runs with
             rc 0, Sets = distinct canon_set over the five final_specs dirs, FastLAS only; NumT/baseline from
             base/baseline.tsv, punch_2026-12-10, artifact c80ad7f, 0.1 s); five-run columns as
             searches_runs_2026-12-09/searches_runs.py (unreal/found per run, medians, status per run)
  Phi_l      as phi_l.py / buckworth_phi.py: the merged solutions of the five runs (final_in_r<k>, final_step62.sh), run 1
             first, one representative per compare_roots preference "equiv" class
  RQ1        build_final.py:186-196: compare_roots preference of every Phi_l rep against every trivial solution, classify
  RQ2        rq2_roots_rerun.py's one(): Phi_b = his distinct answers over bw_r1-5 (preference "equiv"), each checked by
             sol_check.py (realisable, admits the trace) and original A => his A, original G => his G (compare_roots
             --right-theirs); class against the solutions
  RQ4        build_final.py:216-239: every pair of traces per learner, pair_class of every rep pair
  caches-off cmp_onoff_all.py: each caches-off run's canon_set against the five caches-on sets (equal / subset / other)
Comparisons: scripts/compare_roots.py of the artifact at c80ad7f (base/art/code), no time limit.
    python3 arbiter_rows62.py <outdir>       (cwd: base/art/code, base/art_env.sh sourced)
"""
import collections, csv, glob, json, os, re, statistics, subprocess, sys

E = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter"
R = os.getcwd()
S2 = "/vol/bitbucket/tg4018/rq2_amba_rerun_2026-12-10"          # sol_check.py, classify.py (= rq2_lab's)
sys.path.insert(0, S2)
from classify import classify  # noqa: E402
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
CASE, L2 = "arbiter", ("fastlas", "ilasp")
ORIG = f"{E}/inputs/arbiter"
TRIV = f"{E}/base/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-10/all"
SPEC_RE = re.compile(r"^(assumption|guarantee)\s*--\s*\S+\s*\n\s*(.+?);\s*$", re.M | re.S)
log = open(f"{OUT}/comparisons.jsonl", "a")


def cmp(left, right, lt=False, rt=False):
    cmd = [sys.executable, f"{R}/scripts/compare_roots.py", left, right] + (["--left-theirs"] if lt else []) + \
          (["--right-theirs"] if rt else [])
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=R)
    line = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
    if not line:
        raise RuntimeError(f"{left} vs {right}: {p.stderr[-400:]}")
    r = json.loads(line[0][7:])
    log.write(json.dumps({"left": left, "right": right, "left_theirs": lt, "right_theirs": rt, "result": r}) + "\n")
    log.flush()
    return r


def name(t, l):
    return f"arbiter_trace{t}{'_fastlas' if l == 'fastlas' else ''}_ogis_2026-12-10"


def spec(p):
    return frozenset((k, re.sub(r"\s+", "", f)) for k, f in SPEC_RE.findall(open(p).read()))


def canon_set(d):
    return frozenset(spec(p) for p in glob.glob(f"{d}/final_specs/*.spectra"))


def tsv(path, n=9):
    rows = {}
    for line in open(path) if os.path.exists(path) else []:
        f = line.rstrip("\n").split("\t")
        if len(f) >= 8:
            rows[(f[0].lower(), f[1], int(f[2]))] = dict(secs=float(f[5]), rc=int(f[6]), specs=int(f[7]), job=f[4])
    return rows


def log_info(path):
    p, oom = collections.defaultdict(float), False
    for line in open(path, errors="replace") if os.path.exists(path) else []:
        if line.startswith("PERFCOUNT "):
            k, v = line.split()[1].split("=", 1)
            p[k] = float(v)
        if "Out Of Memory" in line or "oom_kill" in line:
            oom = True
    return p, oom


def med(v):
    if not v:
        return ""
    m = statistics.median(v)
    return str(int(m)) if m == int(m) else f"{m:.1f}"


MAIN = [f"{E}/main_r{k}" for k in range(1, 6)]
OFF = [f"{E}/nocache_r{k}" for k in range(1, 6)]
base = {int(f[1]): f for f in (l.rstrip("\n").split("\t") for l in open(f"{E}/base/baseline.tsv"))}
srows, crows, rq4rows, offrows, prov, phi_all, rq2_all = [], [], [], [], [], {}, []
for t in range(5):
    trace = open(f"{ORIG}/violation_trace_{t}.txt").read()
    states = len(set(re.findall(r",(\d+),", trace)))
    triv = sorted(glob.glob(f"{TRIV}/arbiter_trace{t}/spec_*.spectra"))
    for l in L2:
        runs = [tsv(f"{d}/searches.tsv").get((l, CASE, t)) for d in MAIN]
        st, un, fo = [], [], []
        for d, run in zip(MAIN, runs):
            if run is None:
                st.append("-"); un.append(""); fo.append(""); continue
            perf, oom = log_info(f"{d}/logs/{CASE}_{t}_{l}.log")
            s = "OOM" if oom else "done" if run["rc"] == 0 else "cap" if run["rc"] in (124, 137) else f"rc={run['rc']}"
            st.append(s)
            un.append(str(int(perf["ogis_asm_unrealisable"] + perf["ogis_gar_candidates"] - perf["ogis_gar_solutions"]))
                      if perf and s != "OOM" else "")
            fo.append(str(run["specs"]) if s != "OOM" else "")
        times = [r["secs"] for r in runs if r and r["rc"] == 0]
        fdirs = [f"{E}/final_in_r{k}/{name(t, l)}" for k in range(1, 6)]
        sets = str(len({canon_set(d) for d in fdirs if os.path.isdir(f"{d}/final_specs")})) if l == "fastlas" else ""
        b = base[t]
        present = [x for x in st if x != "-"]
        srows.append(dict(case=CASE, trace=t, learner=l, states=states, status=st[0], unreal=un[0], found=fo[0],
                          runs=len(times), time_median=f"{statistics.median(times):.1f}" if times else "",
                          time_min=f"{min(times):.1f}" if times else "", time_max=f"{max(times):.1f}" if times else "",
                          sets=sets, numt=b[5], baseline_secs=b[3], baseline_status=b[7],
                          unreal_med=med([int(x) for x in un if x]), found_med=med([int(x) for x in fo if x]),
                          unreal_runs=",".join(x or "-" for x in un), found_runs=",".join(x or "-" for x in fo),
                          status_runs=",".join(st), n_runs=len(present), status_differs="yes" if len(set(present)) > 1 else ""))
        # Phi_l
        cands = [p for d in fdirs for p in sorted(glob.glob(f"{d}/preferred_merged_specs/*.spectra"))]
        reps = []
        for c in cands:
            for rep in reps:
                if cmp(rep["rep"], c)["preference"] == "equiv":
                    rep["members"].append(c); break
            else:
                reps.append({"rep": c, "members": [c]})
        key = f"{CASE}|{t}|{l}"
        phi_all[key] = reps
        ours = [r["rep"] for r in reps]
        # RQ1
        rel1 = {(a, x): cmp(a, x)["preference"] for a in ours for x in triv}
        rq1 = classify(ours, triv, rel1) if ours and triv else ""
        # RQ2
        L = "FastLAS" if l == "fastlas" else "ILASP"
        answers = [f"{E}/bw_r{k}/out/{CASE}_{t}_{L}/final.spectra" for k in range(1, 6)
                   if os.path.exists(f"{E}/bw_r{k}/out/{CASE}_{t}_{L}/final.spectra")]
        breps = []
        for i, a in enumerate(answers):
            for r in breps:
                if cmp(r[0], a, True, True)["preference"] == "equiv":
                    r[1].append(i); break
            else:
                breps.append([a, [i]])
        phi = []
        for path, rr in breps:
            o = cmp(f"{ORIG}/original.spectra", path, False, True)
            p = subprocess.run([sys.executable, f"{S2}/sol_check.py", R, path, f"{ORIG}/violation_trace_{t}.txt"],
                               capture_output=True, text=True, cwd=R)
            sc = json.loads([x for x in p.stdout.splitlines() if x.startswith("SOLCHECK ")][0][9:])
            phi.append({"answer": path, "runs": rr, "realisable": sc["realisable"], "admits_trace": sc["admits_trace"],
                        "orig_asm": o["asm"], "orig_gar": o["gar"],
                        "solution": bool(sc["realisable"] and sc["admits_trace"] and o["asm"] in "<=" and o["gar"] in "<=")})
        sols = [p["answer"] for p in phi if p["solution"]]
        rel2 = {(a, x): cmp(a, x, False, True)["preference"] for a in ours for x in sols}
        rq2c = classify(ours, sols, rel2) if ours and sols else ""
        rq2_all.append({"key": key, "runs": len(answers), "distinct": len(phi), "distinct_solutions": len(sols),
                        "phi_l": len(ours), "rq2_class": rq2c, "phi": phi,
                        "rq2": [{"ours": a, "theirs": x, "pref": v} for (a, x), v in rel2.items()]})
        crows.append(dict(case=CASE, trace=t, learner=l, phi_l=len(ours), rq1=rq1, phi_b=len(phi),
                          phi_b_solutions=len(sols), rq2=rq2c))
        prov.append(dict(case=CASE, trace=t, learner=l, provenance=f"wave A main_r1-5 (a125330), final_step62.sh, "
                         f"compare_roots c80ad7f; RQ1 rel {sorted(set(rel1.values()))}; RQ2 rel {sorted(set(rel2.values()))}"))
        # caches-off
        ons = [canon_set(d) for d in fdirs if os.path.isdir(f"{d}/final_specs")]
        for k, d in enumerate(OFF, 1):
            r = tsv(f"{d}/searches.tsv").get((l, CASE, t))
            if r is None:
                continue
            off = canon_set(f"{d}/SpecRepair/tests/test_files/out/case_study_3/{name(t, l)}")
            v = "equal" if any(off == s for s in ons) else ("subset" if any(off < s for s in ons) else "other") + \
                ("+cap" if r["rc"] == 124 else "")
            offrows.append(dict(run=f"r{k}", case=CASE, trace=t, learner=l, off_secs=f"{r['secs']:.1f}", off_rc=r["rc"],
                                off_n=len(off), on_n_per_run="/".join(str(len(s)) for s in ons), cache_off_vs_on=v))
        print(key, srows[-1]["status_runs"], "|Phi_l|", len(ours), "RQ1", rq1, "|Phi_b|", len(phi), "sol", len(sols),
              "RQ2", rq2c, flush=True)


def pair_class(a, g):
    if a == "=" and g == "=":
        return "eq"
    if a in "<=" and g in "<=":
        return "L"
    if a in ">=" and g in ">=":
        return "R"
    return "inc"


for l in L2:
    for i in range(5):
        for j in range(i + 1, 5):
            A = [r["rep"] for r in phi_all[f"{CASE}|{i}|{l}"]]
            B = [r["rep"] for r in phi_all[f"{CASE}|{j}|{l}"]]
            if not A or not B:
                continue
            cl = {pair_class(x["asm"], x["gar"]) for x in (cmp(a, b) for a in A for b in B)}
            c = "equivalent" if cl == {"eq"} else "weaker" if cl <= {"eq", "L"} or cl <= {"eq", "R"} else "incomparable"
            rq4rows.append(dict(case=CASE, learner=l, trace_i=i, trace_j=j, **{"class": c}))


def write(n, rows):
    with open(f"{OUT}/{n}", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)


write("searches.csv", srows); write("classes.csv", crows); write("rq4.csv", rq4rows)
write("provenance.csv", prov); write("cache_off_per_run.csv", offrows)
json.dump(phi_all, open(f"{OUT}/phi_l.json", "w"), indent=1)
with open(f"{OUT}/rq2_arbiter.jsonl", "w") as f:
    for r in rq2_all:
        f.write(json.dumps(r) + "\n")
print("written", len(srows), len(crows), len(rq4rows), len(offrows))
