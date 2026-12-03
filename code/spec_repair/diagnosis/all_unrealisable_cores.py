"""
Every minimal unrealisable core of a specification, computed here rather than by
Spectra.

An unrealisable core is a subset of the guarantees that is already unrealisable
against the assumptions; minimal means no proper subset of it is. Enumerating
all of them is the same problem as enumerating all MUSes (minimal unsatisfiable
subsets) of a constraint set, with "unrealisable" in place of "unsatisfiable",
so the MUS literature applies directly.

**Why not Spectra's.** `cores.SpectraToolbox.exploreAllCores` does compute this,
and for small specifications it is fast. Its memoisation is the problem:
`Checker$Memoize` keeps every previously-checked subset in two `SortedSet`s and
`lookupPos` walks the whole set calling `isSubset` on each entry, so a check
costs O(|memo| x n) and |memo| grows with every check, so on GenBuf it does
not return in practice: it rescans its own cache rather than computing cores.
It also returns neither all cores nor only minimal ones, which
`get_all_trivial_solutions_guarantee_only` has to compensate for with a recheck
loop.

**Algorithm: MARCO.** Keep the unexplored region as a *formula* over which
guarantees are selected, not as a list of subsets, and ask a solver for a
maximal unexplored seed. A realisable seed grows to a maximal realisable subset
and blocks everything below it; an unrealisable seed shrinks to a minimal core
and blocks everything above it. Each iteration removes a region rather than a
point, and the bookkeeping is a solver call rather than a linear scan.

* Liffiton, Previti, Malik, Marques-Silva, *Fast, flexible MUS enumeration*,
  Constraints 21(2), 2016. https://doi.org/10.1007/s10601-015-9183-0
* Reference implementation: https://github.com/liffiton/MARCO
* Liffiton, Sakallah, *Algorithms for computing minimal unsatisfiable subsets of
  constraints*, JAR 40(1), 2008 - CAMUS, the predecessor.
  https://doi.org/10.1007/s10817-007-9084-z
* Zeller, Hildebrandt, *Simplifying and isolating failure-inducing input*, IEEE
  TSE 28(2), 2002 - delta debugging, which is what Spectra's `ddmin` shrink step
  is. https://doi.org/10.1109/32.988498

On unrealisable cores for GR(1) specifically:

* Cimatti, Roveri, Schuppan, Tchaltsev, *Diagnostic information for
  realizability*, VMCAI 2008. https://doi.org/10.1007/978-3-540-78163-9_9
* Konighofer, Hofferek, Bloem, *Debugging formal specifications: a practical
  approach using model-based diagnosis and counterstrategies*, STTT 15(5-6),
  2013. https://doi.org/10.1007/s10009-011-0221-y
* Spectra: https://github.com/SpectraSynthesizer

The map solver is clingo, already a dependency, and every step is deterministic:
guarantee names are sorted, the seed is the lexicographically first among the
maximal models, and no randomness is involved anywhere. Two runs on the same
specification return the same cores in the same order.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Set

from spec_repair.ltl_types import GR1FormulaType
from spec_repair.util.asp_trace_util import run_clingo_raw
from spec_repair.util.file_util import discard_temp_file, generate_temp_filename, write_to_file

# A predicate over guarantee names: True when the specification restricted to
# exactly those guarantees (with all assumptions) is realisable.
RealisabilityOracle = Callable[[Set[str]], bool]

_MODEL_ATOM = re.compile(r"sel\(([^)]+)\)")


@dataclass
class CoreSearchStats:
    """What the search did, for reporting alongside the cores."""
    oracle_calls: int = 0
    seeds: int = 0
    cores: int = 0
    maximal_realisable: int = 0
    # Checks answered from a journal rather than the oracle, on a resumed run.
    replayed: int = 0

    def __str__(self) -> str:
        text = (f"{self.cores} core(s) from {self.seeds} seed(s), "
                f"{self.oracle_calls} realisability check(s), "
                f"{self.maximal_realisable} maximal realisable subset(s)")
        if self.replayed:
            text += f", {self.replayed} replayed from the journal"
        return text


@dataclass
class Enumeration:
    """
    Everything one MARCO run establishes about the subset lattice.

    The cores are what `enumerate` returns. The maximal realisable subsets fall
    out of the same run - a realisable seed is grown to one before it is used to
    block its own down-set. They
    are the strongest realisable conjunctions of the given names, which is what
    a merge wants: see `spec_repair.diagnosis.maximal_merging`.

    Both lists are complete only when the run finished. Stopping early leaves
    both partial, and a partial core set silently breaks the hitting-set
    argument the trivial-solution path depends on, so there is deliberately no
    way to bound the enumeration from here.
    """
    cores: List[Set[str]] = field(default_factory=list)
    maximal_realisable_subsets: List[Set[str]] = field(default_factory=list)
    stats: CoreSearchStats = field(default_factory=CoreSearchStats)


@dataclass
class AllUnrealisableCores:
    """
    MARCO over a realisability oracle.

    Constructed with the guarantee names and the oracle, so it knows nothing
    about Spectra, the JVM or specifications - which is what makes it testable
    without any of them.

    :param names: every guarantee that may appear in a core, in any order; they
        are sorted internally so the enumeration is reproducible.
    :param oracle: called with a set of guarantee names, returns whether that
        subset is realisable. Assumed *monotone*: adding guarantees can only
        make a specification less realisable. That is what lets a single core
        block all its supersets.
    :param journal: a JSONL file recording every oracle answer and every region
        blocked, appended to as the search goes. If it already exists the search
        resumes from it: the blocked regions are restored, so the map solver
        picks up exactly where it stopped, and the recorded answers replay any
        shrink or grow that was cut short. The caller names the file after the
        problem - the journal is only valid for the same oracle over the same
        names, and the names are checked on load.

        Resuming does not bound or truncate anything: the search still runs to
        an empty unexplored region, and a core or subset found before the kill
        is as valid after it. The result is the same complete set.
    """
    names: Sequence[str]
    oracle: RealisabilityOracle
    stats: CoreSearchStats = field(default_factory=CoreSearchStats)
    journal: Optional[str] = None
    _blocked_up: List[Set[str]] = field(default_factory=list, repr=False)
    _blocked_down: List[Set[str]] = field(default_factory=list, repr=False)

    def __post_init__(self):
        self._names = sorted(set(self.names))
        self._answers: Dict[frozenset, bool] = {}
        self._journal_cores: List[Set[str]] = []
        self._journal_subsets: List[Set[str]] = []
        if self.journal:
            self._load_journal()

    def _record(self, entry: dict) -> None:
        if not self.journal:
            return
        import json
        import os
        # One line per event, forced to disk: an oracle call costs seconds to
        # hours, so this is never the bottleneck, and a line lost to a kill is
        # a line of work lost.
        with open(self.journal, "a") as f:
            f.write(json.dumps(entry) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def _load_journal(self) -> None:
        import json
        import os
        if not os.path.exists(self.journal):
            self._record({"event": "start", "names": self._names})
            return
        with open(self.journal) as f:
            lines = f.read().splitlines()
        entries = []
        for number, line in enumerate(lines, 1):
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                # Only the last line can be half-written by a kill.
                if number != len(lines):
                    raise
        if not entries or entries[0].get("event") != "start" \
                or entries[0]["names"] != self._names:
            raise ValueError(f"journal {self.journal} is for a different set of names")
        for entry in entries[1:]:
            subset = set(entry.get("subset", []))
            if entry["event"] == "check":
                self._answers[frozenset(subset)] = entry["realisable"]
            elif entry["event"] == "core":
                self._blocked_up.append(subset)
                if subset not in self._journal_cores:
                    self._journal_cores.append(subset)
            elif entry["event"] == "realisable":
                self._blocked_down.append(subset)
                if entry.get("grown") and subset not in self._journal_subsets:
                    self._journal_subsets.append(subset)
        self.stats.cores = len(self._journal_cores)
        self.stats.maximal_realisable = sum(
            1 for e in entries if e["event"] == "realisable")
        self.stats.seeds = sum(1 for e in entries if e["event"] == "seed")
        print(f"         resuming core search from {self.journal}: "
              f"{len(self._journal_cores)} core(s), "
              f"{self.stats.maximal_realisable} realisable region(s), "
              f"{len(self._answers)} recorded answer(s)", flush=True)

    def _check(self, subset: Set[str]) -> bool:
        key = frozenset(subset)
        if key in self._answers:
            self.stats.replayed += 1
            return self._answers[key]
        self.stats.oracle_calls += 1
        answer = self.oracle(subset)
        self._answers[key] = answer
        self._record({"event": "check", "subset": sorted(subset), "realisable": answer})
        return answer

    def _map_program(self) -> str:
        """
        The unexplored region, as ASP.

        One choice atom per guarantee. Each core found forbids selecting all of
        it (blocking every superset); each maximal realisable subset forbids
        selecting nothing outside it (blocking every subset). Maximising the
        selection makes the seed maximal, which is what makes an unrealisable
        seed shrink to a core quickly.
        """
        lines = [f"g({_atom(n)})." for n in self._names]
        lines.append("{ sel(G) } :- g(G).")
        for core in self._blocked_up:
            body = ", ".join(f"sel({_atom(n)})" for n in sorted(core))
            lines.append(f":- {body}.")
        for mss in self._blocked_down:
            outside = [n for n in self._names if n not in mss]
            if not outside:
                # Everything is realisable together: nothing left unexplored.
                lines.append(":- #true.")
                continue
            body = ", ".join(f"not sel({_atom(n)})" for n in sorted(outside))
            lines.append(f":- {body}.")
        lines.append("#maximize { 1,G : sel(G) }.")
        lines.append("#show sel/1.")
        return "\n".join(lines) + "\n"

    def _next_seed(self) -> Optional[Set[str]]:
        """A maximal unexplored subset, or None when the region is empty."""
        program = self._map_program()
        path = generate_temp_filename(ext=".lp")
        write_to_file(path, program)
        try:
            output = run_clingo_raw(path, n_models=0)
        finally:
            discard_temp_file(path)
        if "UNSATISFIABLE" in output:
            return None
        # With #maximize, clingo prints improving models in order; the last is
        # optimal. Taking the last keeps the seed maximal and deterministic.
        models = [line for line in output.splitlines() if "sel(" in line]
        if not models:
            # No `sel` atoms is the *empty* selection, which is a real seed
            # whenever the program is satisfiable - it is the maximal subset
            # left once every singleton has been blocked, and growing it is how
            # the empty maximal realisable subset gets recorded. Optimisation
            # makes clingo report "OPTIMUM FOUND" rather than "SATISFIABLE", so
            # both count.
            satisfiable = "OPTIMUM FOUND" in output or "SATISFIABLE" in output
            return set() if satisfiable else None
        self.stats.seeds += 1
        self._record({"event": "seed"})
        return {_unatom(m) for m in _MODEL_ATOM.findall(models[-1])}

    def _shrink_to_core(self, seed: Set[str]) -> Set[str]:
        """
        Remove guarantees while the subset stays unrealisable.

        Deletion in blocks, halving the block size, finishing with a pass of
        single deletions. Every step only ever drops elements when what is left
        is *still* unrealisable, and the final block-of-one pass leaves nothing
        removable, so the result is a minimal core exactly as the plain scan's
        was - this changes how many questions get asked, not which answer comes
        back.

        One oracle call per element is fine for guarantee-sized seeds, but the
        directed merge shrinks seeds of a thousand variants, where a linear scan
        costs a thousand checks per core.

        * Zeller, Hildebrandt, *Simplifying and isolating failure-inducing
          input*, IEEE TSE 28(2), 2002. https://doi.org/10.1109/32.988498
        """
        core = set(seed)
        block = max(1, len(core) // 2)
        while True:
            names = sorted(core)
            index = 0
            while index < len(names):
                chunk = set(names[index:index + block])
                candidate = core - chunk
                if candidate and not self._check(candidate):
                    core = candidate
                    names = sorted(core)
                    index = 0          # same block size, from the top
                else:
                    index += block
            if block == 1:
                return core
            block = max(1, block // 2)

    def _grow_to_maximal(self, seed: Set[str], progress_every: float = 0.0) -> Set[str]:
        """
        Add guarantees while the subset stays realisable.

        One oracle call per name, so on a large element set this is where the
        time goes - and the enumeration loop only reports between seeds, so
        without a line from here a run can look dead for hours while working.
        """
        import time
        grown = set(seed)
        last = time.time()
        for index, name in enumerate(self._names):
            if progress_every and time.time() - last >= progress_every:
                last = time.time()
                print(f"         growing: {index}/{len(self._names)} considered, "
                      f"{len(grown)} kept", flush=True)
            if name in grown:
                continue
            candidate = grown | {name}
            if self._check(candidate):
                grown = candidate
        return grown

    def enumerate(self, progress_every: float = 60.0) -> List[Set[str]]:
        """Every minimal unrealisable core - `enumerate_all().cores`."""
        return self.enumerate_all(progress_every=progress_every).cores

    def enumerate_all(self, progress_every: float = 60.0,
                      grow: bool = True) -> Enumeration:
        """
        Every minimal unrealisable core and every maximal realisable subset.

        Terminates because each iteration blocks a region of the subset lattice
        that no later seed can revisit, and the lattice is finite. How long that
        takes is bounded by the *number* of cores, not by the cost of a single
        realisability check, so a specification with a cheap oracle can still
        run for hours - which is why it reports progress rather than going
        silent. `progress_every` is in seconds; 0 turns the reporting off.
        """
        import time
        # Whatever a journal already established; empty on a fresh search.
        cores: List[Set[str]] = list(self._journal_cores)
        subsets: List[Set[str]] = list(self._journal_subsets)
        started = last_report = time.time()
        while True:
            if progress_every and time.time() - last_report >= progress_every:
                last_report = time.time()
                print(f"         cores: {self.stats} "
                      f"({last_report - started:.0f}s elapsed)", flush=True)
            seed = self._next_seed()
            if seed is None:
                break
            if self._check(seed):
                if grow:
                    mss = self._grow_to_maximal(seed, progress_every=progress_every)
                    if mss not in subsets:
                        subsets.append(mss)
                else:
                    mss = set(seed)
                self._blocked_down.append(mss)
                self._record({"event": "realisable", "subset": sorted(mss),
                              "grown": grow})
                self.stats.maximal_realisable += 1
            else:
                core = self._shrink_to_core(seed)
                if core not in cores:
                    cores.append(core)
                    self.stats.cores += 1
                self._blocked_up.append(core)
                self._record({"event": "core", "subset": sorted(core)})
        return Enumeration(cores=cores, maximal_realisable_subsets=subsets,
                           stats=self.stats)


def _atom(name: str) -> str:
    """Guarantee names are not always valid ASP constants, so quote them."""
    return f'"{name}"'


def _unatom(atom: str) -> str:
    return atom.strip().strip('"')


def all_unrealisable_cores(spec, oracle: Optional[RealisabilityOracle] = None
                           ) -> List[Set[str]]:
    """
    Cores of `spec`, as sets of guarantee names - the same shape
    `run_all_unrealisable_cores` returns, so callers can be swapped over.

    The default oracle asks Spectra whether the specification restricted to a
    subset of its guarantees is realisable, keeping every assumption.
    """
    names = [row["name"] for _, row in spec._formulas_df.iterrows()
             if row["type"] == GR1FormulaType.GAR]
    if oracle is None:
        oracle = _spectra_oracle(spec)
    return AllUnrealisableCores(names, oracle).enumerate()


def _spectra_oracle(spec) -> RealisabilityOracle:
    """Realisability of `spec` with its guarantees restricted to `keep`."""
    from spec_repair.wrappers.spectra_toolbox import is_realizable

    def check(keep: Set[str]) -> bool:
        sub = spec.extract_sub_specification(
            lambda x: (x["type"] == GR1FormulaType.ASM) | (x["name"].isin(keep)))
        path = generate_temp_filename(ext=".spectra")
        write_to_file(path, sub.to_str(is_to_compile=True))
        try:
            verdict = is_realizable(path, suppress=True)
        finally:
            discard_temp_file(path)
        # `is_realizable` returns None when the CLI cannot judge the file.
        # Treating that as realisable would silently drop cores, so it is an
        # error rather than a guess.
        if verdict is None:
            raise RuntimeError(
                "Spectra could not judge realisability of a guarantee subset; "
                "the core enumeration cannot continue without a verdict.")
        return verdict

    return check
