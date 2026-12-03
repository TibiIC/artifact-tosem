"""
Make every core that Punch returns minimal before the baseline uses it.

Syntech's `exploreAllCores`, through Punch, is not guaranteed to return minimal
unrealisable cores. The baseline (Algorithms 2-3) takes minimal hitting sets of
the cores, so a non-minimal core can make it remove more guarantees than needed.
Each returned set is therefore shrunk by deletion: one guarantee at a time, in
name order, it stays out if the rest is still unrealisable. Unrealisability is
monotone in the guarantees (dropping one can only make the specification easier
to realise), so the result is a minimal core: no single guarantee can be dropped,
and hence no subset is unrealisable.

A returned set that is realisable is not a core at all; it is dropped and
counted, never used. Each call prints one line,

    COREMIN returned=<n> not_unrealisable=<a> not_minimal=<b> removed=<k> sizes=<before>><after>,...

so a run's log says how many of Punch's cores were not minimal and by how much.
Every check is one Spectra realisability call, timed (and cached) as usual, so
the cost shows in the run's `PERF` lines.

`SPEC_REPAIR_MINIMISE_CORES=0` turns this off, to reproduce runs before it.
"""
import os
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Set, Tuple

_ENV = "SPEC_REPAIR_MINIMISE_CORES"


def enabled() -> bool:
    return os.environ.get(_ENV, "1").strip() != "0"


@dataclass
class MinimisedCore:
    returned: Set[str]
    core: Optional[Set[str]]  # None when the returned set was realisable, so not a core

    @property
    def removed(self) -> Set[str]:
        return set() if self.core is None else self.returned - self.core


def minimise_core(core: Iterable[str], realisable: Callable[[Set[str]], bool]) -> MinimisedCore:
    """`realisable(keep)`: is the specification with only the guarantees `keep` realisable?"""
    returned = set(core)
    if realisable(returned):
        return MinimisedCore(returned, None)
    kept = set(returned)
    for g in sorted(returned):
        if not realisable(kept - {g}):
            kept.discard(g)
    return MinimisedCore(returned, kept)


def minimise_cores(cores: Iterable[Iterable[str]], realisable: Callable[[Set[str]], bool]
                   ) -> Tuple[List[Set[str]], List[MinimisedCore]]:
    """The minimal cores, without duplicates, in the order first reached, and what was done to each."""
    results = [minimise_core(c, realisable) for c in cores]
    minimal: List[Set[str]] = []
    for r in results:
        if r.core is not None and r.core not in minimal:
            minimal.append(r.core)
    sizes = ",".join(f"{len(r.returned)}>{'x' if r.core is None else len(r.core)}" for r in results)
    print(f"COREMIN returned={len(results)} not_unrealisable={sum(r.core is None for r in results)} "
          f"not_minimal={sum(bool(r.removed) for r in results)} "
          f"removed={sum(len(r.removed) for r in results)} sizes={sizes or '-'}", flush=True)
    return minimal, results
