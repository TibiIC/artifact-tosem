"""
Algorithm ogis_based_synthesis_of_preferred_degradations of Chapter 4.

A second search, next to `BFSRepairOrchestrator` rather than a mode of it. The
BFS decides one candidate at a time: each is verified, and recorded or queued, on
its own. OGIS decides once for the whole assumption step:

* if any assumption degradation is realisable, the search stops there
  (lines check_early_stop and early_stop);
* otherwise it continues from a single intermediate specification, the preferred
  one among the unrealisable candidates (line first_ispec), which in general is
  none of the candidates: its assumptions are the union of all of theirs.

From there on it is the counter-play-guided guarantee weakening loop, one queue
entry per pair of a specification and a set of counter-plays, which the
orchestration manager's queue already is.

What it counts (`PERFCOUNT` lines at exit, also when the hour's SIGTERM ends the
run): candidates and solutions of the assumption step,
whether it stopped early, the guarantee-step iterations and their candidates and
solutions, solutions whose guarantees differ from the original's, whether the
merged intermediate specification was itself realisable, and the time
and Spot (ltlfilt) calls of the preference filter at line first_ispec. None of
these change what the search does.

What is left out, as in the BFS: the final `merge(filterPreferred(...))` of
lines early_stop and end. The recorder holds `learnedSolutions`, and the
post-processing that runs after every search (`scripts/filter_then_merge.py`)
applies `spec_repair.diagnosis.preferred_merge.merge_filter_preferred` to them.
"""
import logging
from copy import deepcopy
from typing import List, Optional, Tuple

from main.bfs_repair_orchestrator import BFSRepairOrchestrator, _learning_label
from spec_repair.components.repair_data import RepairData
from spec_repair.diagnosis.preferred_merge import filter_preferred, find_minimal, _text  # noqa: F401 (re-exported)
from spec_repair.enums import Learning
from spec_repair.exceptions import SpecificationNotVerifiableException
from spec_repair.interfaces.ispecification import ISpecification
from spec_repair.loggers.progress_reporter import Timed
from spec_repair.ltl_types import GR1FormulaType
from spec_repair.model.counter_trace import CounterTrace
from spec_repair.util import perf

_log = logging.getLogger(__name__)

_COUNTS = ("ogis_asm_candidates", "ogis_asm_unrealisable", "ogis_asm_solutions", "ogis_early_stop",
           "ogis_gar_iterations", "ogis_gar_candidates", "ogis_gar_solutions",
           "ogis_solutions_with_changed_guarantees", "ogis_intermediate_realisable", "ogis_prefer_seconds")

Candidate = Tuple[ISpecification, RepairData]


def _count_since(prefix: str, before: dict, started: float) -> None:
    """The seconds since `started`, and the Spot calls since `before`, as counts named `prefix_...`."""
    perf.set_count(f"{prefix}_seconds", perf.time.perf_counter() - started)
    for kind, total in perf.totals().items():
        if kind.startswith("ltl_"):
            old = before.get(kind, {"calls": 0, "seconds": 0.0})
            perf.set_count(f"{prefix}_{kind}_calls", total["calls"] - old["calls"])
            perf.set_count(f"{prefix}_{kind}_seconds", total["seconds"] - old["seconds"])


