"""
Ablation of the unrealisable-core restriction in guarantee adaptation (opt-in, default off).

Guarantee adaptation reads the union of the unrealisable cores of the specification in three places:
the counter-play filter (`spectra_gr1_oracle.filter_counter_traces`), the guarantees of the learning task
and of its mode bias (`new_spec_encoder`), and the admissible deadlock completions
(`counter_trace.find_all_possible_deadlock_completion_assignments`). Each goes through its own
`get_unrealisable_core_expression_names`, which runs Spectra's `exploreAllCores`.

With `SPEC_REPAIR_GD_NO_CORES=1` those three helpers return every guarantee of the specification instead,
without calling Spectra: every counter-play survives the filter, every guarantee may be weakened (initial
guarantees still excepted by the encoder's own gate), and a deadlock completion is rejected only for breaking
an assumption. trivialGD (the baseline, and the final step's merge fallback) does not use these helpers and is
unchanged.
"""
import os
from typing import List

from spec_repair.ltl_types import GR1FormulaType


def enabled() -> bool:
    return os.environ.get("SPEC_REPAIR_GD_NO_CORES") == "1"


def all_guarantee_names(spec) -> List[str]:
    df = spec._formulas_df
    names = sorted(df.loc[df["type"] == GR1FormulaType.GAR, "name"].tolist())
    print(f"GD_NO_CORES guarantees={len(names)}", flush=True)
    return names
