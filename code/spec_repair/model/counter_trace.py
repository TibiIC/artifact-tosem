from __future__ import annotations

import os
import random
import re
from collections import defaultdict, deque
from copy import deepcopy
from typing import Optional, List, Set, Tuple, Any

from py_ltl.formula import AtomicProposition

from spec_repair.interfaces.ispecification import ISpecification
from spec_repair.components.new_spec_encoder import NewSpecEncoder
from spec_repair.enums import Learning
from spec_repair.model.counter_strategy import CounterStrategy
from spec_repair.helpers.parsers.spectra_formula_parser import SpectraFormulaParser
from spec_repair.helpers.heuristics import choose_one_with_heuristic, HeuristicType, random_choice
from spec_repair.ltl_types import GR1FormulaType
from spec_repair.util.patterns import DeadlockAtomSet, DeadlockViolations
from spec_repair.util.ltl_formula_util import satisfies_ltl_formula
from spec_repair.util.asp_trace_util import trace_list_to_asp_form, trace_list_to_ilasp_form, generate_model
from spec_repair.wrappers.spectra_toolbox import run_all_unrealisable_cores
from spec_repair.wrappers.asp_wrappers import run_clingo
from spec_repair.util import gd_core_ablation


class CounterTrace:
    def __init__(self, raw_trace: str, raw_path: str, name: Optional[str] = None):
        self._raw_trace, self._path = raw_trace, raw_path
        self._name = name if name is not None else self._path
        self._is_deadlock = "DEAD" in self._path
        # The guarantees this counter-trace violates, set by `filter_counter_traces`.
        self.violated_guarantees: frozenset[str] = frozenset()

    def is_deadlock(self) -> bool:
        return self._is_deadlock

    def get_name(self) -> str:
        return self._name

    def get_raw_trace(self, is_named=True):
        if is_named:
            return trace_replace_name(self._raw_trace, self._path, self._name)
        return self._raw_trace

    def get_asp_form(self, is_named=True):
        raw_asp_form = trace_list_to_asp_form([self.get_raw_trace(is_named=False)])
        if is_named:
            return trace_replace_name(raw_asp_form, self._path, self._name)
        return raw_asp_form

    def get_max_timepoint(self, asp_form: str) -> int:
        timepoints = map(int, re.findall(r"timepoint\((\d+),", asp_form))
        return max(timepoints) if timepoints else 0

    def get_asp_form_awaiting_deadlock(self):
        """
        The deadlock counter-trace s_0..s_k extended by a free state s_{k+1}, read like any finite trace under the
        truncated semantics: s_{k+1} is a real timepoint and the ONLY successor of s_k, so the next-obligations of s_k
        are judged on the completion itself (the violation is forced), and the weak tail (weak_t) comes after s_{k+1},
        so the next/eventually obligations of s_{k+1} are weak. Until 2026-12-04 the weak tail stayed after s_k, which
        then had two successors (weak_t satisfied all its obligations), and s_{k+1} had none (strong next/eventually).
        """
        asp_form = self.get_asp_form()
        max_timepoint = self.get_max_timepoint(asp_form)
        k1 = max_timepoint + 1
        weak_tail = re.compile(rf"^\s*(weak_timepoint\(weak_t,|next\(weak_t,(weak_t|{max_timepoint}),)")
        asp_form = "\n".join(line for line in asp_form.splitlines() if not weak_tail.match(line)) + "\n"
        asp_form += f"\n% Extension awaiting deadlock resolution: s_{{k+1}}, then the weak tail\n"
        asp_form += f"timepoint({k1},{self._name}).\n"
        asp_form += f"next({k1},{max_timepoint},{self._name}).\n"
        asp_form += f"weak_timepoint(weak_t,{self._name}).\n"
        asp_form += f"next(weak_t,{k1},{self._name}).\n"
        asp_form += f"next(weak_t,weak_t,{self._name}).\n"
        asp_form += f"\n"
        asp_form += f"1 {{ holds_at(A,{max_timepoint + 1},{self._name}); not_holds_at(A,{max_timepoint + 1},{self._name}) }} 1 :- atom(A).\n\n"
        asp_form += f"atom_set_to(A,true) :- holds_at(A,{max_timepoint + 1},{self._name}), atom(A).\n"
        asp_form += f"atom_set_to(A,false) :- not_holds_at(A,{max_timepoint + 1},{self._name}), atom(A).\n"

        return asp_form

    def get_ilasp_form(self, learning: Learning, is_named=True):
        # TODO: remove "trace_replace_name" as a method for adding the "CS_PATH: self._path" comment to the trace
        return trace_replace_name(trace_list_to_ilasp_form(self.get_asp_form(is_named=is_named), learning), self._path,
                                  self._name)

    def __eq__(self, other: CounterTrace) -> bool:
        if not isinstance(other, CounterTrace):
            return False
        return self._raw_trace == other._raw_trace

    def __le__(self, other: CounterTrace) -> bool:
        if not isinstance(other, CounterTrace):
            return False
        return self._raw_trace <= other._raw_trace

    def __lt__(self, other: CounterTrace) -> bool:
        if not isinstance(other, CounterTrace):
            return False
        return self._raw_trace < other._raw_trace

    def __ge__(self, other: CounterTrace) -> bool:
        if not isinstance(other, CounterTrace):
            return False
        return self._raw_trace >= other._raw_trace

    def __gt__(self, other: CounterTrace) -> bool:
        if not isinstance(other, CounterTrace):
            return False
        return self._raw_trace > other._raw_trace

    def __hash__(self):
        return hash(self._raw_trace)

    # TODO: Streamline this to be one-two lines maximum
    def __str__(self):
        return f"CounterTrace({self._name}):\nPATH: '{self._path}'\nTrace:\n{self.get_raw_trace()}"

    def __repr__(self):
        return self.print_one_line()

    def print_one_line(self) -> str:
        output = self._simple_print_data()

        # Join the time steps with a semicolon
        result = ';'.join(output)
        return f"CT({result})"

    def print_multi_line(self) -> str:
        output = self._simple_print_data()

        # Join the time steps with a semicolon
        result = ';\n'.join(output)
        return f"CT({result})"

    def _simple_print_data(self) -> list[str]:
        # Dictionary to store states at each time point
        state_dict = defaultdict(dict)

        for s in self.get_raw_trace().split('\n'):
            match = re.search(r'(not_holds_at|holds_at)\((\w+),(\d+),', s)
            if match:
                state, atom, time = match.groups()
                state_dict[time][atom] = '!' if 'not' in state else ''

        # Sort times to maintain order
        sorted_times = sorted(state_dict.keys())

        # Construct the output strings for each time step
        output = []
        for time in sorted_times:
            entities = sorted(state_dict[time].keys())
            time_output = ','.join([f"{state_dict[time][entity]}{entity}" for entity in entities])
            output.append(time_output)
        return output


