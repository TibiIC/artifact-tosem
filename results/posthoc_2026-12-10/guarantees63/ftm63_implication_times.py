"""
Read-only (thesis session 10 Dec): for every published 6.3 final step (the ftm results bench63.py counts: run 1-5 of each
target via runs626.ftm_result_path, rc 0), the ltl_implication / ltl_equivalence checks in its log
(<ftm queue>/ftm/logs/<id>.log, PERF kind=... seconds=...): count, total and slowest, by trivialGD cores (marco / punch).
    python3 ftm63_implication_times.py <fixed_runs.csv> <out.tsv>
"""
import collections, csv, json, os, re, sys
Q = "/vol/bitbucket/tg4018/cmp_626_all"; sys.path.insert(0, Q)
import runs626 as R
ids = sorted({f"{r['kind']}_{r['case']}_{r['trace']}_{r['learner']}" for r in csv.DictReader(open(sys.argv[1]))})
PERF = re.compile(r"^PERF kind=(ltl_implication|ltl_equivalence) seconds=([0-9.]+)")
rows = []
for rid in ids:
    for k in range(1, 6):
        fr = R.ftm_result_path(k, rid)
        res = json.load(open(fr)) if os.path.exists(fr) else None
        if not (res and res.get("rc") == 0):
            continue
        log = os.path.join(os.path.dirname(os.path.dirname(fr)), "logs", f"{rid}.log")
        t = collections.defaultdict(list)
        if os.path.exists(log):
            for l in open(log, errors="replace"):
                m = PERF.match(l)
                if m:
                    t[m[1]].append(float(m[2]))
        imp, eq = t["ltl_implication"], t["ltl_equivalence"]
        rows.append(dict(id=rid, run=k, cores=res.get("cores") or "punch", union=1 if res.get("trivialGD") else 0,
                         merge_line=res.get("merge_line", ""), ftm_seconds=res.get("seconds", ""),
                         log=log if os.path.exists(log) else "(missing)",
                         impl_n=len(imp), impl_total=round(sum(imp), 1), impl_max=round(max(imp, default=0), 1),
                         equiv_n=len(eq), equiv_total=round(sum(eq), 1), equiv_max=round(max(eq, default=0), 1)))
with open(sys.argv[2], "w") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter="\t"); w.writeheader(); w.writerows(rows)
for cores in ("marco", "punch"):
    rs = [r for r in rows if r["cores"] == cores]
    print(cores, "final steps:", len(rs), "union=1:", sum(r["union"] for r in rs), "missing logs:",
          sum(r["log"] == "(missing)" for r in rs),
          "max implication s:", max((r["impl_max"] for r in rs), default=0),
          "max equivalence s:", max((r["equiv_max"] for r in rs), default=0),
          "implication checks:", sum(r["impl_n"] for r in rs))
print("slowest 8 by impl_max:")
for r in sorted(rows, key=lambda r: -r["impl_max"])[:8]:
    print(" ", r["id"], r["run"], r["cores"], r["impl_n"], r["impl_total"], r["impl_max"], r["ftm_seconds"])
