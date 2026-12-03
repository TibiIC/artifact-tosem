import logging
import re
import subprocess
import time
from copy import copy, deepcopy
from typing import Set, List, Tuple, Optional

from spec_repair.interfaces.ilearner import ILearner
from spec_repair.components.new_spec_encoder import NewSpecEncoder
from spec_repair.components.repair_data import RepairData
from spec_repair.model.adaptation_learned import Adaptation
from spec_repair.model.counter_trace import CounterTrace, complete_cts_from_ct
from spec_repair.diagnosis.learner_fault import LearningArtifact
from spec_repair.enums import Learning
from spec_repair.exceptions import NoViolationException, NoWeakeningException, DeadlockRequiredException, \
    NoAssumptionWeakeningException
from spec_repair.interfaces.iheuristic_manager import IHeuristicManager
from spec_repair.components.heuristic_managers.no_filter_heuristic_manager import NoFilterHeuristicManager
from spec_repair.components.learning_config import (
    ANTECEDENT_WEAKENING, CONSEQUENT_WEAKENING, INCLUDE_NEXT, INCLUDE_PREV,
    INVARIANT_TO_RESPONSE_WEAKENING, LearningConfig)
from spec_repair.helpers.parsers.ilasp_interpreter import ILASPInterpreter
from spec_repair.model.spectra_specification import SpectraSpecification

from spec_repair.wrappers.asp_wrappers import get_violations, learner_timeout, run_ILASP

_log = logging.getLogger(__name__)


def _config_from(hm: IHeuristicManager) -> LearningConfig:
    """
    Read a learner policy out of a heuristic manager's flags.

    The bridge for callers that still configure through the manager - notably
    `builder.enabling("INCLUDE_NEXT", ...)`. It reads the flags once, at
    construction, which is the whole point: after this the policy cannot move.
    """
    flags = [f for f in (ANTECEDENT_WEAKENING, CONSEQUENT_WEAKENING,
                         INVARIANT_TO_RESPONSE_WEAKENING, INCLUDE_NEXT, INCLUDE_PREV)
             if hm.is_enabled(f)]
    return LearningConfig(operators=frozenset(), temporal_atoms=frozenset()).enabling(*flags)


