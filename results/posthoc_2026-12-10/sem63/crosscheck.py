"""
Cross-check of the 6.3 semantic recount (sem63v2.py) with the published CLI scripts/compare_roots.py (c80ad7f), one
subprocess per pair (thesis session 10 Dec). Sampled, seed 10, from outv2/*.json Phi_l classes:
  same   = a member and its class representative (the recount says equivalent: expect both types "=");
  differ = representatives of two classes of the same search (the recount says not equivalent: expect a type not "=").
    python3 crosscheck.py <outv2 dir> <n_same> <n_differ> <workers> <out.jsonl>   (cwd: artifact code/, env sourced)
"""
import glob, json, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
OUTV2, NS, ND, W, OUT = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
random.seed(10)
same, differ = [], []
for f in sorted(glob.glob(f"{OUTV2}/*.json")):
    d = json.load(open(f))
    cl = d["phi_l_classes"]
    for c in cl:
        same += [(d["id"], m, c["rep"]) for m in c["members"] if m != c["rep"]]
    reps = [c["rep"] for c in cl]
    differ += [(d["id"], a, b) for i, a in enumerate(reps) for b in reps[i + 1:]]
pairs = [("same",) + p for p in random.sample(same, min(NS, len(same)))] + \
        [("differ",) + p for p in random.sample(differ, min(ND, len(differ)))]


def check(p):
    kind, rid, a, b = p
    out = subprocess.run([sys.executable, "scripts/compare_roots.py", a, b], capture_output=True, text=True).stdout
    res = [json.loads(l[7:]) for l in out.splitlines() if l.startswith("RESULT ")]
    rec = {"expect": kind, "id": rid, "left": a, "right": b, "result": res[0] if res else None}
    if res:
        both_eq = res[0]["asm"] == "=" and res[0]["gar"] == "="
        rec["agree"] = both_eq == (kind == "same")
    return rec


with ThreadPoolExecutor(W) as ex, open(OUT, "w") as fh:
    for rec in ex.map(check, pairs):
        fh.write(json.dumps(rec) + "\n"); fh.flush()
        print(rec["expect"], rec["id"], rec.get("agree"), rec["result"] and (rec["result"]["asm"], rec["result"]["gar"]),
              flush=True)
