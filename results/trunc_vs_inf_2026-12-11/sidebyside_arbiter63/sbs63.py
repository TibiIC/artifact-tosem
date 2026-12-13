"""
Arbiter ILASP 6.3, side by side for Tibi (thesis session 11 Dec; read-only). Per search dir (run<k>_trivial_arbiter_<t>_ilasp):
  S         = the union over its preferred_merged_specs of the guarantee3_1- and guarantee4-owned formulas (as trunc63.py)
  contains  = the merged specs whose parsed guarantee set contains S
  same_r1t0 = that spec's guarantee set equal to r1t0's preferred_merged_specs/spec_0 (sets of trunc_eval-parsed formulas)
Per trace: md5 and parsed guarantees of the trivial spec_1 (one file per trace in punch_2026-12-10/all, read by all five
runs' compare_fixed), and whether each run's compare.log names that same file.
One-state witness [{!a, g1, !g2, !r1, !r2}] against every guarantee of the merged spec that contains S and of spec_1
(trunc_spot.holds_via_spot, truncated weak view, the comparison semantics).
    python3 sbs63.py <out.json>
"""
import glob, hashlib, json, os, sys
sys.path.insert(0, "/vol/bitbucket/tg4018/cmp_626_all/audit")
from trunc_eval import parse_spec, parse_formula
from trunc_spot import holds_via_spot
A = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter"
TRIV = f"{A}/base/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-10/all"
OUT = sys.argv[1]
owner = lambda n: next((g for g in ("guarantee1_1", "guarantee2_1", "guarantee3_1", "guarantee4") if n.startswith(g)), n)
gars = lambda p: [(owner(n), f) for k, n, f in parse_spec(p) if k == "gar"]
md5 = lambda p: hashlib.md5(open(p, "rb").read()).hexdigest()
ONE = (1, {"a": [False], "g1": [True], "g2": [False], "r1": [False], "r2": [False]})


def witness(fs):
    failing = [f for f in fs if not holds_via_spot(f, ONE)]
    return {"holds": not failing, "failing": failing}


ref = f"{A}/fixed/out/run1_trivial_arbiter_0_ilasp/preferred_merged_specs/spec_0.spectra"
REF = frozenset(parse_formula(f) for _, f in gars(ref))
res = {"reference": ref, "reference_size": len(REF), "searches": {}, "trivial_spec_1": {}}
for t in range(5):
    s1 = f"{TRIV}/arbiter_trace{t}/spec_1.spectra"
    g = gars(s1)
    logs = {}
    for k in range(1, 6):
        cl = f"{A}/fixed/out/run{k}_trivial_arbiter_{t}_ilasp/compare.log"
        logs[f"run{k}"] = (s1 in open(cl).read()) if os.path.exists(cl) else None
    res["trivial_spec_1"][f"t{t}"] = {"path": s1, "md5": md5(s1), "guarantees": [f for _, f in g],
                                      "named_in_compare_log": logs,
                                      "same_parsed_as_t0": frozenset(parse_formula(f) for _, f in g) ==
                                      frozenset(parse_formula(f) for _, f in gars(f"{TRIV}/arbiter_trace0/spec_1.spectra")),
                                      "witness": witness([f for _, f in g])}
    print("spec_1", t, json.dumps(res["trivial_spec_1"][f"t{t}"]), flush=True)
for k in range(1, 6):
    for t in range(5):
        d = f"{A}/fixed/out/run{k}_trivial_arbiter_{t}_ilasp"
        M = {os.path.basename(p): gars(p) for p in sorted(glob.glob(f"{d}/preferred_merged_specs/*.spectra"))}
        S = {parse_formula(f) for gs in M.values() for o, f in gs if o in ("guarantee3_1", "guarantee4")}
        hits = [m for m, gs in M.items() if S <= {parse_formula(f) for _, f in gs}]
        rows = []
        for m in hits:
            P = frozenset(parse_formula(f) for _, f in M[m])
            rows.append({"spec": m, "size": len(M[m]), "same_as_r1t0": P == REF,
                         "only_here": len(P - REF), "only_r1t0": len(REF - P),
                         "witness": witness([f for _, f in M[m]])})
        res["searches"][f"r{k}t{t}"] = {"merged": len(M), "S_size": len(S), "contains_S": rows}
        print(f"r{k}t{t}", json.dumps(res["searches"][f"r{k}t{t}"]), flush=True)
json.dump(res, open(OUT, "w"), indent=1)
