#!/usr/bin/env python3
r"""
Test (a) (13 Dec): is there a realisable R within U with /\R => /\x (x = spec_1 of the trace)? If so some MSS M
contains R, /\M => /\x, and with (ii) exact (no MSS equivalent to x) M is strictly stronger: class S.
    python decide_s.py <code dir (fixed/art/code)> <work dir> <ID> [<x name, default spec_1.spectra>]
R = for each guarantee r of x: the U formula equal to r (compare_roots' skip rule: same Spot or translated form), else
the sub-collection `sub` of U with which root_comparison's piece loop (implies_by_roots, same functions) proves
/\sub => r. Then Spectra on R (_spectra_oracle(U)) and compare_roots.py(R, x) itself as the confirmation.
"""
import contextlib, glob, io, json, os, re, runpy, sys, time
from functools import reduce
code, work, ID = sys.argv[1], sys.argv[2], sys.argv[3]
xname = sys.argv[4] if len(sys.argv) > 4 else "spec_1.spectra"
os.chdir(code); sys.path.insert(0, code)
from spec_repair.model.spectra_specification import SpectraSpecification
from spec_repair.ltl_types import GR1FormulaType
from spec_repair.diagnosis.all_unrealisable_cores import _spectra_oracle
from spec_repair.diagnosis import root_comparison as rc
from spec_repair.diagnosis.reduced_comparison import translate_and_simplify
from spec_repair.util.path_semantics import current_semantics
CR = os.path.join(code, "scripts", "compare_roots.py")
crm = runpy.run_path(CR, run_name="cr")
def cmp(m, x):
    argv, sys.argv = sys.argv, [CR, m, x]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try: runpy.run_path(CR, run_name="__main__")
            except SystemExit: pass
    finally: sys.argv = argv
    res = [l for l in buf.getvalue().splitlines() if l.startswith("RESULT ")]
    if not res: raise RuntimeError(f"comparison failed: {m} vs {x}")
    return json.loads(res[-1][7:])
def numbered(d): return sorted(glob.glob(os.path.join(d, "spec_*.spectra")), key=lambda p: int(re.findall(r"spec_(\d+)", p)[-1]))
t0 = time.time()
D = os.path.join(work, "decide", ID); os.makedirs(D, exist_ok=True)
U = reduce(lambda a, b: a.merge(b), [SpectraSpecification.from_file(f) for f in numbered(f"{work}/{ID}/preferred_specs")])
t = re.findall(r"arbiter_(\d)_", ID)[0]
xpath = f"{work}/baseline/arbiter_trace{t}/{xname}"
X = SpectraSpecification.from_file(xpath)
ln, rn = crm["named_formulas"](U, GR1FormulaType.GAR), crm["named_formulas"](X, GR1FormulaType.GAR)
lt, rt = translate_and_simplify([f for _, f in ln]), translate_and_simplify([f for _, f in rn])
names = rc.atoms(lt + rt + [current_semantics().within_domain("true")])
lroots = [rc.root(n) for n, _ in ln]
R, per_r = set(), []
for (rname, rs), rtr in zip(rn, rt):
    same = [ln[i][0] for i in range(len(ln)) if ln[i][1] == rs or lt[i] == rtr]
    if same:
        R.add(same[0]); per_r.append({"r": rname, "how": "in U", "implicant": [same[0]]}); continue
    sub = {i for i, k in enumerate(lroots) if k == rc.root(rname)}
    how = None
    while True:
        word = rc.counterexample([lt[i] for i in sorted(sub)], rtr)
        if word is None:
            how = "piece"; break
        word = rc.concrete(word, names)
        rej = set(rc.rejecting(lt, word))
        if rc.rejecting([rtr], word) != [0] or rej & sub:
            how = "fallback (all of U)"; sub = set(range(len(lt)))
            if rc.counterexample(lt, rtr) is not None: how = "U does not imply r"
            break
        if not rej:
            how = "U does not imply r"; break
        sub |= rej
    imp = sorted(ln[i][0] for i in sub)
    R |= set(imp)
    per_r.append({"r": rname, "how": how, "implicant": imp})
oracle = _spectra_oracle(U)
rep = {"id": ID, "x": xname, "U_guarantees": len(ln), "x_guarantees": len(rn), "R_size": len(R), "per_r": per_r}
rep["R_realisable"] = oracle(set(R))
rp = os.path.join(D, f"R_{xname}")
open(rp, "w").write(U.extract_sub_specification(lambda r: (r["type"] == GR1FormulaType.ASM) | (r["name"].isin(R))).to_str())
cr = cmp(rp, xpath); rep["R_vs_x_gar"] = cr["gar"]; rep["R_vs_x_asm"] = cr["asm"]
rep["verdict"] = "S" if rep["R_realisable"] and cr["gar"] in ("<", "=") else ("(a) inconclusive: R unrealisable" if not rep["R_realisable"] else "(a) inconsistent: R does not imply x")
rep["seconds"] = round(time.time() - t0)
print("DECIDE_S " + json.dumps(rep), flush=True)
