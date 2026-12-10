"""
Read-only (thesis session 10 Dec): the 6.2 prose numbers on memory and time shares, over the 55 published benchmarks and
over 60 with Arbiter. The loop is prose_numbers.py:107-128 copied unchanged (not imported: importing it imports
build_final.py, which rewrites out/), with build_final.py's run_dirs_exp / searches_tsv copied:
  per search with a time_median in searches.csv, every run with rc 0 and a log: memory = last PERFMEM cgroup_peak_mb;
  learning share = PERFSUM of the learner / the run's searches.tsv seconds; realisability share likewise;
  per-search median, then the median over searches.
Arbiter: rows62/out/searches.csv, runs main_r1..5 (logs/arbiter_<t>_<l>.log, searches.tsv).
Standalone: nothing is imported from build_final.py or prose_numbers.py.
With <out.tsv>, also writes one row per search (60 benchmarks x 2 learners, capped searches included) and checks that
the medians recomputed from that file equal the ones above.
    python3 rq3_60.py [<out.tsv>]
"""
import sys
import csv, os, re, statistics as st
T = "/vol/bitbucket/tg4018"
E = f"{T}/exp_2026-12-09_arbiter"
CASES = "amba colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated".split()
L = ("fastlas", "ilasp")


def exp(case):
    return "r11" if case in ("colorsort", "genbuf") else "r12"


def run_dirs_exp(case):
    if case == "arbiter":
        return [f"{E}/main_r{k}" for k in range(1, 6)]
    if case == "lift":
        return [f"{T}/exp_2026-12-02_lift_r{k}" for k in range(1, 6)]
    e = exp(case)
    return [f"{T}/exp_2026-12-01_{e}"] + [f"{T}/exp_2026-12-01_{e}_rep{k}" for k in range(1, 5)]


def searches_tsv(d):
    rows = {}
    for line in open(f"{d}/searches.tsv") if os.path.exists(f"{d}/searches.tsv") else []:
        f = line.rstrip("\n").split("\t")
        rows[(f[0], f[1], int(f[2]))] = dict(secs=float(f[5]), rc=int(f[6]), specs=int(f[7]))
    return rows


S = {(r["case"], int(r["trace"]), r["learner"]): r for r in csv.DictReader(open(f"{T}/paper_rows_2026-12-04/out/searches.csv"))}
S.update({(r["case"], int(r["trace"]), r["learner"]): r for r in csv.DictReader(open(f"{E}/rows62/out/searches.csv"))})
TSV = {}
mem, learn, real = {}, {}, {}
rows = []
for c in CASES + ["arbiter"]:
    for d in run_dirs_exp(c):
        TSV.setdefault(d, searches_tsv(d))
    for t in range(5):
        for l in L:
            in_rule = bool(S[(c, t, l)]["time_median"])
            ams, als, ars, nlog, nperf = [], [], [], 0, 0      # every run with a log, whatever its exit code
            for d in run_dirs_exp(c):
                p, run = f"{d}/logs/{c}_{t}_{l}.log", TSV[d].get((l, c, t))
                if not run or not os.path.exists(p):
                    continue
                txt = open(p, errors="replace").read()
                nlog += 1
                m = re.findall(r"PERFMEM .*?cgroup_peak_mb=([\d.]+)", txt)
                sums = {k: float(s) for k, s in re.findall(r"PERFSUM kind=(\w+) calls=\d+ cached=\d+ seconds=([\d.]+)", txt)}
                if m:
                    ams.append(float(m[-1]))
                if sums:
                    nperf += 1
                    als.append(sums.get(l, 0) / run["secs"]); ars.append(sums.get("realisability", 0) / run["secs"])
            if not in_rule:
                rows.append(dict(case=c, trace=t, learner=l, status=S[(c, t, l)]["status"], in_published_rule="no",
                                 runs_rc0_with_log=0, mem_peak_mb_median="", mem_peak_mb_max="", learning_share_median="",
                                 realisability_share_median="", runs_any_with_log=nlog,
                                 any_mem_peak_mb_median=f"{st.median(ams):.1f}" if ams else "no PERFMEM",
                                 any_mem_peak_mb_max=f"{max(ams):.1f}" if ams else "",
                                 any_learning_share_median=f"{st.median(als):.4f}" if als else "no PERFSUM",
                                 any_realisability_share_median=f"{st.median(ars):.4f}" if ars else "",
                                 learner_name="FastLAS" if l == "fastlas" else "ILASP"))
                continue
            ms, ls, rs = [], [], []
            for d in run_dirs_exp(c):
                p, run = f"{d}/logs/{c}_{t}_{l}.log", TSV[d].get((l, c, t))
                if not run or run["rc"] != 0 or not os.path.exists(p):
                    continue
                txt = open(p, errors="replace").read()
                m = re.findall(r"PERFMEM .*?cgroup_peak_mb=([\d.]+)", txt)
                sums = {k: float(s) for k, s in re.findall(r"PERFSUM kind=(\w+) calls=\d+ cached=\d+ seconds=([\d.]+)", txt)}
                if m:
                    ms.append(float(m[-1]))
                ls.append(sums.get(l, 0) / run["secs"]); rs.append(sums.get("realisability", 0) / run["secs"])
            if ms:
                mem[(c, t, l)] = st.median(ms)
            learn[(c, t, l)] = st.median(ls); real[(c, t, l)] = st.median(rs)
            rows.append(dict(case=c, trace=t, learner=l, status=S[(c, t, l)]["status"], in_published_rule="yes",
                             runs_rc0_with_log=len(ls), mem_peak_mb_median=f"{st.median(ms):.1f}" if ms else "no PERFMEM",
                             mem_peak_mb_max=f"{max(ms):.1f}" if ms else "", learning_share_median=f"{st.median(ls):.4f}",
                             realisability_share_median=f"{st.median(rs):.4f}", runs_any_with_log=nlog,
                             any_mem_peak_mb_median=f"{st.median(ams):.1f}" if ams else "no PERFMEM",
                             any_mem_peak_mb_max=f"{max(ams):.1f}" if ams else "",
                             any_learning_share_median=f"{st.median(als):.4f}" if als else "no PERFSUM",
                             any_realisability_share_median=f"{st.median(ars):.4f}" if ars else "",
                             learner_name="FastLAS" if l == "fastlas" else "ILASP"))