def cts_from_cs(cs: CounterStrategy, cs_id: Optional[int] = None) -> list[CounterTrace]:
    trace_name_dict: dict[str, str] = dict(sorted(cs_to_named_cs_traces(cs).items()))

    return [CounterTrace(raw_trace, raw_path, f"counter_strat_{cs_id}_{ct_id}" if cs_id is not None else None)
            for ct_id, (raw_trace, raw_path) in enumerate(trace_name_dict.items())]


def ct_from_cs(cs: CounterStrategy, heuristic: HeuristicType, cs_id: Optional[int] = None) -> CounterTrace:
    return choose_one_with_heuristic(cts_from_cs(cs, cs_id), heuristic)


class CounterTraceLimitReached(Exception):
    """Internal signal that `extract_trace` has produced as many traces as asked for."""


_MAX_COUNTER_TRACES_ENV = "SPEC_REPAIR_MAX_COUNTER_TRACES"
DEFAULT_MAX_COUNTER_TRACES = 1000


def max_counter_traces() -> int:
    """
    How many counter-traces one counter-strategy may expand into. 0 is unbounded.

    `extract_trace` walks every path through the counter-strategy and keeps the
    ASP encoding of each, so its cost is the *number of paths* - exponential in
    the graph, not linear in it; on GenBuf an unbounded expansion exhausts
    memory. Every caller then runs a clingo solve *per* counter-trace in
    `filter_counter_traces`, so an unbounded count is unaffordable twice over.

    The cap is far above what the other case studies produce (a few
    counter-traces per counter-strategy), so it changes nothing for them.
    """
    raw = os.environ.get(_MAX_COUNTER_TRACES_ENV, "").strip()
    if not raw:
        return DEFAULT_MAX_COUNTER_TRACES
    try:
        value = int(raw)
    except ValueError:
        print(f"{_MAX_COUNTER_TRACES_ENV}={raw!r} is not an integer; "
              f"using {DEFAULT_MAX_COUNTER_TRACES}.")
        return DEFAULT_MAX_COUNTER_TRACES
    return max(value, 0)


