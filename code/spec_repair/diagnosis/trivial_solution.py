import os
import time
from copy import deepcopy
from typing import Any, Optional

from spec_repair.components.new_spec_encoder import get_violated_expression_names_of_type
from spec_repair.components.learners.optimising_final_spec_learner import OptimisingSpecLearner
from spec_repair.enums import Learning
from spec_repair.model.spectra_specification import SpectraSpecification
from spec_repair.ltl_types import GR1FormulaType, GR1TemporalType
from spec_repair.util.set_util import first_minimal_hitting_set, all_minimal_hitting_sets
from spec_repair.diagnosis import core_minimisation
from spec_repair.diagnosis.all_unrealisable_cores import _spectra_oracle, all_unrealisable_cores
from spec_repair.wrappers.spectra_toolbox import run_all_unrealisable_cores


def get_trivial_solution(spec: SpectraSpecification, violation_trace: list[str]) -> SpectraSpecification:
    """
    Generate a trivial solution for a given specification and violation trace.

    The function works by:
    1. Removing violated assumptions from the specification
    2. Finding unrealizable cores in the remaining specification
    3. Removing minimal set of guarantees to make spec realizable

    :param spec: The original specification to be modified
    :param violation_trace: Execution trace that violates the specification
    :return: Modified specification with removed assumptions and guarantees
    :raises ValueError: If spec or violation_trace is None
    """
    # Input validation
    if spec is None or violation_trace is None:
        raise ValueError("Specification and violation trace must not be None")

    # Step 1: Remove violated assumptions
    learner = OptimisingSpecLearner()
    violated_assumptions = get_violated_expression_names_of_type(
        learner.get_spec_violations(spec, violation_trace, [], Learning.ASSUMPTION_WEAKENING),
        'assumption'
    )
    print("Violated assumptions:", violated_assumptions)
    new_spec = spec.extract_sub_specification(
        lambda x: (x['type'] == GR1FormulaType.GAR) | (~x['name'].isin(violated_assumptions))
    )

    # Step 2: Find unrealizable cores
    unrealisable_cores = _minimal(new_spec, run_all_unrealisable_cores(new_spec.to_str(is_to_compile=True)))
    if not (unrealisable_cores):
        print("No unrealizable cores found, new spec actually realizable.")
        return new_spec

    # Step 3: Remove minimal set of guarantees
    guarantees_to_remove = first_minimal_hitting_set(_non_initial(new_spec, unrealisable_cores))
    print("Guarantees to remove:", guarantees_to_remove)
    trivial_spec = new_spec.extract_sub_specification(
        lambda x: (x['type'] == GR1FormulaType.ASM) | (~x['name'].isin(guarantees_to_remove))
    )

    return trivial_spec

def get_all_trivial_solution(spec: SpectraSpecification, violation_trace: list[str]) -> list[SpectraSpecification]:
    """
    Generate a trivial solution for a given specification and violation trace.

    The function works by:
    1. Removing violated assumptions from the specification
    2. Finding unrealizable cores in the remaining specification
    3. Removing minimal set of guarantees to make spec realizable

    :param spec: The original specification to be modified
    :param violation_trace: Execution trace that violates the specification
    :return: Modified specification with removed assumptions and guarantees
    :raises ValueError: If spec or violation_trace is None
    """
    # Input validation
    if spec is None or violation_trace is None:
        raise ValueError("Specification and violation trace must not be None")

    # Step 1: Remove violated assumptions
    learner = OptimisingSpecLearner()
    violated_assumptions = get_violated_expression_names_of_type(
        learner.get_spec_violations(spec, violation_trace, [], Learning.ASSUMPTION_WEAKENING),
        'assumption'
    )
    print("Violated assumptions:", violated_assumptions)
    new_spec = spec.extract_sub_specification(
        lambda x: (x['type'] == GR1FormulaType.GAR) | (~x['name'].isin(violated_assumptions))
    )

    return get_all_trivial_solutions_guarantee_only(new_spec)


