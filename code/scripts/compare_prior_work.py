#!/usr/bin/env python3
"""
Compare prior-work adaptations with this method's raw solutions, for one trace.

    python scripts/compare_prior_work.py <our final_specs dir> <violation trace> \
        <their run dir> [<their run dir> ...] [--json out.json]

Each of their run directories holds `final.spectra` (run_buckworth.py). Prints
one COMPARE line per run directory. See spec_repair.diagnosis.prior_work_comparison.
"""
import argparse
import glob
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from spec_repair.diagnosis.prior_work_comparison import admits_trace, compare, expand_response_patterns, tautologies
from spec_repair.model.spectra_specification import SpectraSpecification
from spec_repair.util.file_util import generate_temp_filename, read_file_lines, write_to_file, discard_temp_file
from spec_repair.wrappers.spectra_toolbox import is_realizable


def realisable(spec) -> bool:
    path = generate_temp_filename(ext=".spectra")
    write_to_file(path, spec.to_str(is_to_compile=True))
    try:
        return is_realizable(path, suppress=True)
    finally:
        discard_temp_file(path)


def from_their_file(path):
    with open(path) as f:
        expanded = expand_response_patterns(f.read())
    tmp = generate_temp_filename(ext=".spectra")
    write_to_file(tmp, expanded)
    try:
        return SpectraSpecification.from_file(tmp)
    finally:
        discard_temp_file(tmp)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ours")
    ap.add_argument("trace")
    ap.add_argument("theirs", nargs="+")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    ours = [SpectraSpecification.from_file(f)
            for f in sorted(glob.glob(os.path.join(args.ours, "*.spectra")))]
    trace = read_file_lines(args.trace)
    # The same check on our side: a solution with a formula equivalent to true has,
    # in effect, deleted that formula.
    ours_tautological = sum(bool(tautologies(s)) for s in ours)
    print(f"ours: {len(ours)} solution(s) in {args.ours}, {ours_tautological} with a tautology", flush=True)
    records = []
    for run in args.theirs:
        final = os.path.join(run, "final.spectra")
        rec = {"run": run, "ours": len(ours), "ours_with_tautology": ours_tautological}
        if not os.path.exists(final):
            rec["verdict"] = "no_output"
        else:
            b = from_their_file(final)
            rec["realisable"] = realisable(b)
            rec["admits_trace"] = admits_trace(b, trace)
            rec["tautologies"] = tautologies(b)
            c = compare(b, ours)
            rec["verdict"] = c.verdict
            for kind in ("equivalent", "ours_better", "theirs_better", "incomparable"):
                rec[kind] = c.count(kind)
        records.append(rec)
        print("COMPARE " + " ".join(f"{k}={v if not isinstance(v, list) else len(v)}"
                                    for k, v in rec.items()), flush=True)
    if args.json:
        with open(args.json, "w") as f:
            json.dump(records, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