def cs_to_named_cs_traces(cs: CounterStrategy) -> dict[str, str]:
    """
    Expand a counter-strategy into its counter-traces, up to `max_counter_traces()`.

    Truncation is announced rather than silent. Each counter-trace kept is a
    genuine counter-example, so a repair found from a truncated set is still a
    real repair - but the set is no longer every counter-example the strategy
    admits, and a branch that needed one of the discarded ones will not find it.
    That is a completeness limitation, and one worth seeing in the log.
    """
    trace_name_dict: dict[str, str] = {}
    limit = max_counter_traces()
    diverse = diverse_selection() and limit > 0
    try:
        extract_trace(cs, "", cs.initial_state, 0, "ini", trace_name_dict, limit + 1 if diverse else limit)
    except CounterTraceLimitReached:
        if diverse:
            print(f"Counter-strategy admits more than {limit} counter-traces; "
                  f"keeping one per transition ({_SELECTION_ENV}=diverse).")
            return transition_coverage_traces(cs)
        print(f"Counter-strategy expansion truncated at {limit} counter-traces "
              f"({_MAX_COUNTER_TRACES_ENV} to change it; 0 is unbounded). "
              f"The strategy admits more, and they are not being considered.")

    return trace_name_dict


_SELECTION_ENV = "SPEC_REPAIR_COUNTER_PLAY_SELECTION"


def diverse_selection() -> bool:
    """
    Whether a counter-strategy with more than `max_counter_traces()` counter-traces
    is cut down by `transition_coverage_traces` and `select_counter_traces`,
    rather than to the first ones in depth-first order. Off by default.
    """
    return os.environ.get(_SELECTION_ENV, "").strip().lower() == "diverse"


def _trace_name(steps: list) -> str:
    return "_".join(["ini"] + [t.target for t in steps])


def _ends(cs: CounterStrategy, steps: list) -> bool:
    """Whether `extract_trace` records the path `steps` at its last state (the same test it applies)."""
    state = steps[-1].target
    return _trace_name(steps).split("_").count(state) > 1 or state == cs.dead_state


def _path_trace(cs: CounterStrategy, steps: list) -> tuple[str, str]:
    """The counter-trace and the name that `extract_trace` records for the path `steps`."""
    output = ""
    for timepoint, t in enumerate(steps):
        output += vars_to_asp(cs.transitions_from(t.source)[0].inputs, timepoint)
        output += vars_to_asp(t.outputs, timepoint)
    name = _trace_name(steps)
    return re.sub("trace_name", name, output), name


def _shortest_prefixes(cs: CounterStrategy) -> dict[str, list]:
    """A shortest path from the initial state to every state reachable without ending."""
    prefixes: dict[str, list] = {cs.initial_state: []}
    queue = deque([cs.initial_state])
    while queue:
        state = queue.popleft()
        for t in cs.transitions_from(state):
            path = prefixes[state] + [t]
            if t.target not in prefixes and not _ends(cs, path):
                prefixes[t.target] = path
                queue.append(t.target)
    return prefixes


def _shortest_completion(cs: CounterStrategy, steps: list) -> Optional[list]:
    """`steps` extended, by as few transitions as found breadth-first, to where `extract_trace` records it."""
    if _ends(cs, steps):
        return steps
    queue = deque([steps])
    seen = {steps[-1].target}
    while queue:
        path = queue.popleft()
        for t in cs.transitions_from(path[-1].target):
            new_path = path + [t]
            if _ends(cs, new_path):
                return new_path
            if t.target not in seen and cs.transitions_from(t.target):
                seen.add(t.target)
                queue.append(new_path)
    return None


def coverage_paths(cs: CounterStrategy) -> list[list]:
    """For each transition reachable from the initial state, a short counter-play that takes it."""
    prefixes = _shortest_prefixes(cs)
    paths = []
    for t in cs.transitions:
        if t.source in prefixes:
            path = _shortest_completion(cs, prefixes[t.source] + [t])
            if path is not None:
                paths.append(path)
    return paths


