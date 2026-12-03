#!/usr/bin/env python3
"""
Compare two specifications under the truncated-path semantics (unreduced).

    python scripts/compare_pair.py <left .spectra> <right .spectra>

Prints one RESULT line (JSON): the relation of the assumption sets and of the
guarantee sets, and the preference.

Relations: "<" left strictly stronger (left ⪯⁻ right, not the converse),
"=" equivalent, ">" right strictly stronger, "||" incomparable.
Preference: "left" (left preferred), "right", "equiv", "incomparable".

This is the check run first for every comparison of the paper. If it gives no
verdict within an hour, experiments/run_comparisons.py switches to
scripts/compare_reduced.py, which gives the same verdict on smaller formula sets.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spec_repair import config  # noqa: E402
from spec_repair.ltl_types import GR1FormulaType, PathSemantics  # noqa: E402
from spec_repair.model.spectra_specification import SpectraSpecification  # noqa: E402

assert config.COMPARISON_SEMANTICS == PathSemantics.TRUNCATED


def text(s, t):
    return s.extract_sub_specification(lambda x: x["type"] == t).to_str()


def relation(a, b, t):
    if text(a, t) == text(b, t):
        return "="
    ab, ba = a.implies(b, t), b.implies(a, t)
    return {(True, True): "=", (True, False): "<", (False, True): ">", (False, False): "||"}[(ab, ba)]


def preference(ra, rg):
    if ra == "=" and rg == "=":
        return "equiv"
    if ra in "<=" and rg in "<=" and "||" not in (ra, rg):
        return "left"
    if ra in ">=" and rg in ">=" and "||" not in (ra, rg):
        return "right"
    return "incomparable"


def main() -> int:
    t0 = time.time()
    left, right = SpectraSpecification.from_file(sys.argv[1]), SpectraSpecification.from_file(sys.argv[2])
    ra, rg = relation(left, right, GR1FormulaType.ASM), relation(left, right, GR1FormulaType.GAR)
    print("RESULT " + json.dumps(dict(left=sys.argv[1], right=sys.argv[2], asm=ra, gar=rg,
                                      preference=preference(ra, rg), seconds=round(time.time() - t0, 1))), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
