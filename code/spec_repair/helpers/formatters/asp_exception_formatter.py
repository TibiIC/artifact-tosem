"""
The translation functions T and T' of Chapter 5 (thesis 2/11/2026), for one formula.

T  (Section 5.1): `format` with every is_*_exception flag off.
T' (Section 5.2): `format` with the flags of the operators being learned on. Each
flag only adds what its operator needs; a formula translated by T' with no
hypothesis rule for it behaves as under T, so leaving out the rules of an operator
that is not being learned gives an equivalent program.

Identifier paths (Definition identifier_paths): the i-th disjunct of a side has the
path i, numbered from 1, and its previous, current and next parts the paths (i,0),
(i,1) and (i,2). The path 0 of a consequent is reserved for the exception of a
response (Definition translation_of_phi_res_for_learning). Rules of parts equal to
top are left out, as they are inert.

An antecedent is read strongly: its root rules never read the weak time point, so a
next part fails at the last observed time point, and a formula is only triggered by
what has been observed. A consequent stays weak.

One extension to the grammar of Definition production_rules_for_gr1_formulas:
!PREV(x). The grammar has no negated previous literal, and !PREV(x) is not PREV(!x)
at time point 0, so it keeps the `not_prev` root of its own, at the path (i,3).
"""
from copy import deepcopy
from typing import List, Dict, Optional, Tuple

from py_ltl.formatter import ILTLFormatter
from py_ltl.formula import LTLFormula, AtomicProposition, Not, And, Or, Until, Next, Globally, Eventually, Implies, \
    Prev, Top, Bottom

from collections import defaultdict

from spec_repair.util.ltl_formula_util import get_disjuncts_from_disjunction, is_literal

PART_INDEX = {"prev": 0, "current": 1, "next": 2, "not_prev": 3}
EXCEPTION_PATH = (0,)


def _observed_only(side: str) -> List[str]:
    """Definition translation_of_phi_ca: the strong reading of an antecedent."""
    return ["not weak_timepoint(T2,S)"] if side == "antecedent" else []


def path_term(path: Tuple[int, ...]) -> str:
    """A one-element path is the integer itself, as in the examples of Chapter 5."""
    return str(path[0]) if len(path) == 1 else "(" + ",".join(map(str, path)) + ")"