def transition_coverage_traces(cs: CounterStrategy) -> dict[str, str]:
    """
    One counter-trace per transition of the counter-strategy, in the form of
    `extract_trace`: a shortest way to the transition, then a shortest way on to
    the dead state or a repeated state. Each is one of the counter-traces that
    the full expansion would produce, and there are at most as many as there are
    transitions, against exponentially many paths.
    """
    traces: dict[str, str] = {}
    for path in coverage_paths(cs):
        trace, name = _path_trace(cs, path)
        traces.setdefault(trace, name)
    return traces


def select_counter_traces(cts: list[CounterTrace]) -> list[CounterTrace]:
    """
    With `diverse_selection()`, at most `max_counter_traces()` of the filtered
    counter-traces: grouped by the guarantees they violate and by whether they
    end in a deadlock, taken in turn from each group, shortest first. Order is
    kept. Otherwise, `cts` unchanged.
    """
    limit = max_counter_traces()
    if not diverse_selection() or not limit or len(cts) <= limit:
        return cts
    groups: dict[tuple, list[CounterTrace]] = defaultdict(list)
    for ct in cts:
        groups[(tuple(sorted(ct.violated_guarantees)), ct.is_deadlock())].append(ct)
    queues = [deque(sorted(groups[k], key=lambda ct: (len(ct._path.split("_")), ct._path))) for k in sorted(groups)]
    chosen: set[int] = set()
    while len(chosen) < limit:
        for q in queues:
            if q and len(chosen) < limit:
                chosen.add(id(q.popleft()))
    return [ct for ct in cts if id(ct) in chosen]


def trace_replace_name(trace: str, old_name: str, new_name: str) -> str:
    reg = re.compile(rf"\b{old_name}\b")
    trace = reg.sub(new_name, trace)
    trace = re.sub(rf"(trace\({new_name})", rf"% CS_Path: {old_name}\n\n\1", trace)
    return trace


# TODO: replace traces as Dict with a Set[Tuple[str,str]]
def extract_trace(cs: CounterStrategy, output: str, state: str, timepoint: int, trace_name: str,
                  traces: dict[str, str], limit: int = 0) -> Optional[str]:
    # Terminate on reaching the dead state, or on detecting a cycle (the same
    # state appearing more than once in the path built so far).
    if trace_name.split("_").count(state) > 1 or state == cs.dead_state:
        return re.sub("trace_name", trace_name, output)
    transitions = cs.transitions_from(state)
    if not transitions:
        return None
    # Inputs (environment-controlled APs) are shared across all transitions
    # from the same source state, so it's safe to read them off the first one.
    env = transitions[0].inputs
    output += vars_to_asp(env, timepoint)
    for t in transitions:
        out_copy = deepcopy(output)
        out_copy += vars_to_asp(t.outputs, timepoint)
        new_trace_name = trace_name + "_" + t.target
        new_output = extract_trace(cs, out_copy, t.target, timepoint + 1, new_trace_name, traces, limit)
        if new_output is not None:
            traces[new_output] = new_trace_name
            # Checked here, where a trace is actually recorded, so the cap counts
            # kept traces rather than visited paths. Unwinding by exception
            # rather than by return: every frame below is mid-loop over its own
            # transitions, and there is no return value that means "stop" as
            # distinct from this path's existing "nothing to record".
            if limit and len(traces) >= limit:
                raise CounterTraceLimitReached
    return None


def vars_to_asp(assignments: dict[str, bool], timepoint: int) -> str:
    output = "\n".join(var_to_asp(var, value, timepoint) for var, value in assignments.items())
    output += "\n"  # TODO: consider removing this last line
    return output


def var_to_asp(var: str, value: bool, timepoint: int) -> str:
    suffix = "" if value else "not_"
    params = [var, str(timepoint), "trace_name"]
    return f"{suffix}holds_at({','.join(params)})."


# CODE BELOW DEALS WITH DEADLOCK COMPLETION
def complete_ct_from_ct(ct: CounterTrace, spec: list[str], entailed_list: list[str],
                        heuristic: HeuristicType = random_choice) -> CounterTrace:
    return choose_one_with_heuristic(complete_cts_from_ct(ct, spec, entailed_list), heuristic)


