"""
Where each 6.2.6 search result lives (thesis session 12-05), shared by queue_ftm626, rq3_626, paper_inputs and
lost_lines626.

Search rows: <exp>/results.tsv (appended by packed626.sbatch) plus <exp>/results/<id>.tsv (one file per search,
packed626c.sbatch); a later row of the same id wins.

Deadlock-fix reruns (Tibi 12-05, option i): dlfix_requeue.tsv lists (run, id, old exp, new exp) for every search of the
18 deadlock-completion targets that ran on the old completion code. For those, the old row is never used: the run's
result is the rerun's row in the new exp, and until it lands the search counts as not run. Their merges go to
ftm_rep<k>d and their comparisons carry the run label run<k>d, so no old result can be taken for a new one.

Merges with MARCO (Tibi 12-05: MARCO is the cores enumeration of trivialGD in every 6.3 merge; ftm_worker_m.py, each merge
in its own <queue>/merge/<id>/): runs 2-5 in ftm_rep<k>m (label run<k>m), reruns in ftm_rep<k>d (label run<k>d), run 1 in
ftm_rep1m (label run1m) for the targets in run1_marco.txt (gate output not identical to Punch's, or Punch never finished).
Every other run-1 merge keeps its Punch result in cmp_2026-12-02/ftm (gate: identical cores and merged specs).
The Punch merges of runs 2-5 (ftm_rep<k>, label run<k>) are kept on disk and no longer used.
"""
import glob, os
T = "/vol/bitbucket/tg4018"
C = f"{T}/cmp_626_all"
EXPS = {1: [f"{T}/exp_2026-12-02_fixed", f"{T}/exp_2026-12-03_fixed_lift"]}
for _k in range(2, 6):
    EXPS[_k] = [f"{T}/exp_2026-12-04_fixed_rep{_k}", f"{T}/exp_2026-12-04_fixed_lift_rep{_k}"]
REQ = {}
for _l in open(f"{C}/dlfix_requeue.tsv") if os.path.exists(f"{C}/dlfix_requeue.tsv") else []:
    _k, _i, _old, _new = _l.rstrip("\n").split("\t")
    REQ[(int(_k), _i)] = _new
DLFIX_EXPS = sorted(set(REQ.values()))
RUN1_MARCO = set(open(f"{C}/run1_marco.txt").read().split()) if os.path.exists(f"{C}/run1_marco.txt") else set()
# Found = valid final specs (Tibi 12-06): validity_all.sh / valid_final_specs.py over every 6.3 search dir; a file left
# empty or cut off by the 1 h cap is not a solution. Until the scan has run, the row's own count stands.
VALID = {}
if os.path.exists(f"{C}/validity_final_specs.jsonl"):
    import json as _json
    for _l in open(f"{C}/validity_final_specs.jsonl"):
        try:
            _r = _json.loads(_l)
            VALID[_r["dir"]] = _r["result"]
        except (ValueError, KeyError, TypeError):
            pass


def _valid(E, f):
    """the row with Found (field 9) = the number of valid final specs, where the scan says so"""
    v = VALID.get(f"{E}/out/{rid(f)}")
    if v is None or str(v["valid"]) == f[8]:
        return f
    return f[:8] + [str(v["valid"])]


def rid(f):
    """results row fields -> search id"""
    return f"{f[0]}_{f[2]}_{f[3]}_{f[1]}"


def rows(E):
    """{id: fields} of one exp dir: results.tsv lines, then results/<id>.tsv; 9 fields, later wins."""
    out = {}
    srcs = [f"{E}/results.tsv"] + sorted(glob.glob(f"{E}/results/*.tsv"))
    for p in srcs:
        for line in open(p, errors="replace") if os.path.exists(p) else []:
            f = line.rstrip("\n").split("\t")
            if len(f) == 9:
                out[rid(f)] = f
    return out


def effective(k):
    """{id: (exp, fields)} of run k, with the deadlock-fix reruns in place of the rows they supersede."""
    out = {}
    for E in EXPS[k]:
        for i, f in rows(E).items():
            if (f[2] == "lift") != ("lift" in E):        # run 1's old-Lift rows are superseded by the corrected Lift
                continue
            if (k, i) not in REQ:
                out[i] = (E, _valid(E, f))
    for (kk, i), E in REQ.items():
        if kk == k and i in (r := rows(E)):
            out[i] = (E, _valid(E, r[i]))
    return out


def requeued(k, i):
    return (k, i) in REQ


def label(k, i):
    """run label in comparison keys: run<k>d rerun, run<k>m MARCO merge, run1 run 1's kept Punch merge"""
    if (k, i) in REQ:
        return f"run{k}d"
    return "run1" if k == 1 and i not in RUN1_MARCO else f"run{k}m"


def ftm_queue(k, i):
    """merge queue dir of run k's search i (all MARCO, ftm_worker_m.py), or cmp_2026-12-02 for run 1's kept Punch merges"""
    if (k, i) in REQ:
        return f"{C}/ftm_rep{k}d"
    return f"{T}/cmp_2026-12-02" if k == 1 and i not in RUN1_MARCO else f"{C}/ftm_rep{k}m"


def run1_merge_finished(i):
    """the gate of runs 2-5 and of the reruns: run 1's merge of i finished (Punch kept, or MARCO)"""
    import json
    for q in (f"{T}/cmp_2026-12-02", f"{C}/ftm_rep1m", f"{C}/ftm_rep1d"):
        p = f"{q}/ftm/results/{i}.json"
        if os.path.exists(p) and json.load(open(p)).get("rc") == 0 and (q != f"{T}/cmp_2026-12-02" or i not in RUN1_MARCO):
            return True
    return False


def ftm_result_path(k, i):
    return f"{ftm_queue(k, i)}/ftm/results/{i}.json"


def all_exps():
    return [E for k in sorted(EXPS) if k > 1 for E in EXPS[k]] + DLFIX_EXPS


def concat(E):
    """<exp>/results_all.tsv: every row of rows(E), one per id (written atomically)."""
    r = rows(E)
    if not r:
        return 0
    tmp = f"{E}/.results_all.tsv.{os.getpid()}"
    with open(tmp, "w") as fh:
        for i in sorted(r):
            fh.write("\t".join(r[i]) + "\n")
    os.replace(tmp, f"{E}/results_all.tsv")
    return len(r)
