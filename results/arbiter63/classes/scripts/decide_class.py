#!/usr/bin/env python3
r"""
Exact class tests for one Arbiter FastLAS merge without the MSS enumeration (Tibi/thesis session 13 Dec):
    python decide_class.py <code dir (fixed/art/code)> <work dir> <ID>
U = the union as merge_specs builds it (numbered preferred specs, reduce(merge)); x = each kept trivial spec of the trace;
"=>" = compare_roots' gar implication (TRUNCATED, as compare_fixed). compare_roots.py itself runs every comparison
(in this process, runpy); Spectra decides realisability through _spectra_oracle(U), the oracle the merge uses.
 (i)  some MSS M with /\M => /\x needs U => g for every guarantee g of x (any M is a subset of U); compare_roots(U, x)
      asks /\U => g piece by piece and names the first g that fails.
 (ii) W = {g in U : x => g}; some MSS M has /\x => /\M iff M is a subset of W; if Spectra says W is realisable that
      holds iff W itself is an MSS (W realisable, W + h unrealisable for every h in U - W). Then W vs x: "=" or ">".
"""
import contextlib, glob, io, json, os, re, runpy, sys, time
from functools import reduce
code, work, ID = sys.argv[1], sys.argv[2], sys.argv[3]
os.chdir(code); sys.path.insert(0, code); sys.path.insert(0, os.path.join(code, "scripts"))
from spec_repair.model.spectra_specification import SpectraSpecification
from spec_repair.ltl_types import GR1FormulaType
from spec_repair.diagnosis.all_unrealisable_cores import _spectra_oracle
CR = os.path.join(code, "scripts", "compare_roots.py")
def cmp(m, x):
    argv, sys.argv = sys.argv, [CR, m, x]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try: runpy.run_path(CR, run_name="__main__")
            except SystemExit: pass
    finally: sys.argv = argv
    out = buf.getvalue().splitlines()
    res = [l for l in out if l.startswith("RESULT ")]
    if not res: raise RuntimeError(f"comparison failed: {m} vs {x}")
    pieces = [json.loads(l[6:]) for l in out if l.startswith("PIECE ")]
    return json.loads(res[-1][7:]), pieces
def numbered(d): return sorted(glob.glob(os.path.join(d, "spec_*.spectra")), key=lambda p: int(re.findall(r"spec_(\d+)", p)[-1]))
t0 = time.time()
D = os.path.join(work, "decide", ID); os.makedirs(D, exist_ok=True)
U = reduce(lambda a, b: a.merge(b), [SpectraSpecification.from_file(f) for f in numbered(f"{work}/{ID}/preferred_specs")])
upath = os.path.join(D, "U.spectra"); open(upath, "w").write(U.to_str())
gars = list(U.filter(lambda r: r["type"] == GR1FormulaType.GAR)["name"])
text = {n: f.to_str(formatter=f.spot_formatter) for n, f in zip(U._formulas_df["name"], U._formulas_df["formula"])}
oracle = _spectra_oracle(U)
def only(keep, tag):
    p = os.path.join(D, f"{tag}.spectra")
    open(p, "w").write(U.extract_sub_specification(lambda r: (r["type"] == GR1FormulaType.ASM) | (r["name"].isin(keep))).to_str())
    return p
t = re.findall(r"arbiter_(\d)_", ID)[0]
rep = {"id": ID, "trace": int(t), "U_guarantees": len(gars), "x": {}}
for x in sorted(glob.glob(f"{work}/baseline/arbiter_trace{t}/spec_*.spectra")):
    xr = {}
    r, pieces = cmp(upath, x)
    xr["asm_U_vs_x"] = r["asm"]
    # (i): left=U, right=x; the left=>right pieces are /\U => g for the guarantees g of x
    fail = [p for p in pieces if p["type"] == "gar" and p["direction"] == "left=>right" and not p["holds"]]
    xr["i_U_implies_x"] = r["gar"] in ("<", "=")
    xr["i_first_failing_g"] = fail[0]["right"] if fail else None
    # (ii)
    W = []
    for g in gars:
        rg, _ = cmp(x, only({g}, f"g_{g}"))
        if rg["gar"] in ("<", "="):          # left=x, right=U_g: x => g
            W.append(g)
    xr["W_size"] = len(W)
    xr["W_realisable"] = oracle(set(W))
    first_h = None
    if xr["W_realisable"]:
        for h in gars:
            if h not in W and oracle(set(W) | {h}):
                first_h = h; break
    xr["first_h_keeping_W_realisable"] = first_h and {"name": first_h, "formula": text.get(first_h)}
    xr["W_is_MSS"] = bool(xr["W_realisable"]) and first_h is None
    if xr["W_is_MSS"]:
        rw, _ = cmp(only(set(W), "W"), x)
        xr["W_vs_x_gar"] = rw["gar"]         # "=" equivalent, ">" x strictly stronger (overshoot)
    rep["x"][os.path.basename(x)] = xr
    print("PART " + json.dumps({"id": ID, "x": os.path.basename(x), **xr}), flush=True)
X = rep["x"]
exact = all(v["W_realisable"] for v in X.values())
noup = [k for k, v in X.items() if v["i_first_failing_g"] is not None]          # no MSS >= x
nodown = [k for k, v in X.items() if v["W_realisable"] and not v["W_is_MSS"]]   # no MSS <= x
over = [k for k, v in X.items() if v.get("W_vs_x_gar") == ">"]
if over and noup:
    cls = "overshoot"                     # some x has no MSS >= it (not S, not B) and some MSS is strictly below some x
elif noup and exact and not over and any(k in nodown for k in noup):
    cls = "failure"                       # not S/B, no overshoot anywhere (exact (ii) on every x), an x incomparable to all
else:
    cls = "undecided"
rep["class"] = cls; rep["seconds"] = round(time.time() - t0)
print("DECIDE " + json.dumps(rep), flush=True)