for label, keep in (("55 published", lambda k: k[0] != "arbiter"), ("60 with Arbiter", lambda k: True),
                    ("Arbiter only", lambda k: k[0] == "arbiter")):
    M = {k: v for k, v in mem.items() if keep(k)}
    LS = {k: v for k, v in learn.items() if keep(k)}
    RS = {k: v for k, v in real.items() if keep(k)}
    print(f"== {label}: searches with PERFMEM {len(M)}, median of per-search medians {round(st.median(M.values()))} MB; "
          f"> 10 GB: { {f'{k[0]} {k[1]} {k[2]}': round(v) for k, v in M.items() if v > 10240} }")
    print(f"   learning / realisability share, median over {len(LS)} searches: {round(100 * st.median(LS.values()), 1)}% / "
          f"{round(100 * st.median(RS.values()), 1)}%")
print("Arbiter per search (memory MB, learning %, realisability %):")
for k in sorted(k for k in mem if k[0] == "arbiter"):
    print("  ", k, round(mem[k]), round(100 * learn[k], 1), round(100 * real[k], 1))

if len(sys.argv) > 1:
    HEADER = """# 6.2 RQ3 memory and time shares, one row per search (60 benchmarks x 2 learners), written by rq3_60.py.
# Rules (prose_numbers.py:107-128, the published 6.2 numbers): a search enters the paper's medians iff it has a
# time_median in searches.csv (in_published_rule=yes); its runs are those with exit code 0 and a log
# (runs_rc0_with_log). Per run: memory = cgroup_peak_mb of the LAST PERFMEM line of the log; learning share =
# PERFSUM seconds of the search's learner (fastlas/ilasp) / the run's wall seconds in searches.tsv; realisability
# share = PERFSUM realisability seconds / the same. Per search: the median over its runs (mem_peak_mb_max = the
# largest run). Paper: the median over the searches with in_published_rule=yes of mem_peak_mb_median, of
# learning_share_median and of realisability_share_median; searches over 10 GB = mem_peak_mb_median > 10240.
# The any_* columns (not used by the paper) apply the same per-run formulas to EVERY run with a log, whatever its exit
# code, so that the capped / OOM searches show what their logs give ("no PERFMEM" / "no PERFSUM" when absent).
# Runs: build_final.py's run_dirs_exp (R11 ColorSort/GenBuf, R12 the rest, + rep1-4; Lift exp_2026-12-02_lift_r1-5);
# Arbiter exp_2026-12-09_arbiter/main_r1-5. Shares are fractions (0.447 = 44.7%).
"""
    cols = list(rows[0])
    with open(sys.argv[1], "w") as fh:
        fh.write(HEADER)
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[k]) for k in cols) + "\n")
    back = [dict(zip(cols, l.rstrip("\n").split("\t"))) for l in open(sys.argv[1]) if not l.startswith("#")][1:]
    use = [r for r in back if r["in_published_rule"] == "yes"]
    mm = [float(r["mem_peak_mb_median"]) for r in use if r["mem_peak_mb_median"] != "no PERFMEM"]
    print(f"file check: {len(back)} rows, {len(use)} in the rule, {len(mm)} with PERFMEM: memory median "
          f"{round(st.median(mm))} MB, > 10 GB {[(r['case'], r['trace'], r['learner'], r['mem_peak_mb_median']) for r in use if r['mem_peak_mb_median'] != 'no PERFMEM' and float(r['mem_peak_mb_median']) > 10240]}, "
          f"learning {round(100 * st.median(float(r['learning_share_median']) for r in use), 1)}%, "
          f"realisability {round(100 * st.median(float(r['realisability_share_median']) for r in use), 1)}%")
