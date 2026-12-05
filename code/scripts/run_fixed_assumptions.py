#!/usr/bin/env python3
"""
Section 6.3, guarantee adaptation from fixed assumptions: the search for one target.

    python scripts/run_fixed_assumptions.py <case study> <trace> <assumption source .spectra> <out dir> [--theirs]

The intermediate specification is <A_fixed, G>: the assumptions of the source specification (a trivial
solution of the baseline, or, with --theirs, Buckworth et al.'s answer, read as compare_prior_work.py reads it)
and the original guarantees G of the case study. Algorithm 3 then runs only its guarantee loop from there
(OGISRepairOrchestrator.repair_from_fixed_assumptions). The learner and the other settings come from the
environment (experiments/settings.sh, SPEC_REPAIR_LEARNER). Writes <out dir>/intermediate.spectra and the
realisable candidates to <out dir>/final_specs/. experiments/run_fixed.sh runs this, the final step and the
comparisons.
"""
import argparse
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from main.bfs_repair_orchestrator_builder import BFSRepairOrchestratorBuilder, learner_from_env  # noqa: E402
from spec_repair.components.repair_data import RepairData  # noqa: E402
from spec_repair.diagnosis.preferred_merge import _pair  # noqa: E402
from spec_repair.enums import Learning  # noqa: E402
from spec_repair.ltl_types import GR1FormulaType  # noqa: E402
from spec_repair.model.spectra_specification import SpectraSpecification  # noqa: E402
from spec_repair.util.file_util import read_file_lines  # noqa: E402

CASES = os.path.join(REPO_ROOT, "input-files", "case-studies", "spectra", "case_study_3")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("trace", type=int)
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--theirs", action="store_true", help="the source is Buckworth et al.'s final.spectra")
    args = ap.parse_args()

    original = SpectraSpecification.from_file(os.path.join(CASES, args.case, "original.spectra"))
    trace = read_file_lines(os.path.join(CASES, args.case, f"violation_trace_{args.trace}.txt"))
    if args.theirs:
        import runpy
        argv, sys.argv = sys.argv, [sys.argv[0]]
        source = runpy.run_path(os.path.join(REPO_ROOT, "scripts", "compare_prior_work.py"),
                                run_name="cpw")["from_their_file"](args.source)
        sys.argv = argv
    else:
        source = SpectraSpecification.from_file(args.source)
    a_fixed = source.extract_sub_specification(lambda x: x["type"] == GR1FormulaType.ASM)
    g_orig = original.extract_sub_specification(lambda x: x["type"] == GR1FormulaType.GAR)
    i_spec = _pair(a_fixed, g_orig)

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "intermediate.spectra"), "w") as f:
        f.write(i_spec.to_str())
    repairer = (BFSRepairOrchestratorBuilder.syntactic()
                .enabling("INCLUDE_NEXT", "INCLUDE_PREV")
                .using_learner(learner_from_env())
                .using_search("ogis")
                .with_run_label(f"fixed assumptions / {args.case} / trace {args.trace}")
                .with_log_file(os.path.join(args.out, "log.txt"))
                .with_debug_dir(args.out)
                .build())
    repairer.repair_from_fixed_assumptions(
        original, RepairData(trace, counter_traces=[], learning_type=Learning.ASSUMPTION_WEAKENING), i_spec)
    print(f"{args.case} trace {args.trace}: {len(repairer.recorder.get_specs())} solution(s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
