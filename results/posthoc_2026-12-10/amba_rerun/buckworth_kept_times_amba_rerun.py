"""
AMBA RERUN variant (thesis session 10 Dec, for the artifact): buckworth_kept_times.py (12-09) unchanged except DIRS:
the five runs of Buckworth et al.'s tool on the corrected AMBA input (exp_2026-12-09_titus_input_amba, g40 kept
equivalent under TRUNCATED), exp_2026-12-09_buckworth_amba_r1..r5, AMBA only. Same categories and columns.
time = buckworth.tsv field 6, the wall of the srun step (timeout + python run_buckworth.py), date +%s.%N, 0.1 s.
Per run:
  kept        exit 0, final.spectra written, no "Timeout after" in its log: the answer counts in Phi_b (the
              unfinished rule as applied 12-09, rq2_failure_analysis_2026-12-09/unfinished_scan.py MODE=timeout)
    of which  kept_realisable (BUCKWORTH realizable=True) and kept_gave_up (realizable != True: his tool ended
              without a realisable answer, before its own timeout)
  timeout     exit 0, final.spectra written, "Timeout after" in its log: his own learning timeout, answer unfinished,
              left out of Phi_b
  limit       exit 124/137: the 1 h cap of the job
  oom / error / no_answer (exit 0 but no final.spectra)
    python3 buckworth_kept_times_amba_rerun.py <out.tsv>
"""
import collections, os, re, statistics as st, sys
T = "/vol/bitbucket/tg4018"
DIRS = [f"{T}/exp_2026-12-09_buckworth_amba_r{k}" for k in range(1, 6)]
LIFT = []
runs = collections.defaultdict(list)
for d in DIRS + LIFT:
    for row in open(f"{d}/buckworth.tsv"):
        f = row.rstrip("\n").split("\t")
        L, case, t = f[0], f[1], int(f[2])
        if (case == "lift") != (d in LIFT):
            continue
        secs, rc, line = float(f[5]), int(f[6]), f[7] if len(f) > 7 else ""
        log = open(f"{d}/logs/{case}_{t}_{L}.log", errors="replace").read()
        fin = os.path.exists(f"{d}/out/{case}_{t}_{L}/final.spectra")
        m = re.search(r"realizable=(\S+)", line)
        real = m[1] if m else "(no summary)"
        if rc == 0 and fin and "Timeout after" in log:
            cat = "timeout"
        elif rc == 0 and fin:
            cat = "kept_realisable" if real == "True" else "kept_gave_up"
        elif rc == 0:
            cat = "no_answer"
        elif rc in (124, 137):
            cat = "limit"
        elif "Out Of Memory" in log:
            cat = "oom"
        else:
            cat = "error"
        runs[(case, t, L.lower())].append(dict(dir=os.path.basename(d), secs=secs, cat=cat, real=real))


def mmm(v):
    return (f"{st.median(v):.1f}", f"{min(v):.1f}", f"{max(v):.1f}") if v else ("", "", "")


cols = ["case", "trace", "learner", "runs", "n_kept", "kept_median", "kept_min", "kept_max",
        "n_kept_realisable", "kept_realisable_median", "kept_realisable_min", "kept_realisable_max",
        "n_kept_gave_up", "kept_gave_up_secs", "n_timeout", "timeout_secs", "n_limit", "n_oom", "n_error", "n_no_answer",
        "all_runs"]
with open(sys.argv[1], "w") as fh:
    fh.write("\t".join(cols) + "\n")
    for (case, t, L), rs in sorted(runs.items()):
        assert len(rs) == 5, (case, t, L, len(rs))
        kept = [r["secs"] for r in rs if r["cat"].startswith("kept")]
        kr = [r["secs"] for r in rs if r["cat"] == "kept_realisable"]
        c = collections.Counter(r["cat"] for r in rs)
        fh.write("\t".join(map(str, [case, t, L, len(rs), len(kept), *mmm(kept), len(kr), *mmm(kr),
                                     c["kept_gave_up"], ",".join(f"{r['secs']:.1f}" for r in rs if r["cat"] == "kept_gave_up"),
                                     c["timeout"], ",".join(f"{r['secs']:.1f}" for r in rs if r["cat"] == "timeout"),
                                     c["limit"], c["oom"], c["error"], c["no_answer"],
                                     ";".join(f"{r['dir'].replace('exp_2026-', '')}:{r['secs']:.1f}:{r['cat']}" for r in rs)])) + "\n")
print(len(runs), "configurations")
