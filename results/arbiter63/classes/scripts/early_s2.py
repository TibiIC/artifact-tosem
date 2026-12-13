#!/usr/bin/env python3
"""
Early-S test (Tibi 13 Dec) for Arbiter FastLAS merges, several searches per process:
    python early_s2.py <code dir (fixed/art/code)> <work dir> <ID>...
<work dir>/<ID>/preferred_specs/ and <work dir>/baseline/arbiter_trace<t>/spec_*.spectra are local copies.
For each kept baseline trivial spec x of the trace (compare_fixed's rule: assumptions "=" to the start's), look for a
preferred spec p with compare_roots' gar relation "<" (p's guarantees strictly stronger, truncated semantics, the
config default compare_fixed runs with). compare_roots.py itself does each comparison - run in this process with
runpy, the same code compare_fixed starts as a subprocess. With a witness for every kept x and the witness realisable
(Spectra), the MSS holding p's guarantees is "<" x too, so classify() gives success: "S confirmed". Else "not decided".
"""
import contextlib, glob, io, json, os, re, runpy, sys, time
code, work, ids = sys.argv[1], sys.argv[2], sys.argv[3:]
os.chdir(code)
sys.path.insert(0, code)
CR = os.path.join(code, "scripts", "compare_roots.py")
def cmp(m, x):
    argv, sys.argv = sys.argv, [CR, m, x]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try:
                runpy.run_path(CR, run_name="__main__")
            except SystemExit:
                pass
    finally:
        sys.argv = argv
    line = [l for l in buf.getvalue().splitlines() if l.startswith("RESULT ")]
    if not line:
        raise RuntimeError(f"comparison failed: {m} vs {x}")
    return json.loads(line[-1][7:])
def ngar(p): return len(re.findall(r"^\s*guarantee\b", open(p).read(), flags=re.M))
from spec_repair.wrappers.spectra_toolbox import is_realizable
for ID in ids:
    t0 = time.time()
    t = re.findall(r"arbiter_(\d)_", ID)[0]
    pref = sorted(glob.glob(f"{work}/{ID}/preferred_specs/spec_*.spectra"),
                  key=lambda p: (-ngar(p), int(re.findall(r"spec_(\d+)", p)[-1])))
    baseline = sorted(glob.glob(f"{work}/baseline/arbiter_trace{t}/spec_*.spectra"))
    witness, kept, n, left_out = {}, [], 0, []
    for x in baseline:
        asm = None
        for p in pref:
            r = cmp(p, x); n += 1
            if asm is None:
                asm = r["asm"]
                if asm != "=":
                    left_out.append(os.path.basename(x)); break
            if r["gar"] == "<":
                witness[x] = p; break
        if asm == "=":
            kept.append(x)
    real = {os.path.basename(witness[x]): is_realizable(witness[x], suppress=True) for x in kept if x in witness}
    ok = bool(kept) and all(x in witness and real.get(os.path.basename(witness[x])) is True for x in kept)
    print("VERDICT " + json.dumps({"id": ID, "trace": int(t), "verdict": "S confirmed" if ok else "not decided",
          "preferred": len(pref), "baseline": len(baseline), "kept": len(kept), "left_out": left_out,
          "witnesses": {os.path.basename(x): os.path.basename(p) for x, p in witness.items()},
          "no_witness": [os.path.basename(x) for x in kept if x not in witness],
          "witness_realisable": real, "comparisons": n, "seconds": round(time.time() - t0)}), flush=True)