def get_all_trivial_solutions_guarantee_only(
        new_spec: SpectraSpecification,
        cores: Optional[list[set]] = None,
        _seen: Optional[dict] = None,
) -> list[Any]:
    """
    Every trivialisation of `new_spec` that removes only guarantees.

    Syntech's `exploreAllCores` does not return every unrealisable core, and the
    ones it returns are not necessarily minimal, so removing a hitting set of
    them does not reliably yield a realisable specification. Hence the recheck:
    each candidate is verified, and any still-unrealisable one is trivialised
    again. That is inherent to the incomplete core enumeration, not something
    this function can assume away.

    Each returned core is first made minimal (`_minimal`), so a
    non-minimal core cannot make a hitting set remove more than it must.

    What it *can* avoid is doing the same expensive work twice:

    * **The cores are passed into the recursion**, so an unrealisable
      intermediate costs one core search, not two.
    * **No `list.remove` on specifications.** `SpectraSpecification.__eq__` is
      *semantic* equivalence via spot, so removing one candidate would run an
      LTL equivalence check against each of the others. The list is built by
      appending what survives.
    * **Results are memoised by specification text** across the recursion, since
      sibling branches routinely reach the same trivialisation by removing the
      same guarantees in a different order.

    Only the number of searches changes, not which solutions come back. It
    matters where a single core search takes minutes (ColorSort).
    """
    _seen = {} if _seen is None else _seen
    key = new_spec.to_str(is_to_compile=True)
    if key in _seen:
        return _seen[key]

    if cores is None:
        cores = _trivialgd_cores(new_spec)
    if not cores:
        _seen[key] = [new_spec]
        return [new_spec]

    trivial_specs: list[Any] = []
    for guarantees_to_remove in all_minimal_hitting_sets(_non_initial(new_spec, cores)):
        candidate = deepcopy(new_spec)
        for guarantee_to_remove in guarantees_to_remove:
            candidate.remove_formula(guarantee_to_remove)

        remaining = _trivialgd_cores(candidate)
        if remaining:
            trivial_specs.extend(
                get_all_trivial_solutions_guarantee_only(candidate, remaining, _seen))
        else:
            trivial_specs.append(candidate)

    _seen[key] = trivial_specs
    return trivial_specs


def _non_initial(spec: SpectraSpecification, cores: list[set]) -> list[set]:
    """
    Each core without the initial guarantees of `spec`, so that no hitting set removes one: initial formulas are
    never degraded. The minimal hitting sets of these are exactly the minimal hitting sets of `cores` that contain
    no initial guarantee. A core made only of initial guarantees would mean that the initial conditions alone are
    unrealisable, which the realisability of the original specification rules out.
    """
    initial = set(spec.filter(lambda x: (x['type'] == GR1FormulaType.GAR) & (x['when'] == GR1TemporalType.INITIAL))["name"])
    reduced = [set(c) - initial for c in cores]
    if any(not c for c in reduced):
        raise RuntimeError(f"An unrealisable core of initial guarantees only: {sorted(sorted(c) for c in cores if not set(c) - initial)}")
    return reduced


def _trivialgd_cores(spec: SpectraSpecification) -> list[set]:
    """
    The cores trivialGD hits, each made minimal (`_minimal`). Where they come from is
    SPEC_REPAIR_TRIVIALGD_CORES:

    * `punch` (default): Syntech's `exploreAllCores` (`run_all_unrealisable_cores`).
    * `marco`: MARCO (`all_unrealisable_cores`), every minimal core, Spectra realisability as the oracle.
      Punch's memoisation scans every subset it has checked on each lookup (see all_unrealisable_cores),
      which is where the 6.2.6 merges of the largest unions stay (AllCoresPunchAlgorithm.computeCoresWithBase).
    * `compare`: both, prints whether their minimal cores are the same, and continues with MARCO's.

    Only the enumeration changes: the hitting sets, the recheck and the recursion are the same for every
    setting. Prints one TRIVIALGD_CORES line per call (cores, seconds per method).
    """
    method = os.environ.get("SPEC_REPAIR_TRIVIALGD_CORES", "punch")
    if method not in ("punch", "marco", "compare"):
        raise ValueError(f"SPEC_REPAIR_TRIVIALGD_CORES={method!r}: punch, marco or compare")
    got, secs = {}, {}
    for m in (("punch", "marco") if method == "compare" else (method,)):
        t0 = time.perf_counter()
        raw = (run_all_unrealisable_cores(spec.to_str(is_to_compile=True)) if m == "punch"
               else all_unrealisable_cores(spec))
        got[m] = _minimal(spec, raw)
        secs[m] = time.perf_counter() - t0
    use = got["marco" if method != "punch" else "punch"]
    line = " ".join(f"{m}_seconds={secs[m]:.1f} {m}_cores={len(got[m])}" for m in got)
    if method == "compare":
        same = {frozenset(c) for c in got["punch"]} == {frozenset(c) for c in got["marco"]}
        line += f" same={int(same)}"
        if not same:
            line += f" punch={sorted(sorted(c) for c in got['punch'])} marco={sorted(sorted(c) for c in got['marco'])}"
    print(f"TRIVIALGD_CORES method={method} {line}", flush=True)
    return use


