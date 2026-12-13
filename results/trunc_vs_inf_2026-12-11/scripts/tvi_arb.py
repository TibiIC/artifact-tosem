"""
Truncated vs infinite (thesis session 11 Dec; read-only): Arbiter 6.3 pairs for tvi.py, appended to <W>/pairs.jsonl and
<W>/units.json. One unit per search dir (fixed/out/run<k>_trivial_arbiter_<t>_<L>, post_ok and compare.jsonl present):
the pairs are compare_fixed's (e3dc1e59) records, every merged spec against every trivial spec_* of the trace; mode "gar"
(its preference_guarantees). Journal class = classify over those records' guarantee relations.
    python3 tvi_arb.py <W> <row name> <learner> <run,trace>...     e.g. arb63i ilasp 1,0
"""
import json, os, sys
sys.path.insert(0, "/vol/bitbucket/tg4018/rq2_lab")
from classify import classify  # noqa: E402
W, ROW, L, ST = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
E = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter/fixed/out"
GPREF = {"<": "left", "=": "equiv", ">": "right", "||": "incomparable"}
units = json.load(open(f"{W}/units.json"))
have = {u["unit"] for u in units}
with open(f"{W}/pairs.jsonl", "a") as pf:
    for kt in ST:
        k, t = kt.split(",")
        d = f"{E}/run{k}_trivial_arbiter_{t}_{L}"
        unit = f"arbiter_{t}_{L}|run{k}"
        if unit in have or not os.path.exists(f"{d}/post_ok") or not os.path.exists(f"{d}/compare.jsonl"):
            print("skip", unit, flush=True)
            continue
        recs = [json.loads(l) for l in open(f"{d}/compare.jsonl")]
        rel = {(r["learned"], r["baseline"]): GPREF[r["gar"]] for r in recs}
        ms, xs = sorted({r["learned"] for r in recs}), sorted({r["baseline"] for r in recs})
        for r in recs:
            pf.write(json.dumps(dict(row=ROW, unit=unit, ours=r["learned"], base=r["baseline"], base_theirs=False, mode="gar",
                                     j_asm=r["asm"], j_gar=r["gar"], j_pref=GPREF[r["gar"]])) + "\n")
        units.append(dict(row=ROW, unit=unit, mode="gar", ours=ms, base=xs, journal_class=classify(ms, xs, rel),
                          recomputed_class=classify(ms, xs, rel), merge_dir=d))
        print(unit, len(ms), len(xs), len(recs), classify(ms, xs, rel), flush=True)
json.dump(units, open(f"{W}/units.json.tmp", "w"), indent=1)
os.replace(f"{W}/units.json.tmp", f"{W}/units.json")