class OGISRepairOrchestrator(BFSRepairOrchestrator):
    def __init__(self, *args, prune_weaker_than_solutions: bool = False, **kwargs):
        """
        `prune_weaker_than_solutions` turns on the second optimisation of
        Section 4.3: an intermediate specification already weaker than a
        solution is not queued. It is off by default, because it compares whole
        guarantee sets with ltlfilt, the same comparison that has run for days in
        the post-processing of amba.
        """
        super().__init__(*args, **kwargs)
        self._prune_weaker = prune_weaker_than_solutions

    def repair_bfs(self, og_spec: ISpecification, og_data: RepairData):
        """The entry point the BFS has, so callers need not know which search they built."""
        return self.repair_ogis(og_spec, og_data)

    # ---------------- the algorithm ----------------

    def repair_ogis(self, og_spec: ISpecification, og_data: RepairData):
        self._initialise_repair()
        self._reporter.start()
        self._assert_repair_preconditions(og_spec, og_data)
        self._om.initialise_learning_tasks(og_spec, og_data)
        self._unresolved: List[str] = []
        self._node_no = 0
        self._gar_iteration = 0
        self._solutions: List[ISpecification] = []
        self._og_gar_text = _text(og_spec, GR1FormulaType.GAR)
        for name in _COUNTS:
            perf.set_count(name, 0)

        # Line learn_asm_deg: one assumption step, from the violation trace.
        root = self._om.get_next()
        learned = self._learn(*root)
        # Lines gen_aw_start to gen_aw_end: isRealisable only. Counter-plays are
        # needed for the intermediate specification alone (line first_set_cp), so
        # no candidate's counter-strategy is synthesised here.
        unrealisable: List[Tuple[ISpecification, RepairData]] = []
        for learned_spec, data in learned:
            if self._classify(root, learned_spec, data) is False:
                unrealisable.append((learned_spec, data))
        perf.set_count("ogis_asm_candidates", len(learned))
        perf.set_count("ogis_asm_unrealisable", len(unrealisable))
        perf.set_count("ogis_asm_solutions", len(self._solutions))

        # Lines check_early_stop and early_stop.
        if self._solutions:
            perf.set_count("ogis_early_stop", 1)
            self._reporter.event(
                "STOP", f"{len(self._solutions)} realisable assumption degradation(s); "
                        f"guarantee weakening is not needed")
            return self._finish()
        if not unrealisable:
            # Not covered by the algorithm, which assumes the trace violates an
            # assumption that some degradation repairs. The preconditions check
            # the first half.
            self._unresolved.append("no assumption degradation to continue from")
            return self._finish()

        # Line first_ispec: the preferred intermediate specification.
        before, started = perf.totals(), perf.time.perf_counter()
        with Timed(self._reporter, "PREFER", "choosing the intermediate specification") as t:
            specs = [s for s, _ in unrealisable]
            i_spec = filter_preferred(specs)[0]
            t.result(f"from {len(specs)} unrealisable candidate(s)")
        _count_since("ogis_prefer", before, started)
        same = [d for s, d in unrealisable if s.to_str() == i_spec.to_str()]
        i_data = same[0] if same else self._merged_data(root[1], [d for _, d in unrealisable])
        counter_examples = self._counter_plays(root, i_spec, i_data)
        if counter_examples is None:
            return self._finish()
        if not counter_examples:
            # A* implies every candidate's assumptions, and stronger assumptions
            # can make a specification realisable. Algorithm 3 has no line for
            # this case; the specification is kept as the solution it is.
            self._unresolved.append("the merged intermediate specification is realisable")
            perf.set_count("ogis_intermediate_realisable", 1)
            self._record_leaf_if_solution(i_spec, i_data, prev=root)
            return self._finish()
        self._reporter.event("CEX", f"intermediate specification -> {len(counter_examples)} counter-example(s)")

        # Lines first_set_cp to init_queue_end.
        self._enqueue_counter_plays(root, i_spec, counter_examples)
        return self._guarantee_loop()

    def repair_from_fixed_assumptions(self, og_spec: ISpecification, og_data: RepairData,
                                      i_spec: ISpecification):
        """
        Section 6.3 (guarantee adaptation from fixed assumptions): Algorithm 3's guarantee loop started from a given
        intermediate specification <A_fixed, G>, skipping the assumption step and PREFER. With A_fixed the assumptions
        of a trivial solution, or of another tool's answer, the guarantees it finds are compared with that baseline's
        with the assumptions held equal (scripts/run_fixed_assumptions.py).

        If <A_fixed, G> is realisable it is recorded as the only solution (ogis_intermediate_realisable = 1).
        """
        self._initialise_repair()
        self._reporter.start()
        self._assert_repair_preconditions(og_spec, og_data)
        self._om.initialise_learning_tasks(og_spec, og_data)
        self._unresolved = []
        self._node_no = 0
        self._gar_iteration = 0
        self._solutions = []
        self._og_gar_text = _text(og_spec, GR1FormulaType.GAR)
        for name in _COUNTS:
            perf.set_count(name, 0)
        root = self._om.get_next()
        i_data = deepcopy(root[1])
        counter_examples = self._counter_plays(root, i_spec, i_data)
        if counter_examples is None:
            return self._finish()
        if not counter_examples:
            perf.set_count("ogis_intermediate_realisable", 1)
            self._reporter.event("STOP", "the fixed intermediate specification is realisable; "
                                         "no guarantee degradation needed")
            self._record_leaf_if_solution(i_spec, i_data, prev=root)
            return self._finish()
        self._reporter.event("CEX", f"fixed intermediate specification -> {len(counter_examples)} counter-example(s)")
        perf.set_count("ogis_fixed_counter_plays", len(counter_examples))
        self._enqueue_counter_plays(root, i_spec, counter_examples)
        return self._guarantee_loop()

    def _guarantee_loop(self):
        """Lines cpgis_start to cpgis_end."""
        while self._om.has_next():
            spec, data = self._om.get_next()
            learned = self._learn(spec, data)
            perf.count("ogis_gar_iterations")
            self._gar_iteration += 1
            perf.count("ogis_gar_candidates", len(learned))
            if not learned:
                self._after_empty_step(spec, data)
                continue
            for learned_spec, new_data in learned:
                counter_examples = self._verify((spec, data), learned_spec, new_data)
                if counter_examples:
                    self._enqueue_counter_plays((spec, data), learned_spec, counter_examples)
        return self._finish()

    # ---------------- the steps ----------------

    def _learn(self, spec: ISpecification, data: RepairData) -> List[Candidate]:
        self._node_no += 1
        self._reporter.node_started(depth=data.learning_steps, node=self._node_no,
                                    queue=self._om.pending_count(),
                                    learning_type=_learning_label(data.learning_type))
        learner = self._learners[self._discriminator.get_learning_strategy(spec, data)]
        with Timed(self._reporter, "LEARN", f"learning d{data.learning_steps} ({_learning_label(data.learning_type)})") as t:
            learned = learner.learn_new(spec, data)
            t.result(f"{len(learned)} candidate(s)")
        self._last_learner = learner
        return learned

    def _classify(self, prev: Candidate, learned_spec: ISpecification, data: RepairData) -> Optional[bool]:
        """
        One candidate of the assumption step, by Spectra's realisability check
        alone: True if realisable (recorded when it is a solution), False if
        unrealisable, None if Spectra cannot check it or it is not a solution.

        A counter-strategy synthesis per candidate would give the same verdict,
        but on ColorSort it runs out of heap where the plain check takes seconds.
        """
        spec, _ = prev
        try:
            with Timed(self._reporter, "VERIFY", f"checking d{data.learning_steps} candidate", min_seconds=5.0):
                realisable = self._oracle.is_realisable(learned_spec)
        except SpecificationNotVerifiableException as e:
            reason = str(e).split("\n", 1)[0]
            self._logger.record(-1, learned_spec, data, f"Unverifiable: {reason}")
            self._reporter.event("SKIP", f"cannot verify - {reason}")
            return None
        if realisable:
            if not self._is_solution(learned_spec, data):
                self._report_learner_fault(spec, learned_spec, data, self._last_learner)
                return None
            self._record_leaf(learned_spec, data, prev)
            return True
        intermediate_id = self._intermediate_recorder.add(learned_spec)
        self._logger.record(intermediate_id, learned_spec, data, "Intermediate")
        self._reporter.event("UNREAL", f"spec #{intermediate_id} unrealisable")
        return False

    def _verify(self, prev: Candidate, learned_spec: ISpecification, data: RepairData) -> Optional[list]:
        """
        One candidate of a step: a solution is recorded, an unrealisable
        candidate returns its counter-plays, and anything else returns None.
        """
        spec, _ = prev
        counter_examples = self._counter_plays(prev, learned_spec, data)
        if counter_examples is None:
            return None
        if not counter_examples:
            if not self._is_solution(learned_spec, data):
                self._report_learner_fault(spec, learned_spec, data, self._last_learner)
                return None
            self._record_leaf(learned_spec, data, prev)
            return None
        intermediate_id = self._intermediate_recorder.add(learned_spec)
        self._logger.record(intermediate_id, learned_spec, data, "Intermediate")
        self._reporter.event("CEX", f"spec #{intermediate_id} -> {len(counter_examples)} counter-example(s)")
        return counter_examples

    def _counter_plays(self, prev: Candidate, spec: ISpecification, data: RepairData) -> Optional[list]:
        """Line cpgis_get_set_cp. An empty list means realisable, None that Spectra cannot check it."""
        try:
            with Timed(self._reporter, "VERIFY", f"verifying d{data.learning_steps} candidate", min_seconds=5.0):
                return self._oracle.is_valid_or_counter_arguments(spec, data) or []
        except SpecificationNotVerifiableException as e:
            reason = str(e).split("\n", 1)[0]
            self._logger.record(-1, spec, data, f"Unverifiable: {reason}")
            self._reporter.event("SKIP", f"cannot verify - {reason}")
            return None

    def _enqueue_counter_plays(self, prev: Candidate, spec: ISpecification,
                               counter_examples: List[Tuple[CounterTrace, RepairData]]):
        """
        One queue entry per set of counter-plays, each a single counter-play here.
        The guarantee step learns from that set alone (Algorithm learn_step).

        isRedundantCandidate: the queue does not take a pair it has already seen,
        and, with `prune_weaker_than_solutions`, nothing weaker than a solution.
        """
        if self._prune_weaker and any(s.implies(spec, GR1FormulaType.GAR) for s in self._solutions):
            self._reporter.event("PRUNE", "weaker than a solution found")
            return
        for counter_play, data in counter_examples:
            new_data = self._guarantee_data(data, counter_play, spec)
            self._om.enqueue_new_tasks(spec, new_data, prev=prev, failed_spec=spec)

    def _after_empty_step(self, spec: ISpecification, data: RepairData):
        """
        A guarantee step that learned nothing. A deadlock counter-play is completed
        first (Section 5.3), with the BFS's mitigation, and the completions queued.
        """
        alternatives = self._mitigator.prepare_alternative_learning_tasks(spec, data)
        alternatives = [(s, d) for s, d in alternatives
                        if not (s.to_str() == spec.to_str() and d.counter_traces == data.counter_traces)]
        self._reporter.event("MITIG", f"{len(alternatives)} alternative task(s)")
        for alt_spec, alt_data in alternatives:
            self._om.enqueue_new_tasks(alt_spec, alt_data, prev=(spec, data))
        if not alternatives and not self._record_leaf_if_solution(spec, data, prev=(spec, data)) \
                and data.unresolvable_reason:
            self._unresolved.append(data.unresolvable_reason)
            self._reporter.event("LIMIT", f"branch abandoned - {data.unresolvable_reason}")

    def _record_leaf(self, spec: ISpecification, data: RepairData, prev: Candidate):
        learned_id = self._recorder.add(spec)
        self._om.connect_leaf_node(spec, learned_id, prev=prev)
        self._logger.record(learned_id, spec, data, "Learned")
        self._reporter.event("SOLVED", f"leaf #{learned_id}")
        self._note_solution(spec, learned_id, data)
        self._solutions.append(spec)
        if prev[1].learning_type == Learning.GUARANTEE_WEAKENING:
            perf.count("ogis_gar_solutions")
        if _text(spec, GR1FormulaType.GAR) != self._og_gar_text:
            perf.count("ogis_solutions_with_changed_guarantees")

    def _record_leaf_if_solution(self, spec: ISpecification, data: RepairData, prev: Candidate) -> bool:
        """`_record_if_solution`, with the task the leaf hangs from."""
        if not self._is_solution(spec, data):
            return False
        self._record_leaf(spec, data, prev)
        return True

    @staticmethod
    def _guarantee_data(data: RepairData, counter_play, spec: ISpecification) -> RepairData:
        new_data = deepcopy(data)
        new_data.counter_traces = [counter_play]
        new_data.learning_type = Learning.GUARANTEE_WEAKENING
        new_data.spec_history.append(deepcopy(spec))
        new_data.unresolvable_reason = None
        return new_data

    @staticmethod
    def _merged_data(root_data: RepairData, datas: List[RepairData]) -> RepairData:
        """The record of the merged intermediate specification: every adaptation it took in."""
        merged = deepcopy(root_data)
        merged.adaptation_history = [a for d in datas for a in d.adaptation_history]
        merged.learning_steps = max(d.learning_steps for d in datas)
        return merged

    def _finish(self):
        if self._unresolved:
            counts = {r: self._unresolved.count(r) for r in set(self._unresolved)}
            self._reporter.event("LIMIT", "unresolved branches: " + ", ".join(
                f"{n}x {reason}" for reason, n in sorted(counts.items())))
        if self._learner_faults:
            _log.error("%d LEARNER CONTRACT VIOLATION(S) in this run. See the learner_faults/ bundles.",
                       self._learner_faults)
            self._reporter.event("FAULT", f"{self._learner_faults} learner contract violation(s) "
                                          f"- results are not trustworthy until investigated")
        self._reporter.finish(len(self._recorder.get_specs()), len(self._intermediate_recorder.get_specs()))
