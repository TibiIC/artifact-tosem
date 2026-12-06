#!/usr/bin/env python3
"""
The final step of Algorithm 3, `merge(filterPreferred(learnedSolutions))`, over
the run's `final_specs/` (`spec_repair.diagnosis.preferred_merge`):

    1. filterPreferred       A* = the union of ALL the assumption sets, paired
                             with each strongest guarantee set (one per
                             equivalence class); writes preferred_specs/
    2. merge                 the union of those; trivialGD of it if it is
                             unrealisable; writes preferred_merged_specs/

    python scripts/filter_then_merge.py <run_dir> [--out <dir>]
"""
import argparse
import glob
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from spec_repair.diagnosis import core_minimisation  # noqa: E402
from spec_repair.diagnosis.preferred_merge import filter_preferred, merge_specs  # noqa: E402
from spec_repair.ltl_types import GR1FormulaType  # noqa: E402
from spec_repair.model.spectra_specification import SpectraSpecification  # noqa: E402
from spec_repair.util.file_util import write_to_file  # noqa: E402


def write_all(out, specs):
    os.makedirs(out, exist_ok=True)
    for i, spec in enumerate(specs):
        write_to_file(os.path.join(out, f"spec_{i}.spectra"), spec.to_str())


def load_solution(path):
    """
    The solution in `path`, or None with a warning if the file holds no complete
    specification: a search stopped at its time limit can leave its last file
    empty or cut off.
    """
    if os.path.getsize(path) == 0:
        print(f"warning: skipping {path}: empty file", file=sys.stderr, flush=True)
        return None
    with open(path) as f:
        if not f.read().rstrip().endswith(";"):
            # the parser drops an unfinished last formula silently, so a cut-off file can still parse
            print(f"warning: skipping {path}: cut off (does not end with ';')", file=sys.stderr, flush=True)
            return None
    try:
        spec = SpectraSpecification.from_file(path)
        has_guarantees = bool((spec._formulas_df["type"] == GR1FormulaType.GAR).any())
    except Exception as e:  # noqa: BLE001
        print(f"warning: skipping {path}: cannot be parsed ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
        return None
    if not has_guarantees:
        print(f"warning: skipping {path}: no guarantees", file=sys.stderr, flush=True)
        return None
    return spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--out", default=None, help="where to write the learned solutions")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.run_dir, "final_specs", "*.spectra")))
    print(f"stage 0  final specs on disk          {len(files)}", flush=True)
    if not files:
        return 1

    specs = []
    for f in files:
        spec = load_solution(f)
        if spec is not None:
            specs.append(spec)
    if len(specs) < len(files):
        print(f"stage 0  valid final specs            {len(specs)}", flush=True)
    if not specs:
        return 1
    by_text = {}
    for spec in specs:
        by_text.setdefault(spec.to_str(), spec)
    if len(by_text) < len(specs):
        print(f"stage 0a identical serialisations     {len(specs)} -> {len(by_text)}",
              flush=True)
        specs = list(by_text.values())

    preferred = filter_preferred(specs)
    df = preferred[0]._formulas_df
    n_asm = int((df["type"] == GR1FormulaType.ASM).sum())
    print(f"stage 1  filterPreferred              {len(preferred)}"
          f"   (|A*| = {n_asm} assumptions)", flush=True)
    write_all(os.path.join(args.run_dir, "preferred_specs"), preferred)
    print(f"         core minimisation in trivialGD: "
          f"{'on' if core_minimisation.enabled() else 'off'}", flush=True)
    merged = merge_specs(preferred)
    print(f"stage 2  merged                       {len(merged)}", flush=True)
    out = args.out or os.path.join(args.run_dir, "preferred_merged_specs")
    write_all(out, merged)
    print(f"         written to {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
