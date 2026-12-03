"""
Independent checks of the baseline's cores and trivial solutions.

The baseline (`trivial_solution.get_all_trivial_solution`) takes its cores from
Syntech's `exploreAllCores` through Punch, which returns neither every core nor
only minimal ones, so every core and every trivial solution is checked rather
than trusted, with one Spectra realisability
call per question and nothing taken from Punch except the sets it returned:

* a returned core C is a core when the guarantees C, with every assumption, are
  unrealisable, and minimal when dropping any one guarantee makes it realisable;
* the cores Punch missed are the minimal cores of the MARCO enumeration
  (`all_unrealisable_cores`) that it did not return;
* a trivial solution is valid when it is realisable, and locally minimal when
  restoring any one removed guarantee makes it unrealisable.

"Core" means what `all_unrealisable_cores` means: a set of guarantees,
unrealisable against all the assumptions of the specification at hand, which is
the original with its violated assumptions removed.
"""
from dataclasses import dataclass, field
from typing import Callable, Iterable, List, Set

from spec_repair.ltl_types import GR1FormulaType


@dataclass
class CoreCheck:
    core: Set[str]
    unrealisable: bool
    redundant: List[str] = field(default_factory=list)   # guarantees whose removal keeps it unrealisable

    @property
    def minimal(self) -> bool:
        return self.unrealisable and not self.redundant


@dataclass
class SolutionCheck:
    removed: Set[str]
    realisable: bool
    restorable: List[str] = field(default_factory=list)  # removed guarantees that can come back

    @property
    def locally_minimal(self) -> bool:
        return self.realisable and not self.restorable


def guarantee_names(spec) -> List[str]:
    return [row["name"] for _, row in spec._formulas_df.iterrows() if row["type"] == GR1FormulaType.GAR]


def check_cores(cores: Iterable[Set[str]], realisable: Callable[[Set[str]], bool]) -> List[CoreCheck]:
    """`realisable(keep)`: is the specification with only the guarantees `keep` realisable?"""
    checks = []
    for core in cores:
        core = set(core)
        unreal = not realisable(core)
        redundant = sorted(g for g in core if unreal and not realisable(core - {g}))
        checks.append(CoreCheck(core, unreal, redundant))
    return checks


def check_solutions(all_guarantees: Iterable[str], kept_sets: Iterable[Set[str]],
                    realisable: Callable[[Set[str]], bool]) -> List[SolutionCheck]:
    everything = set(all_guarantees)
    checks = []
    for kept in kept_sets:
        kept = set(kept)
        ok = realisable(kept)
        removed = everything - kept
        restorable = sorted(g for g in removed if ok and realisable(kept | {g}))
        checks.append(SolutionCheck(removed, ok, restorable))
    return checks


def missing_cores(returned: Iterable[Set[str]], every_minimal_core: Iterable[Set[str]]) -> List[Set[str]]:
    returned = [frozenset(c) for c in returned]
    return [set(c) for c in every_minimal_core if frozenset(c) not in returned]