class ASPExceptionFormatter(ILTLFormatter):
    def __init__(
            self,
            is_antecedent_exception: bool = False,
            is_consequent_exception: bool = False,
            is_eventually_exception: bool = False,
    ):
        self.is_antecedent_exception = is_antecedent_exception
        self.is_consequent_exception = is_consequent_exception
        self.is_eventually_exception = is_eventually_exception

    def format(self, formula: LTLFormula) -> str:
        # Never risk modifying the original formula
        formula = deepcopy(formula)
        if isinstance(formula, Top) or isinstance(formula, Bottom):
            raise ValueError("Top and Bottom are not supported in this formula")
        elif not isinstance(formula, Globally):
            return self.format_initial(formula)
        else:
            return self.format_invariant(formula.formula)

    def format_initial(self, this_formula: LTLFormula) -> str:
        """Definitions translation_of_phi_ini and translation_of_phi_ini_for_learning."""
        match this_formula:
            case Globally(formula=formula):
                raise ValueError("Globally operator not supported in this formula")
            case Implies(left=lhs, right=rhs):
                sections = self._side("antecedent", lhs, time=0, exception=False)
                sections += self._side("consequent", rhs, time=0, exception=False)
            case _:
                sections = [_rule("antecedent_holds({name},0,S)", ["trace(S)", "timepoint(0,S)"])]
                sections += self._side("consequent", this_formula, time=0, exception=False)
        return "\n\n".join(sections)

    def format_invariant(self, this_formula: LTLFormula) -> str:
        match this_formula:
            case Implies(left=lhs, right=rhs):
                antecedent, consequent = lhs, rhs
            case _:
                antecedent, consequent = None, this_formula
        sections = self._antecedent(antecedent)
        if isinstance(consequent, Eventually):
            sections += self._response_consequent(consequent)
        else:
            sections += self._invariant_consequent(consequent)
        return "\n\n".join(sections)

    def _antecedent(self, antecedent: Optional[LTLFormula]) -> List[str]:
        assert not isinstance(antecedent, Eventually)
        if antecedent is None:
            return [self._conj_rule("antecedent", {}, (1,), "T", self._antecedent_guard((1,), "T"))]
        return self._side("antecedent", antecedent, time="T", exception=self.is_antecedent_exception)

    def _antecedent_guard(self, path, time) -> List[str]:
        if not self.is_antecedent_exception:
            return []
        return [f"not antecedent_exception({{name}},{path_term(path)},{time},S)"]

    def _side(self, side: str, formula: LTLFormula, time, exception: bool) -> List[str]:
        """Definitions translation_of_phi_dnf and translation_of_phi_conj, item 1."""
        sections = []
        for i, disjunct in enumerate(get_disjuncts_from_disjunction(formula), 1):
            parts = reformat_conjunction_to_op_atom_conjunction(disjunct)
            guard = self._antecedent_guard((i,), time) if exception else []
            sections.append(self._conj_rule(side, parts, (i,), time, guard))
            sections += self._part_roots(side, parts, (i,))
        return sections

    def _invariant_consequent(self, consequent: LTLFormula) -> List[str]:
        """Definition translation_of_phi_conj_for_learning, item 2, over a phi^dnf."""
        sections = []
        for i, disjunct in enumerate(get_disjuncts_from_disjunction(consequent), 1):
            parts = reformat_conjunction_to_op_atom_conjunction(disjunct)
            if not self.is_eventually_exception:
                sections.append(self._conj_rule("consequent", parts, (i,), "T", []))
                sections += self._part_roots("consequent", parts, (i,))
                continue
            sections.append(self._conj_rule("consequent", parts, (i,), "T", ["not ev_temp_op({name})"]))
            sections.append(_rule("consequent_holds({name},T,S)", [
                "trace(S)", "timepoint(T,S)",
                f"root_consequent_holds(eventually,{{name}},{path_term((i,))},T,S)",
                "ev_temp_op({name})"]))
            sections.append(self._conj_root("consequent", parts, (i,)))
            sections += self._part_roots("consequent", parts, (i,))
        if self.is_consequent_exception:
            # Definition translation_of_phi_inv_for_learning
            sections.append(_rule("consequent_holds({name},T,S)", [
                "trace(S)", "timepoint(T,S)", "consequent_exception({name},T,S)", "not ev_temp_op({name})"]))
        return sections

    def _response_consequent(self, consequent: Eventually) -> List[str]:
        """Definitions translation_of_phi_res and translation_of_phi_res_for_learning."""
        sections = []
        for i, disjunct in enumerate(get_disjuncts_from_disjunction(consequent.formula), 1):
            parts = reformat_conjunction_to_op_atom_conjunction(disjunct)
            sections.append(_rule("consequent_holds({name},T,S)", [
                "trace(S)", "timepoint(T,S)",
                f"root_consequent_holds(eventually,{{name}},{path_term((i,))},T,S)"]))
            sections.append(self._conj_root("consequent", parts, (i,)))
            sections += self._part_roots("consequent", parts, (i,))
        if self.is_consequent_exception:
            # Definition translation_of_phi_res_for_learning, its i=0
            sections.append(_rule("consequent_holds({name},T,S)", [
                "trace(S)", "timepoint(T,S)",
                f"root_consequent_holds(eventually,{{name}},{path_term(EXCEPTION_PATH)},T,S)"]))
            sections.append(_rule(f"root_consequent_holds(OP,{{name}},{path_term(EXCEPTION_PATH)},T1,S)",
                                  _op_body() + ["consequent_exception({name},T2,S)"]))
        return sections

    def _conj_rule(self, side, parts, path, time, guard) -> str:
        """Definition translation_of_phi_conj, item 1. Parts equal to top have no root atom."""
        body = ["trace(S)", f"timepoint({time},S)"] + _root_atoms(side, parts, path, time) + list(guard)
        return _rule(f"{side}_holds({{name}},{time},S)", body)

    def _conj_root(self, side, parts, path) -> str:
        """Definition translation_of_phi_conj, item 2, without the rules of its parts."""
        return _rule(f"root_{side}_holds(OP,{{name}},{path_term(path)},T1,S)",
                     _op_body() + _root_atoms(side, parts, path, "T2"))

    def _part_roots(self, side, parts, path) -> List[str]:
        """Definition translation_of_phi_ca, once per part that is not top."""
        sections = []
        for op, atoms in parts.items():
            part_path = path + (PART_INDEX[op],)
            if op == "not_prev":
                sections += self._not_prev_roots(side, atoms, part_path)
            else:
                sections.append(_rule(f"root_{side}_holds(OP,{{name}},{path_term(part_path)},T1,S)",
                                      _op_body() + [self.format_exp(atom) for atom in atoms if not isinstance(atom, Top)]
                                      + _observed_only(side)))
        return sections

    def _not_prev_roots(self, side, atoms, path) -> List[str]:
        # !Prev(x): true, vacuously, at the trace's first timepoint, and at any
        # later timepoint true iff x did not hold at the predecessor.
        [literal] = atoms
        negated = negate_literal(literal)
        head = f"root_{side}_holds(not_prev,{{name}},{path_term(path)},T1,S)"
        return [_rule(head, ["trace(S)", "timepoint(T1,S)", "not prev_timepoint_exists(T1,S)"]),
                _rule(head, ["trace(S)", "timepoint(T1,S)", "timepoint(T2,S)",
                             "timepoint_of_op(prev,T1,T2,S)", self.format_exp(negated)] + _observed_only(side))]

    def format_exp(self, this_formula: LTLFormula) -> str:
        """Definition translation_of_phi_a."""
        match this_formula:
            case AtomicProposition(name=name, value=value):
                if value is True:
                    return f"holds_at({name},T2,S)"
                elif value is False:
                    return f"not_holds_at({name},T2,S)"
                else:
                    raise ValueError(f"Unsupported value for atomic proposition: {value}")
            case Not(formula=formula):
                if isinstance(formula, AtomicProposition):
                    return self.format_exp(negate_literal(formula))
                raise ValueError("Not operator not supported for this formula")
            case Bottom():
                return "false"
            case _:
                raise NotImplementedError(f"Formatter not implemented for: {type(this_formula)}")


