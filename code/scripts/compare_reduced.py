#!/usr/bin/env python3
"""
Compare two specifications' assumption and guarantee sets under the current
path semantics, with each set reduced first (evaluation only).

    python scripts/compare_reduced.py <left .spectra> <right .spectra> [--left-theirs] [--right-theirs] [--timeout S]

Per type: every formula translated and simplified by Spot
(reduced_comparison.translate_and_simplify), then the set reduced
(reduce_formulas), then /\\L => /\\R asked piece by piece (set_implies), both ways.
Prints one RESULT line (JSON): the relation per type ("<" left strictly stronger,
"=" equivalent, ">" right strictly stronger, "||" incomparable, "?" undecided),
the preference (left / right / equiv / incomparable / undecided), and the formula
counts before and after the reduction. Neither reduction changes a verdict.
"""
import argparse
import json
import os
import runpy
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from spec_repair.diagnosis.reduced_comparison import (reduce_formulas, set_implies, spot_formulas,  # noqa: E402
                                                      translate_and_simplify)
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


def relation(ab, ba):
    if ab is None or ba is None:
        if ab is False and ba is False:
            return "||"
        return "?"
    return {(True, True): "=", (True, False): "<", (False, True): ">", (False, False): "||"}[(ab, ba)]


def preference(ra, rg):
    if "?" in (ra, rg):
        return "undecided"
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
    ap.add_argument("--timeout", type=float, default=None, help="per ltlfilt check, seconds")
    args = ap.parse_args()
    t0 = time.time()
    left, right = load(args.left, args.left_theirs), load(args.right, args.right_theirs)
    rec = {"left": args.left, "right": args.right, "counts": {}}
    for kind, key in ((GR1FormulaType.ASM, "asm"), (GR1FormulaType.GAR, "gar")):
        lf = translate_and_simplify(spot_formulas(left, kind))
        rf = translate_and_simplify(spot_formulas(right, kind))
        lr = reduce_formulas(lf, translated=True, pairwise=False)
        rr = reduce_formulas(rf, translated=True, pairwise=False)
        rec["counts"][key] = {"left": [len(lf), len(lr.kept)], "right": [len(rf), len(rr.kept)]}
        # Progress, so a long comparison can be reported with its sizes before it ends.
        print(f"COUNTS {key} {json.dumps(rec['counts'][key])} after {time.time() - t0:.0f}s", flush=True)
        ab = set_implies(lr.kept, rr.kept, timeout=args.timeout, translated=True).holds
        print(f"IMPLIES {key} left=>right {ab} after {time.time() - t0:.0f}s", flush=True)
        ba = set_implies(rr.kept, lr.kept, timeout=args.timeout, translated=True).holds
        print(f"IMPLIES {key} right=>left {ba} after {time.time() - t0:.0f}s", flush=True)
        rec[key] = relation(ab, ba)
    rec["preference"] = preference(rec["asm"], rec["gar"])
    rec["seconds"] = round(time.time() - t0, 1)
    print("RESULT " + json.dumps(rec), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
