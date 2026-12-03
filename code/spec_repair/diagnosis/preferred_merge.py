"""
The last line of Algorithm synthesisePreferredDegradations (journal
code/learning_rint_algorithm.tex, lines ogis_early_stop and ogis_end):

    return merge(filterPreferred(learnedSolutions))

* `filter_preferred` is Algorithm filterPreferred (code/filter_max_algorithm.tex):
  the union A* of ALL the assumption sets, paired with each of the strongest
  guarantee sets.
* `merge_specs` is Algorithm mergeSpecs (code/merge_rint_algorithm.tex): the
  union of the assumptions and of the guarantees; if that is unrealisable,
  trivialGD of it (code/trivial_gw_algorithm.tex).

Comparisons run under `config.COMPARISON_SEMANTICS` (TRUNCATED since 26 Nov).
"""
from copy import deepcopy
from functools import reduce
from typing import List, Optional, Sequence

from spec_repair.interfaces.ioracle import IOracle
from spec_repair.interfaces.ispecification import ISpecification
from spec_repair.ltl_types import GR1FormulaType
from spec_repair.util import perf


def find_minimal(specs: Sequence[ISpecification], formula_type: GR1FormulaType) -> List[ISpecification]:
    """
    Algorithm filter_minimal_formulas, over the formulas of one type: the
    strongest sets, one representative for each equivalence class.
    """
    minimal: List[ISpecification] = []
    for spec in specs:
        # Identical sets are equivalent, and ltlfilt need not say so.
        if any(_text(m, formula_type) == _text(spec, formula_type) for m in minimal):
            continue
        if any(m.implies(spec, formula_type) for m in minimal):
            continue        # dominated or duplicate
        minimal = [m for m in minimal if not (spec.implies(m, formula_type) and not m.implies(spec, formula_type))]
        minimal.append(spec)
    return minimal


def _text(spec: ISpecification, formula_type: GR1FormulaType) -> str:
    return spec.extract_sub_specification(lambda x: x["type"] == formula_type).to_str()


def filter_preferred(specs: Sequence[ISpecification]) -> List[ISpecification]:
    """
    Algorithm filter_preferred_specifications: the union A* of all the
    assumption sets, as in Theorem thm:most_preferred_assumption, paired with
    each of the strongest guarantee sets.

    The union is taken with `merge`, which keeps every distinct formula once.
    It is over all the sets, not only the strongest (`find_minimal`): the two
    unions are equivalent on truncated traces, but realisability can tell them
    apart. With G = {G(X !x -> X y), G(X !x -> X !y)}, the strongest of
    {G X x} and {G x} is {G x}, and <{G x}, G> is unrealisable, while
    <{G X x, G x}, G> is realisable (journal A.5, Example 2).
    """
    min_gars = find_minimal(specs, GR1FormulaType.GAR)
    # Only the assumptions are merged: `merge` compares every formula with every
    # other, and the guarantees would cost that for nothing (amba: 55 of each spec's 63).
    asms = [s.extract_sub_specification(lambda x: x["type"] == GR1FormulaType.ASM) for s in specs]
    asm_star = reduce(lambda a, b: a.merge(b), asms[1:], asms[0])
    preferred = []
    for gars in min_gars:
        g = gars.extract_sub_specification(lambda x: x["type"] == GR1FormulaType.GAR)
        preferred.append(_pair(asm_star, g))
    return preferred


def _pair(asm_star: ISpecification, g: ISpecification) -> ISpecification:
    """
    <A*, G'> with G' exactly as given. `merge` would drop a guarantee equivalent
    to another one of G' (genbuf's unnamed_guarantee_46, G((a & b) -> FALSE),
    next to an equivalent G(!(a & b))), and the guarantee set of a solution is
    not ours to shrink. Falls back to `merge` only if a name is on both sides.
    """
    import pandas as pd
    a_df, g_df = getattr(asm_star, "_formulas_df", None), getattr(g, "_formulas_df", None)
    if a_df is None or g_df is None or set(a_df["name"]) & set(g_df["name"]):
        return asm_star.merge(g)
    pair = deepcopy(asm_star)
    pair._formulas_df = pd.concat([a_df, g_df], ignore_index=True)
    return pair


def merge_specs(specs: Sequence[ISpecification], oracle: Optional[IOracle] = None) -> List[ISpecification]:
    """
    Algorithm mergeSpecs: the union of the assumptions and of the guarantees of
    `specs`, if it is realisable; otherwise trivialGD of that union, one
    specification per minimal hitting set of its unrealisable cores (each core
    minimised unless SPEC_REPAIR_MINIMISE_CORES=0).

    Prints one `MERGE` line and counts `merge_calls`, `merge_union_unrealisable`
    and `merge_trivial_gd_specs`.
    """
    from spec_repair.components.oracles.spectra_gr1_oracle import SpectraGR1Oracle
    from spec_repair.diagnosis.trivial_solution import get_all_trivial_solutions_guarantee_only
    if not specs:
        raise ValueError("merge needs at least one specification")
    oracle = oracle if oracle is not None else SpectraGR1Oracle()
    merged = reduce(lambda a, b: a.merge(b), specs[1:], specs[0])
    perf.count("merge_calls")
    if oracle.is_realisable(merged):
        print(f"MERGE inputs={len(specs)} union_unrealisable=0 trivial_gd_specs=0 outputs=1", flush=True)
        return [merged]
    out = get_all_trivial_solutions_guarantee_only(merged)
    perf.count("merge_union_unrealisable")
    perf.count("merge_trivial_gd_specs", len(out))
    print(f"MERGE inputs={len(specs)} union_unrealisable=1 trivial_gd_specs={len(out)} outputs={len(out)}",
          flush=True)
    return out


def merge_filter_preferred(specs: Sequence[ISpecification],
                           oracle: Optional[IOracle] = None) -> List[ISpecification]:
    """merge(filterPreferred(specs)), the result Algorithm synthesisePreferredDegradations returns."""
    return merge_specs(filter_preferred(specs), oracle=oracle)