def _rule(head: str, body: List[str]) -> str:
    return head + ":-\n\t" + ",\n\t".join(body) + "."


def _op_body() -> List[str]:
    return ["trace(S)", "timepoint(T1,S)", "timepoint(T2,S)", "temporal_operator(OP)", "timepoint_of_op(OP,T1,T2,S)"]


def _root_atoms(side, parts, path, time) -> List[str]:
    return [f"root_{side}_holds({op},{{name}},{path_term(path + (PART_INDEX[op],))},{time},S)" for op in parts]


def reformat_conjunction_to_op_atom_conjunction(this_formula) -> Dict[str, List[LTLFormula]]:
    match this_formula:
        case AtomicProposition(name=name, value=value):
            return {"current": [this_formula]}
        case Not(formula=formula):
            if isinstance(formula, AtomicProposition):
                return {"current": [this_formula]}
            elif isinstance(formula, Prev):
                inner = formula.formula
                if not is_literal(inner):
                    raise ValueError(
                        "!Prev(...) is only supported when Prev wraps a single literal - "
                        f"got: {type(inner)}"
                    )
                return {"not_prev": [inner]}
            else:
                raise ValueError("Not operator not supported for this formula")
        case And(left=lhs, right=rhs):
            lhs_format = reformat_conjunction_to_op_atom_conjunction(lhs)
            rhs_format = reformat_conjunction_to_op_atom_conjunction(rhs)
            return merge_dicts(lhs_format, rhs_format)
        case Or(left=lhs, right=rhs):
            raise ValueError("Or operator not supported for this operation")
        case Implies(left=lhs, right=rhs):
            raise ValueError("Implies operator not supported for this operation")
        case Next(formula=formula):
            if isinstance(formula, And):
                inner_format = reformat_conjunction_to_op_atom_conjunction(formula)
                assert inner_format.keys() == {"current"}
                return {"next": inner_format["current"]}
            assert isinstance(formula, AtomicProposition) or isinstance(formula, Not) or isinstance(formula, Top) or isinstance(formula, Bottom)
            return {"next": [formula]}
        case Prev(formula=formula):
            if isinstance(formula, And):
                inner_format = reformat_conjunction_to_op_atom_conjunction(formula)
                assert inner_format.keys() == {"current"}
                return {"prev": inner_format["current"]}
            assert isinstance(formula, AtomicProposition) or isinstance(formula, Not) or isinstance(formula, Top) or isinstance(formula, Bottom)
            return {"prev": [formula]}
        case Globally(formula=formula):
            raise ValueError("Implies operator not supported for this operation")
        case Top():
            return {}
        case Bottom():
            return {"current": [this_formula]}
        case _:
            raise NotImplementedError(f"Reformatter not implemented for: {type(this_formula)}")


def negate_literal(literal: LTLFormula) -> LTLFormula:
    if isinstance(literal, AtomicProposition):
        return AtomicProposition(literal.name, not literal.value)
    if isinstance(literal, Not) and isinstance(literal.formula, AtomicProposition):
        inner = literal.formula
        return AtomicProposition(inner.name, not inner.value)
    raise ValueError(f"Cannot negate a non-literal: {type(literal)}")


def merge_dicts(*dicts):
    result = defaultdict(list)
    for d in dicts:
        for key, value in d.items():
            result[key].extend(value)
    return dict(result)
