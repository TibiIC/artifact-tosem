#!/usr/bin/env python3
"""
The search of Algorithm 3 on any specification and violation trace, with the
settings of the benchmarks (tests/test_main/test_case_study_3.py).

    python scripts/adapt.py <spec .spectra> <trace .txt> <fastlas|ilasp> <output dir>

Writes <output dir>/final_specs/ (the realisable candidates), solution_order.tsv,
log.txt and status.txt. experiments/adapt.sh runs this and then the final step.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main.bfs_repair_orchestrator_builder import BFSRepairOrchestratorBuilder, search_from_env  # noqa: E402
from spec_repair.components.repair_data import RepairData  # noqa: E402
from spec_repair.enums import Learning  # noqa: E402
from spec_repair.model.spectra_specification import SpectraSpecification  # noqa: E402
from spec_repair.util.file_util import read_file_lines  # noqa: E402


def main(argv):
    if len(argv) != 4 or argv[2] not in ("fastlas", "ilasp"):
        print(__doc__, file=sys.stderr)
        return 2
    spec_path, trace_path, learner, out = (os.path.abspath(argv[0]), os.path.abspath(argv[1]),
                                           argv[2], os.path.abspath(argv[3]))
    os.makedirs(out, exist_ok=True)
    spec = SpectraSpecification.from_file(spec_path)
    trace = read_file_lines(trace_path)
    repairer = (BFSRepairOrchestratorBuilder.syntactic()
                .enabling("INCLUDE_NEXT", "INCLUDE_PREV")
                .using_learner(learner)
                .using_search(search_from_env())
                .with_run_label(f"{os.path.basename(spec_path)} / {os.path.basename(trace_path)}")
                .with_log_file(os.path.join(out, "log.txt"))
                .with_debug_dir(out)
                .build())
    repairer.repair_bfs(spec, RepairData(trace, counter_traces=[],
                                         learning_type=Learning.ASSUMPTION_WEAKENING))
    n = len(repairer.recorder.get_specs())
    print(f"{n} realisable candidate(s) in {out}/final_specs")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
