"""
Read-only (thesis session 10 Dec): for the trivial-start 6.3 searches of Gyro and Lift, every RQ1 comparison
(cmp_626_all/results/c*.json, key rq1|<id>|...) in which the learned solution's guarantees are at least as strong as
the trivial solution's (gar relation "=" or "<": left => right), restricted to the merged solutions counted in Phi_l
(gar_keep63.py's selection), with the guarantees each one removes (by name, as gar_keep63.py) next to those the
trivial solution removes.
    python3 gar_keep63_rq1.py <fixed_runs.csv> <out.tsv>
"""
import collections, csv, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv, ARGS = [sys.argv[0], sys.argv[1], "/dev/null"], sys.argv
import gar_keep63 as K       # runs the main scan into /dev/null; reuses its helpers
Q = K.Q
phi = {}                      # learned path -> (id, canon)
for (kind, case, t, L), _ in K.runs.items():
    if kind != "trivial" or case not in ("gyro", "lift"):
        continue
    rid = f"{kind}_{case}_{t}_{L}"
    for k in range(1, 6):
        fr = K.R.ftm_result_path(k, rid)
        res = json.load(open(fr)) if os.path.exists(fr) else None
        if res and res.get("rc") == 0:
            for p in glob.glob(f"{res['dir']}/preferred_merged_specs/*.spectra"):
                if p not in K.NOINI:
                    phi[p] = (rid, K.canon(p))
rows = collections.defaultdict(lambda: collections.Counter())
seen = collections.defaultdict(set)
for f in glob.glob(f"{Q}/results/c*.json"):
    r = json.load(open(f))
    if not r["key"].startswith(("rq1|trivial_gyro", "rq1|trivial_lift")) or r["left"] not in phi or not r.get("result"):
        continue
    g = r["result"].get("gar")
    rid, c = phi[r["left"]]
    if (c, r["right"]) in seen[rid]:
        continue
    seen[rid].add((c, r["right"]))
    case = rid.split("_")[1]
    G = set(K.gn(f"{K.CS3L if case == 'lift' else K.CS3}/{case}/original.spectra"))
    lr = ",".join(K.kept_by(K.gn(r["left"]), G)[0]) or "(none)"
    tr = ",".join(K.kept_by(K.gn(r["right"]), G)[0]) or "(none)"
    rows[rid][(os.path.basename(r["right"]), tr, g, lr, "same" if lr == tr else "differs")] += 1
with open(ARGS[2], "w") as fh:
    fh.write("id\ttrivial\ttrivial_removes\tgar_rel\tlearned_removes\tsame_removed\tn_distinct_learned\n")
    for rid in sorted(rows):
        for (x, tr, g, lr, same), n in sorted(rows[rid].items()):
            fh.write(f"{rid}\t{x}\t{tr}\t{g}\t{lr}\t{same}\t{n}\n")
