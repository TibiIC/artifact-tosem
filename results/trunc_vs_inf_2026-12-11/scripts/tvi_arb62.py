"""
Truncated vs infinite (thesis session 11 Dec; read-only): Arbiter 6.2 RQ2 failures (exp_2026-12-09_arbiter/rows62/out
classes.csv rq2=failure) for tvi.py, appended to <W>/pairs.jsonl and <W>/units.json as row 62rq2arb. Pairs = the
rq2_arbiter.jsonl record's ours x his solutions, with asm/gar from the compare_roots call of the same (left, right) in
comparisons.jsonl; mode "full" (compare_reduced.preference, as the record's pref).
    python3 tvi_arb62.py <W>
"""
import csv, json, os, sys
sys.path.insert(0, "/vol/bitbucket/tg4018/rq2_lab")
from classify import classify  # noqa: E402
W = sys.argv[1]
O = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter/rows62/out"
cmp = {}
for l in open(f"{O}/comparisons.jsonl"):
    r = json.loads(l)
    if r.get("result"):
        cmp[(r["left"], r["right"])] = (r["result"], r.get("right_theirs"))
units = json.load(open(f"{W}/units.json"))
have = {u["unit"] for u in units}
recs = {json.loads(l)["key"]: json.loads(l) for l in open(f"{O}/rq2_arbiter.jsonl")}
with open(f"{W}/pairs.jsonl", "a") as pf:
    for c in csv.DictReader(open(f"{O}/classes.csv")):
        if c["rq2"] != "failure":
            continue
        key = f"{c['case']}|{c['trace']}|{c['learner']}"
        if key in have:
            continue
        r = recs[key]
        sols = [p["answer"] for p in r["phi"] if p["solution"]]
        ours = sorted({v["ours"] for v in r["rq2"]})
        rel = {}
        for v in r["rq2"]:
            if v["theirs"] not in sols:
                continue
            res, th = cmp[(v["ours"], v["theirs"])]
            assert th and res["preference"] == v["pref"], (key, v)
            pf.write(json.dumps(dict(row="62rq2arb", unit=key, ours=v["ours"], base=v["theirs"], base_theirs=True, mode="full",
                                     j_asm=res["asm"], j_gar=res["gar"], j_pref=v["pref"])) + "\n")
            rel[(v["ours"], v["theirs"])] = v["pref"]
        cl = classify(ours, sols, rel)
        units.append(dict(row="62rq2arb", unit=key, mode="full", ours=ours, base=sols, journal_class=c["rq2"],
                          recomputed_class=cl, src=f"{O}/rq2_arbiter.jsonl"))
        print(key, len(ours), len(sols), c["rq2"], cl, flush=True)
json.dump(units, open(f"{W}/units.json.tmp", "w"), indent=1)
os.replace(f"{W}/units.json.tmp", f"{W}/units.json")