class OptimisingSpecLearner(ILearner):
    def __init__(
            self,
            heuristic_manager: IHeuristicManager = NoFilterHeuristicManager(),
            config: Optional[LearningConfig] = None,
    ):
        """
        :param heuristic_manager: selection heuristics only - which counter-traces,
            alternative tasks and adaptations to keep. Shared across learners by
            design, because those choices are about the search, not the learner.
        :param config: this learner's own policy, immutable for the run. Defaults
            to whatever the heuristic manager was configured with, so a caller
            that has not been updated behaves exactly as before.
        """
        self._hm = heuristic_manager
        self._config = config if config is not None else _config_from(heuristic_manager)
        self.spec_encoder = NewSpecEncoder(heuristic_manager)

    @property
    def config(self) -> LearningConfig:
        """The policy this learner was built with - the same at every point of the run."""
        return self._config

    # TODO: consider returning "data" instead of empty list when no learning is possible
    def learn_new(
            self,
            spec: SpectraSpecification,
            data: RepairData
    ) -> List[Tuple[SpectraSpecification, RepairData]]:
        self._ilp_depth = data.learning_steps
        try:
            possible_adaptations: List[List[Adaptation]] = self.find_possible_adaptations(spec, _step_trace(data), data.counter_traces, data.learning_type)
            if self._hm:
                possible_adaptations = self._hm.select_possible_learning_adaptations(possible_adaptations)
            new_specs = []
            new_repair_datas = []
            for adaptations in possible_adaptations:
                new_spec = deepcopy(spec).integrate_multiple(adaptations)
                new_specs.append(new_spec)
                new_repair_data = deepcopy(data)
                new_repair_data.learning_steps += 1
                new_repair_data.adaptation_history.append(adaptations)
                new_repair_datas.append(new_repair_data)
            new_tasks = [(new_spec, new_repair_data) for new_spec, new_repair_data in zip(new_specs, new_repair_datas)]
            return new_tasks
        except NoWeakeningException as e:
            # The learning task was UNSAT: no weakening of the shapes this
            # methodology has - antecedent exception, consequent exception,
            # invariant-to-response - repairs this branch. That is a limitation
            # of the hypothesis space, exactly like the deadlock and timeout
            # cases below, and it is recorded the same way.
            #
            # Returning [] without a reason would read as a broken invariant to
            # the orchestrator, which would end the whole run. A justice goal
            # such as GF(flag=false) is the common case: none of the three
            # weakening shapes applies to it, so a counter-strategy that
            # violates one leaves the learner with an empty hypothesis space.
            reason = f"no {data.learning_type.exp_type_str()} weakening available"
            _log.info("%s (%s)", reason, type(e).__name__)
            data.unresolvable_reason = reason
            return []
        except NoViolationException as e:
            if not data.counter_traces and data.learning_type == Learning.GUARANTEE_WEAKENING:
                # Guarantee weakening learns from counter-strategies, and there
                # are none yet - so hand the specification back for the oracle
                # to extract them from, rather than giving up.
                #
                # Whether a violation trace exists says nothing about whether
                # counter-strategies are needed. Both outcomes now reach a leaf:
                # an unrealisable specification yields counter-strategies and
                # the search continues, a realisable one yields none and is
                # recorded as a solution - which it is, having nothing left to
                # repair.
                _log.info("no counter-traces yet; deferring to counter-strategy extraction")
                return [(spec, data)]
            else:
                _log.info("no violation to weaken against (%s)", type(e).__name__)
                return []
        except DeadlockRequiredException as e:
            _log.info("deadlock completion required; branch ends here")
            data.unresolvable_reason = "deadlock completion required"
            return []
        except subprocess.TimeoutExpired as e:
            # run_ILASP's hypothesis search can time out on a large enough
            # spec (e.g. ColorSort) without being genuinely stuck - treat it
            # like the other "this branch didn't pan out" cases above rather
            # than crashing the whole BFS run.
            _log.warning("learner timed out after %ss; branch ends here", learner_timeout())
            data.unresolvable_reason = f"learner timed out after {learner_timeout()}s"
            return []

    def _timed_ilp_task(self, kind: str, find):
        """
        Run one ILP task, logging its depth, duration and solution count.

        The start line matters as much as the end line: a task cut off by the
        search's time limit never reaches the end, and is otherwise invisible.
        """
        depth = getattr(self, "_ilp_depth", -1)
        print(f"ILPTASK start depth={depth} kind={kind} epoch={time.time():.1f}", flush=True)
        started = time.perf_counter()
        status, n_solutions = "raised", 0
        try:
            solutions = find()
            status, n_solutions = "ok", len(solutions)
            return solutions
        finally:
            print(f"ILPTASK end depth={depth} kind={kind} epoch={time.time():.1f} "
                  f"seconds={time.perf_counter() - started:.3f} "
                  f"solutions={n_solutions} status={status}", flush=True)

    def find_possible_adaptations(self, spec: SpectraSpecification, trace, cts, learning_type) -> List[
        List[Adaptation]]:
        self.reset_learning_artifacts()
        violations = self.get_spec_violations(spec, trace, cts, learning_type)
        con_adaptations = self._timed_ilp_task(
            "con", lambda: self.find_consequent_exception_adaptations(spec, trace, cts, learning_type, violations))
        ant_adaptations = self._timed_ilp_task(
            "ant", lambda: self.find_antecedent_exception_adaptations(spec, trace, cts, learning_type, violations))
        ev_adaptations = self._timed_ilp_task(
            "ev", lambda: self.find_eventualisation_adaptations(spec, trace, cts, learning_type, violations))
        adaptations = ant_adaptations + con_adaptations + ev_adaptations
        # adaptations = self.find_all_exception_adaptations(spec, trace, cts, learning_type, violations)
        if not adaptations:
            if learning_type == Learning.ASSUMPTION_WEAKENING:
                raise NoAssumptionWeakeningException(
                    f"No {learning_type.exp_type_str()} weakening produces realizable spec (las file UNSAT)"
                )
            else:
                raise NoWeakeningException(
                    f"No {learning_type.exp_type_str()} weakening produces realizable spec (las file UNSAT)")

        useful_adaptations: List[List[Adaptation]] = filter_useful_adaptations(adaptations)
        return useful_adaptations

    def find_all_exception_adaptations(self, spec, trace, cts, learning_type, violations) -> List[Tuple[int, List[Adaptation]]]:
        return self.find_adaptations_with_heuristic(
            spec, trace, cts, learning_type, violations,
            self._config.with_only(ANTECEDENT_WEAKENING, CONSEQUENT_WEAKENING,
                                   INVARIANT_TO_RESPONSE_WEAKENING))

    def find_antecedent_exception_adaptations(self, spec, trace, cts, learning_type, violations) -> List[Tuple[int, List[Adaptation]]]:
        return self.find_adaptations_with_heuristic(
            spec, trace, cts, learning_type, violations,
            self._config.with_only(ANTECEDENT_WEAKENING))

    def find_consequent_exception_adaptations(self, spec, trace, cts, learning_type, violations) -> List[Tuple[int, List[Adaptation]]]:
        return self.find_adaptations_with_heuristic(
            spec, trace, cts, learning_type, violations,
            self._config.with_only(CONSEQUENT_WEAKENING))

    def find_eventualisation_adaptations(self, spec, trace, cts, learning_type, violations) -> List[Tuple[int, List[Adaptation]]]:
        return self.find_adaptations_with_heuristic(
            spec, trace, cts, learning_type, violations,
            self._config.with_only(INVARIANT_TO_RESPONSE_WEAKENING))

    def reset_learning_artifacts(self):
        """Start a fresh record of what the solver was asked and answered."""
        self._learning_artifacts: List[LearningArtifact] = []

    def record_learning_artifact(self, artifact: LearningArtifact):
        if not hasattr(self, "_learning_artifacts"):
            self._learning_artifacts = []
        self._learning_artifacts.append(artifact)

    @property
    def learning_artifacts(self) -> List[LearningArtifact]:
        """
        The tasks and raw answers behind the most recent
        `find_possible_adaptations` call.

        Read by the orchestrator when a learned specification turns out to
        violate its own trace, which should be impossible - the bundle is what
        makes that reproducible offline.
        """
        return getattr(self, "_learning_artifacts", [])

    def find_adaptations_with_heuristic(self, spec, trace, cts, learning_type, violations, config):
        self.spec_encoder.set_learning_config(config)
        ilasp: str = self.spec_encoder.encode_ILASP(spec, trace, cts, violations, learning_type)
        output: str = run_ILASP(ilasp)
        # Kept so that a solution which fails its own trace can be reproduced
        # offline from the exact task and answer that produced it. See
        # spec_repair.diagnosis.learner_fault.
        self.record_learning_artifact(LearningArtifact(
            solver="ilasp", task=ilasp, raw_outputs=[output],
            learning_type=str(learning_type), config=str(config)))
        adaptations: Optional[
            List[Tuple[int, List[Adaptation]]]] = ILASPInterpreter.extract_learned_possible_adaptations(output)
        if not adaptations:
            return []
        return adaptations

    def get_spec_violations(self, spec: SpectraSpecification, trace, cts, learning_type) -> List[str]:
        asp: str = self.spec_encoder.encode_ASP(spec, trace, cts)
        violations = get_violations(asp, exp_type=learning_type.exp_type())
        if not violations:
            raise NoViolationException("Violation trace is not violating!")
        if learning_type == Learning.GUARANTEE_WEAKENING:
            deadlock_required = re.findall(r"entailed\((counter_strat_\d*_\d*)\)", ''.join(violations))
            violation_ct = re.findall(r"violation_holds\([^,]*,[^,]*,\s*(counter_strat_\d+_\d+)", ''.join(violations))
            if deadlock_required and not violation_ct:
                raise DeadlockRequiredException("Violation trace is not violating! Deadlock completion is required.")
        return violations


def _step_trace(data: RepairData) -> List[str]:
    """
    Definition partial_interpretations_of_an_adaptation_step: an assumption step
    takes its examples from the violation trace, and a guarantee step from its
    counter-plays alone. A guarantee step with no counter-play yet still has the
    trace to go on.
    """
    if data.learning_type == Learning.GUARANTEE_WEAKENING and data.counter_traces:
        return []
    return data.trace


def filter_useful_adaptations(potential_adaptations: List[Tuple[int, List[Adaptation]]]) -> List[List[Adaptation]]:
    """
    The minimum-score hypotheses of each degradation operator, operators in order
    of first appearance.

    Section 5.2: one ILP task per operator, so the length of a hypothesis is only
    compared within one type of operator: a consequent exception does not lose
    to an antecedent exception that is one literal shorter.
    """
    by_operator: dict = {}
    for score, adaptations in potential_adaptations:
        operator = frozenset(adaptation.type for adaptation in adaptations)
        by_operator.setdefault(operator, []).append((score, adaptations))
    top_adaptations = []
    for scored in by_operator.values():
        best = min(score for score, _ in scored)
        top_adaptations += [adaptations for score, adaptations in scored if score == best]
    return top_adaptations
