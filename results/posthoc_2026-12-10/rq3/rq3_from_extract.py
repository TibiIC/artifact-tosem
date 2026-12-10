"""
6.2 RQ3 memory and time shares from the artifact's extract alone (perf_lines.tsv.gz, written by rq3_extract.py):
the same rules and the same output as rq3_60.py (prose_numbers.py:107-128): a search enters the paper's medians iff its
SEARCH row has a time_median; per run with rc 0: memory = cgroup_peak_mb of the LAST PERFMEM line, learning share =
PERFSUM seconds of the learner / search_secs, realisability share likewise; median per search, then over searches.
    python3 rq3_from_extract.py perf_lines.tsv.gz [<out.tsv>]
"""
import collections, csv, gzip, re, statistics as st, sys
runs = collections.defaultdict(lambda: collections.OrderedDict())     # (c, t, l) -> {run: dict}
search = {}
order = []
for r in csv.DictReader(gzip.open(sys.argv[1], "rt"), delimiter="\t"):
    key = (r["case"], int(r["trace"]), r["learner"])
    if r["run"] == "0":
        m = re.match(r"SEARCH time_median=(\S*) status=(.*)", r["line"])
        search[key] = dict(time_median=m[1], status=m[2]); order.append(key)
        continue
    k = int(r["run"])
    if r["line"] == "RUN":
        runs[key][k] = dict(rc=int(r["rc"]), secs=float(r["search_secs"]), text=[])
    else:
        runs[key][k]["text"].append(r["line"])
# the header of rq3_per_search.tsv, as rq3_60.py writes it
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
mem, learn, real, rows = {}, {}, {}, []
for key in order:
    c, t, l = key
    in_rule = bool(search[key]["time_median"])
    ams, als, ars, nlog = [], [], [], 0
    ms, ls, rs = [], [], []
    for k, run in runs[key].items():
        txt = "\n".join(run["text"])
        nlog += 1
        m = re.findall(r"PERFMEM .*?cgroup_peak_mb=([\d.]+)", txt)
        sums = {kk: float(s) for kk, s in re.findall(r"PERFSUM kind=(\w+) calls=\d+ cached=\d+ seconds=([\d.]+)", txt)}
        if m:
            ams.append(float(m[-1]))
        if sums:
            als.append(sums.get(l, 0) / run["secs"]); ars.append(sums.get("realisability", 0) / run["secs"])
        if in_rule and run["rc"] == 0:
            if m:
                ms.append(float(m[-1]))
            ls.append(sums.get(l, 0) / run["secs"]); rs.append(sums.get("realisability", 0) / run["secs"])
    anys = dict(runs_any_with_log=nlog, any_mem_peak_mb_median=f"{st.median(ams):.1f}" if ams else "no PERFMEM",
                any_mem_peak_mb_max=f"{max(ams):.1f}" if ams else "",
                any_learning_share_median=f"{st.median(als):.4f}" if als else "no PERFSUM",
                any_realisability_share_median=f"{st.median(ars):.4f}" if ars else "",
                learner_name="FastLAS" if l == "fastlas" else "ILASP")
    if not in_rule:
        rows.append(dict(case=c, trace=t, learner=l, status=search[key]["status"], in_published_rule="no",
                         runs_rc0_with_log=0, mem_peak_mb_median="", mem_peak_mb_max="", learning_share_median="",
                         realisability_share_median="", **anys))
        continue
    if ms:
        mem[key] = st.median(ms)
    learn[key] = st.median(ls); real[key] = st.median(rs)
    rows.append(dict(case=c, trace=t, learner=l, status=search[key]["status"], in_published_rule="yes",
                     runs_rc0_with_log=len(ls), mem_peak_mb_median=f"{st.median(ms):.1f}" if ms else "no PERFMEM",
                     mem_peak_mb_max=f"{max(ms):.1f}" if ms else "", learning_share_median=f"{st.median(ls):.4f}",
                     realisability_share_median=f"{st.median(rs):.4f}", **anys))
for label, keep in (("55 published", lambda k: k[0] != "arbiter"), ("60 with Arbiter", lambda k: True)):
    M = [v for k, v in mem.items() if keep(k)]
    print(f"{label}: {len(M)} searches; memory median {round(st.median(M))} MB; > 10 GB "
          f"{ {f'{k[0]} {k[1]} {k[2]}': round(v) for k, v in mem.items() if keep(k) and v > 10240} }; "
          f"learning {round(100 * st.median(v for k, v in learn.items() if keep(k)), 1)}%, "
          f"realisability {round(100 * st.median(v for k, v in real.items() if keep(k)), 1)}%")
if len(sys.argv) > 2:
    cols = list(rows[0])
    with open(sys.argv[2], "w") as fh:
        fh.write(HEADER)
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[k]) for k in cols) + "\n")