def complete_cts_from_ct(ct: CounterTrace, spec: ISpecification, entailed_list: list[str]) -> list[CounterTrace]:
    if ct.is_deadlock() and ct.get_name() in entailed_list:
        assignments = find_all_possible_deadlock_completion_assignments(ct, spec)
        complete_cts = [complete_ct_with_deadlock_assignment(ct, assignment) for assignment in assignments]
        unique_complete_cts = list(dict.fromkeys(complete_cts))
        return unique_complete_cts

    return [ct]


# TODO: rework this to not force breakings on guarantees outside of unrealisable cores
def find_all_possible_deadlock_completion_assignments(ct: CounterTrace, spec: ISpecification) -> List[List[AtomicProposition]]:
    asp = NewSpecEncoder.encode_ASP_deadlock_extension(spec, ct)
    out = run_clingo(asp, n_models=0)
    assignments = extract_answers("\n".join(out))
    if not assignments:
        raise ValueError("Not possible to complete the deadlock! There is no valid assignment that may "
                         "continue the trace. Some error must have occurred!")
    unrealisable_cores = get_unrealisable_core_expression_names(spec)
    guarantee_names = set(spec._formulas_df.loc[spec._formulas_df["type"] == GR1FormulaType.GAR,"name"].tolist())
    # A completion is admissible only if the completed counter-trace still satisfies the assumptions (truncated
    # semantics, same weak tail): with a real successor, X(true) holds at s_k, so an assumption G(X(true) -> psi)
    # now needs psi at s_k, and a completion that breaks an assumption makes the deadlock the environment's fault.
    assumption_names = {n.lower() for n in spec._formulas_df.loc[spec._formulas_df["type"] == GR1FormulaType.ASM, "name"]}
    possible_assignments, rejected_asm, rejected_core = [], 0, 0
    for atom_assignments, violated_expressions in assignments:
        if any(v.lower() in assumption_names for v in violated_expressions):
            rejected_asm += 1
        elif not violated_expressions.intersection(guarantee_names).issubset(unrealisable_cores):
            rejected_core += 1
        else:
            possible_assignments.append((atom_assignments, violated_expressions))
    print(f"DEADLOCK_COMPLETION ct={ct.get_name()} assignments={len(assignments)} rejected_assumptions={rejected_asm} "
          f"rejected_outside_cores={rejected_core} admitted={len(possible_assignments)}", flush=True)
    sorted_possible_assignments = sorted(possible_assignments, key=lambda x: len(x[0]))
    # TODO: introduce heuristic to enforce specific violation
    return [atom_assignments for atom_assignments, _ in sorted_possible_assignments]



def get_unrealisable_core_expression_names(spec: ISpecification) -> Set[str]:
    if gd_core_ablation.enabled():
        return set(gd_core_ablation.all_guarantee_names(spec))
    unrealisable_cores = run_all_unrealisable_cores(spec.to_str(is_to_compile=True))
    return set().union(*unrealisable_cores)


def extract_answers(clingo_output: str) -> List[Tuple[List[AtomicProposition], Set[str]]]:
    answers = {}
    current_answer = None

    for line in clingo_output.splitlines():
        # Detect start of an Answer block
        match = re.match(r"Answer:\s+(\d+)", line)
        if match:
            current_answer = int(match.group(1))
            answers[current_answer] = (list(), set())
            continue

        # Collect atoms for current answer. run_clingo splits an answer line into one atom per line only when it is
        # longer than 100 characters, so a short answer (few atoms, nothing violated) arrives on one line: read every
        # whitespace-separated atom (before 2026-12-04 such an answer was read as empty, and admitted).
        if current_answer is not None:
            line = line.strip()
            if line and not line.startswith(("SATISFIABLE", "Models", "Calls", "Time", "CPU Time")):
                for token in line.split():
                    atom_set_to = DeadlockAtomSet.pattern.match(token)
                    if atom_set_to:
                        atom_name = atom_set_to.group(DeadlockAtomSet.ATOM_NAME)
                        atom_value = atom_set_to.group(DeadlockAtomSet.ATOM_VALUE).lower() == "true"
                        answers[current_answer][0].append(AtomicProposition(name=atom_name, value=atom_value))
                    else:
                        violation_holds = DeadlockViolations.pattern.match(token)
                        if violation_holds:
                            violated_exp_name = violation_holds.group(DeadlockViolations.VIOLATED_EXP_NAME)
                            answers[current_answer][1].add(violated_exp_name)

    return list(answers.values())


