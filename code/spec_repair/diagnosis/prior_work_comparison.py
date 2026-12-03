"""
Where a prior-work adaptation sits against this method's solutions.

Buckworth et al. return one specification per run; this method returns a set.
The comparison asks, per (specification, trace), how the one compares with each
of the set under the preference of Chapter 4: stronger assumptions and stronger
guarantees are preferred. For specifications S (ours) and B (theirs),

    S >= B   iff   A_S implies A_B   and   G_S implies G_B

and S > B when S >= B and not B >= S. B is then classified as

* `equivalent`  some S has S >= B and B >= S;
* `dominated`   otherwise, some S > B;
* `preferred`   B > S for every S;
* `incomparable` none of the above (it may still beat some S, counted apart).

The comparison is made on the raw solutions of the search, before
post-processing.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from spec_repair.ltl_types import GR1FormulaType


@dataclass
class Relation:
    ours_ge: bool      # S >= B
    theirs_ge: bool    # B >= S

    @property
    def kind(self) -> str:
        if self.ours_ge and self.theirs_ge:
            return "equivalent"
        if self.ours_ge:
            return "ours_better"
        if self.theirs_ge:
            return "theirs_better"
        return "incomparable"


@dataclass
class Comparison:
    relations: List[Relation] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        kinds = [r.kind for r in self.relations]
        if not kinds:
            return "no_solutions_of_ours"
        if "equivalent" in kinds:
            return "equivalent"
        if "ours_better" in kinds:
            return "dominated"
        if all(k == "theirs_better" for k in kinds):
            return "preferred"
        return "incomparable"

    def count(self, kind: str) -> int:
        return sum(r.kind == kind for r in self.relations)


def at_least_as_preferred(s, b) -> bool:
    """s >= b: s has assumptions and guarantees at least as strong as b's."""
    return s.implies(b, GR1FormulaType.ASM) and s.implies(b, GR1FormulaType.GAR)


def compare(theirs, ours: list) -> Comparison:
    return Comparison([Relation(at_least_as_preferred(s, theirs), at_least_as_preferred(theirs, s))
                       for s in ours])


_TAUTOLOGY: dict = {}


def is_tautology(formula: str) -> bool:
    """Is `formula` equivalent to true? Memoised: solutions of one trace share most formulas."""
    if formula not in _TAUTOLOGY:
        from spec_repair.model.spectra_specification import are_equivalent
        _TAUTOLOGY[formula] = are_equivalent(formula, "true")
    return _TAUTOLOGY[formula]


def tautologies(spec) -> List[str]:
    """Names of the formulas of `spec` that are equivalent to true."""
    return [row["name"] for _, row in spec._formulas_df.iterrows() if is_tautology(str(row["formula"]))]


RESPONSE_PATTERN = "pRespondsToS"


def expand_response_patterns(spec_txt: str) -> str:
    """Their tool writes `G(s -> F(p))` as Spectra's `pRespondsToS(s, p)` and appends the
    pattern's definition, which our parser does not read. Puts the formula back and
    drops the definition. The pattern is Spectra's response pattern, so the two agree."""
    out, i = [], 0
    while True:
        j = spec_txt.find(RESPONSE_PATTERN + "(", i)
        if j < 0:
            out.append(spec_txt[i:])
            return "".join(out)
        start = spec_txt.rfind("\n", 0, j) + 1
        if spec_txt[start:j].strip() == "pattern":
            k = spec_txt.index("{", j)
            depth = 0
            for k in range(k, len(spec_txt)):
                depth += {"{": 1, "}": -1}.get(spec_txt[k], 0)
                if depth == 0:
                    break
            out.append(spec_txt[i:start])
            i = k + 1
            continue
        args, depth, k = [""], 0, j + len(RESPONSE_PATTERN) + 1
        while depth or spec_txt[k] != ")":
            ch = spec_txt[k]
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if ch == "," and depth == 0:
                args.append("")
            else:
                args[-1] += ch
            k += 1
        s_arg, p_arg = (a.strip() for a in args)
        out.append(spec_txt[i:j] + f"G(({s_arg}) -> F({p_arg}))")
        i = k + 1


def admits_trace(spec, trace_lines) -> Optional[bool]:
    """Does the violation trace satisfy the assumptions of `spec`?"""
    from spec_repair.components.learners.optimising_final_spec_learner import OptimisingSpecLearner
    from spec_repair.components.new_spec_encoder import get_violated_expression_names_of_type
    from spec_repair.enums import Learning
    from spec_repair.exceptions import NoViolationException
    try:
        violations = OptimisingSpecLearner().get_spec_violations(
            spec, trace_lines, [], Learning.ASSUMPTION_WEAKENING)
    except NoViolationException:
        return True
    return not get_violated_expression_names_of_type(violations, "assumption")
