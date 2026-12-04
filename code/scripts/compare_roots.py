#!/usr/bin/env python3
"""
Compare two specifications' assumption and guarantee sets under the current path
semantics, with the formulas they share factored out (evaluation only).

    python scripts/compare_roots.py <left .spectra> <right .spectra> [--left-theirs] [--right-theirs]

Per type and direction, /\\L => /\\R is asked piece by piece as /\\L => r, skipping each r
whose formula L already has, and stopping at the first piece that fails
(root_comparison.set_implies_by_roots). Each piece starts from the formulas of L with
r's root and adds only those that a counterexample shows are needed; a counterexample
that every formula of L accepts proves the piece fails. Exact, with no time limit.

Prints a PIECE line per check, and one RESULT line (JSON): the relation per type, the
preference, the formula counts, the pieces asked, the pieces skipped, and the number of
Spot calls.
"""
import argparse
import json
import os
import runpy
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from spec_repair.diagnosis import root_comparison  # noqa: E402
from spec_repair.diagnosis.reduced_comparison import translate_and_simplify  # noqa: E402
from spec_repair.ltl_types import GR1FormulaType  # noqa: E402
from spec_repair.model.spectra_specification import SpectraSpecification  # noqa: E402


def load(path, theirs):
    if not theirs:
        return SpectraSpecification.from_file(path)
    argv, sys.argv = sys.argv, [sys.argv[0]]
    try:
        return runpy.run_path(os.path.join(REPO_ROOT, "scripts", "compare_prior_work.py"),
                              run_name="cpw")["from_their_file"](path)
    finally:
        sys.argv = argv


def named_formulas(spec, kind):
    df = spec._formulas_df
    rows = df[df["type"] == kind]
    return [(n, f.to_str(formatter=f.spot_formatter)) for n, f in zip(rows["name"], rows["formula"])]


def relation(ab, ba):
    return {(True, True): "=", (True, False): "<", (False, True): ">", (False, False): "||"}[(ab, ba)]


def preference(ra, rg):
    if ra == "=" and rg == "=":
        return "equiv"
    if ra in ("<", "=") and rg in ("<", "="):
        return "left"
    if ra in (">", "=") and rg in (">", "="):
        return "right"
    return "incomparable"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("left")
    ap.add_argument("right")
    ap.add_argument("--left-theirs", action="store_true", help="the left file is Buckworth et al.'s final.spectra")
    ap.add_argument("--right-theirs", action="store_true", help="the right file is Buckworth et al.'s final.spectra")
    args = ap.parse_args()
    t0 = time.time()
    left, right = load(args.left, args.left_theirs), load(args.right, args.right_theirs)
    rec = {"left": args.left, "right": args.right, "counts": {}, "pieces": {}, "skipped": {}}
    for kind, key in ((GR1FormulaType.ASM, "asm"), (GR1FormulaType.GAR, "gar")):
        ln, rn = named_formulas(left, kind), named_formulas(right, kind)
        rec["counts"][key] = {"left": len(ln), "right": len(rn)}
        ls, rs = {f for _, f in ln}, {f for _, f in rn}
        if ls == rs:
            ab = ba = True
            rec["pieces"][key], rec["skipped"][key] = [0, 0], [len(rn), len(ln)]
        else:
            lt, rt = translate_and_simplify([f for _, f in ln]), translate_and_simplify([f for _, f in rn])
            root_comparison.spot_calls += 2
            lf = [(n, s, t) for (n, s), t in zip(ln, lt)]
            rf = [(n, s, t) for (n, s), t in zip(rn, rt)]
            verdicts, asked, skipped = [], [], []
            for a, b, direction in ((lf, rf, "left=>right"), (rf, lf, "right=>left")):
                def log(p, direction=direction):
                    print("PIECE " + json.dumps({"type": key, "direction": direction, "root": p.root,
                                                 "right": p.right, "holds": p.holds,
                                                 "sub": p.sub_size, "rounds": p.rounds, "seconds": round(p.seconds, 1),
                                                 "witness": p.witness, "fallback": p.fallback}), flush=True)
                res = root_comparison.set_implies_by_roots(a, b, log)
                verdicts.append(res.holds)
                asked.append(len(res.pieces))
                skipped.append(res.skipped)
            ab, ba = verdicts
            rec["pieces"][key], rec["skipped"][key] = asked, skipped
        rec[key] = relation(ab, ba)
        print(f"TYPE {key} {rec[key]} after {time.time() - t0:.0f}s", flush=True)
    rec["preference"] = preference(rec["asm"], rec["gar"])
    rec["spot_calls"] = root_comparison.spot_calls
    rec["seconds"] = round(time.time() - t0, 1)
    print("RESULT " + json.dumps(rec), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