# TODO: test prev_pump setting
def last_state(trace, prevs, offset=0):
    prevs = ["prev_" + x if not re.search("prev_", x) else x for x in prevs]
    last_timepoint: int = max(map(int, re.findall(r",(\d*),", trace)))
    if last_timepoint == 0 and offset != 0:
        return ()
    last_timepoint: int = last_timepoint - offset
    absent = re.findall(rf"not_holds_at\((.*),{last_timepoint}", trace)
    atoms = re.findall(rf"holds_at\((.*),{last_timepoint}", trace)
    assignments = [f"!{x}" if x in absent else x for x in atoms]
    if last_timepoint == 0:
        prev_assign = [f"!{x}" for x in prevs]
    else:
        prev_timepoint: int = last_timepoint - 1
        absent = re.findall(rf"not_holds_at\((.*),{prev_timepoint}", trace)
        prev_absent = [f"prev_{x}" for x in absent]
        prev_assign = [f"!{x}" if x in prev_absent else x for x in prevs]
    assignments += prev_assign
    variables = [re.sub(r"!", "", x) for x in assignments]
    assignments = [i for _, i in sorted(zip(variables, assignments))]
    return tuple(assignments)


def complete_ct_with_deadlock_assignment(ct: CounterTrace, assignment: list[AtomicProposition]):
    ct = deepcopy(ct)
    last_timepoint = max(re.findall(r",(\d*),", ct._raw_trace))
    timepoint = str(int(last_timepoint) + 1)
    asp = [f"{'' if atom_value.value else 'not_'}holds_at({atom_value.name},{timepoint},{ct._path})." for atom_value in assignment]
    ct._raw_trace = ct._raw_trace + '\n'.join(asp)
    ct._is_deadlock = False
    return ct


def next_possible_assignments(new_state, primed_expressions_cleaned, primed_expressions_cleaned_s, unprimed_expressions,
                              unprimed_expressions_s, variables):
    unsat_next_exp = unsat_nexts(new_state, primed_expressions_cleaned)

    unsat_next_exp_s = unsat_nexts(new_state, primed_expressions_cleaned_s)

    if unsat_next_exp + unsat_next_exp_s + unprimed_expressions + unprimed_expressions_s == []:
        # Pick random assignment
        vars = [var for var in variables if not re.search("prev_", var)]
        i = random.choice(range(2 ** len(vars)))
        # TODO: check possible differences between i random and i deterministic
        i = 0
        n = "{0:b}".format(i)
        assignments = '0' * (len(vars) - len(n)) + n
        assignments = [int(x) for x in assignments]
        state = ["!" + var if assignments[i] else var for i, var in enumerate(vars)]
        return [state], False
    return generate_model(unsat_next_exp + unprimed_expressions, unsat_next_exp_s + unprimed_expressions_s, variables,
                          force=True)


def unsat_nexts(new_state, primed_expressions_cleaned):
    if new_state == []:
        return []
    unsat_primed_exp = [expression for expression in primed_expressions_cleaned if not satisfies(expression, new_state)]
    output = [next_only(x, new_state) for x in unsat_primed_exp]
    output = [x for x in output if x != ""]
    return output


def next_only(x, new_state):
    disjuncts = x.split("|")
    disjuncts = [sub_next_only(dis) for dis in disjuncts if not no_next(dis)]
    return '|'.join(disjuncts)


def sub_next_only(dis):
    conjuncts = dis.split("&")
    output = '&'.join([re.sub(r"next\(([^\)]*)\)", r"\1", x) for x in conjuncts if re.search("next", x)])
    return re.sub(r"\(|\)", "", output)


def no_next(dis):
    conjuncts = dis.split("&")
    for conjunct in conjuncts:
        if re.search("next", conjunct):
            return False
    return True


def satisfies(expression, state):
    parser = SpectraFormulaParser()
    expression = parser.parse(expression)
    state = [set([atom for atom in state if "!" not in atom])]
    is_sat = satisfies_ltl_formula(expression, state)
    return is_sat