def _minimal(spec: SpectraSpecification, cores: list[set]) -> list[set]:
    """Punch's cores for `spec`, each made minimal (see spec_repair.diagnosis.core_minimisation)."""
    if not cores or not core_minimisation.enabled():
        return cores
    minimal, _ = core_minimisation.minimise_cores(cores, _spectra_oracle(spec))
    return minimal


def get_all_trivial_solutions_marco(
        spec: SpectraSpecification,
        violation_trace: list[str],
) -> list[SpectraSpecification]:
    """
    Every trivial solution, with the cores coming from our MARCO enumeration.

    Same result as `get_all_trivial_solution` and a separate function on
    purpose: the two differ in what they can assume about the cores they are
    given, and that changes the shape of the search rather than just its speed.

    `run_all_unrealisable_cores` calls Syntech's `exploreAllCores`, whose answer
    is neither complete nor guaranteed minimal, so removing a hitting set of it
    may leave a specification that is still unrealisable - hence the recheck and
    recursion in `get_all_trivial_solutions_guarantee_only`. It is also where
    genbuf stopped: fifteen hours at 100% CPU rescanning its own quadratic
    memoisation, which is why genbuf is the case study with no trivial solutions
    while the other eleven have theirs.

    `all_unrealisable_cores` returns *every* core and each one minimal, so a
    minimal hitting set of them intersects every core and the specification left
    behind is realisable by construction. Each candidate still gets one
    realisability check - a single Spectra call, not another enumeration -
    because that assumption is worth testing rather than trusting, and anything
    that fails it is reported rather than silently trivialised further.

    :raises RuntimeError: if a candidate is unrealisable, which would mean the
        core enumeration was incomplete after all.
    """
    if spec is None or violation_trace is None:
        raise ValueError("Specification and violation trace must not be None")

    learner = OptimisingSpecLearner()
    violated_assumptions = get_violated_expression_names_of_type(
        learner.get_spec_violations(spec, violation_trace, [], Learning.ASSUMPTION_WEAKENING),
        'assumption'
    )
    print("Violated assumptions:", violated_assumptions)
    new_spec = spec.extract_sub_specification(
        lambda x: (x['type'] == GR1FormulaType.GAR) | (~x['name'].isin(violated_assumptions))
    )

    # MARCO's cores are minimal by construction; they go through the same
    # minimisation as Punch's all the same (7637120), so its COREMIN line checks
    # that, and both baselines are made the same way.
    cores = _minimal(new_spec, all_unrealisable_cores(new_spec))
    print(f"Unrealisable cores: {len(cores)}")
    if not cores:
        # Removing the violated assumptions was enough on its own.
        return [new_spec]

    trivial_specs: list[SpectraSpecification] = []
    for guarantees_to_remove in all_minimal_hitting_sets(_non_initial(new_spec, cores)):
        candidate = deepcopy(new_spec)
        for guarantee_to_remove in guarantees_to_remove:
            candidate.remove_formula(guarantee_to_remove)
        if not _is_realisable(candidate):
            raise RuntimeError(
                "A minimal hitting set of the cores left an unrealisable "
                f"specification (removed {sorted(guarantees_to_remove)}); the "
                "core enumeration is incomplete.")
        trivial_specs.append(candidate)
    return trivial_specs


def _is_realisable(spec: SpectraSpecification) -> bool:
    """One Spectra realisability call on a specification held in memory."""
    from spec_repair.util.file_util import discard_temp_file, generate_temp_filename, write_to_file
    from spec_repair.wrappers.spectra_toolbox import is_realizable

    path = generate_temp_filename(ext=".spectra")
    write_to_file(path, spec.to_str(is_to_compile=True))
    try:
        verdict = is_realizable(path, suppress=True)
    finally:
        discard_temp_file(path)
    if verdict is None:
        raise RuntimeError("Spectra could not judge realisability of a candidate.")
    return verdict
