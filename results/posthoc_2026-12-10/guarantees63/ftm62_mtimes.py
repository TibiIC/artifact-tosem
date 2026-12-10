"""
Read-only (thesis session 10 Dec, Table 10 caption "at most four minutes"): the 6.2 final step (filter_then_merge,
run_pp.py on the Mac at clean_544f783, 1-2 Dec) left no logs (final_logs* are empty, final_postproc.tsv is gone).
Its duration per run is reconstructed from file times of the outputs as synced to cmp_2026-12-02/data/final_in*:
run_pp.py processed the runs of one directory sequentially, so a run's final step ended at the newest file of its
preferred_merged_specs/ and started no earlier than the end of the run before it (upper bound = gap); stage 2
(merge) alone = newest merged file - newest preferred_specs file (lower bound on the whole step).
    python3 ftm62_mtimes.py <out.tsv>
"""
import glob, os, statistics, sys
D = "/vol/bitbucket/tg4018/cmp_2026-12-02/data"
rows = []
for base in sorted(glob.glob(f"{D}/final_in*")):
    rs = []
    for d in glob.glob(f"{base}/*"):
        m, p = f"{d}/preferred_merged_specs", f"{d}/preferred_specs"
        if not os.path.isdir(m):
            continue
        tm = max([os.path.getmtime(x) for x in glob.glob(f"{m}/*")] or [os.path.getmtime(m)])
        tp = max([os.path.getmtime(x) for x in glob.glob(f"{p}/*")] or [os.path.getmtime(p)]) if os.path.isdir(p) else None
        tf = max([os.path.getmtime(x) for x in glob.glob(f"{d}/final_specs/*")] or [0])
        rs.append((tm, tp, tf, os.path.basename(d), len(glob.glob(f"{d}/final_specs/*.spectra"))))
    rs.sort()
    for i, (tm, tp, tf, name, n) in enumerate(rs):
        rows.append(dict(dir=os.path.basename(base), run=name, n_final=n, end=tm,
                         gap_upper=round(tm - rs[i - 1][0], 1) if i else "",
                         stage2_lower=round(tm - tp, 1) if tp else "", final_specs_newest=tf))
with open(sys.argv[1], "w") as fh:
    fh.write("\t".join(rows[0]) + "\n")
    for r in rows:
        fh.write("\t".join(str(v) for v in r.values()) + "\n")
for b in sorted({r["dir"] for r in rows}):
    rr = [r for r in rows if r["dir"] == b]
    g = [r["gap_upper"] for r in rr if r["gap_upper"] != ""]
    s2 = [r["stage2_lower"] for r in rr if r["stage2_lower"] != ""]
    print(b, len(rr), "gap median %.0f max %.0f" % (statistics.median(g), max(g)), "stage2 median %.0f max %.0f" % (statistics.median(s2), max(s2)),
          "top gaps:", [(r["run"], r["gap_upper"], r["stage2_lower"]) for r in sorted(rr, key=lambda r: -(r["gap_upper"] or 0))[:3]])
