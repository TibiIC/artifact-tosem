import re
from typing import Optional

from spec_repair.ltl_types import GR1FormulaType, LTLFiltOperation
from spec_repair.util.formula_string_util import strip_vars
from spec_repair.util.asp_trace_util import simplify_assignments
from spec_repair.util.formula_string_util import shift_prev_to_next


class Spec:
    def __init__(self, spec: str):
        self.text: str = spec

    def swap_rule(self, name: str, new_rule: str):
        # Use re.sub with a callback function to replace the next line after the pattern
        def replace_line(match):
            name_line = match.group(0)
            rule_line = match.group(2)
            indentation = re.search(r'^\s*', rule_line).group(0)  # Capture the indentation
            new_rule_line = f"{indentation}{new_rule}\n"
            return name_line.replace(rule_line, new_rule_line, 1)

        # Find the pattern and replace the next line following it
        regex_pattern = re.compile(rf'({re.escape(name)}.*?\n)((.*?)\n)', re.DOTALL)
        self.text = re.sub(regex_pattern, replace_line, self.text)

    def __eq__(self, other):
        asm_eq = self.equivalent_to(other, GR1FormulaType.ASM)
        if not asm_eq:
            return False
        gar_eq = self.equivalent_to(other, GR1FormulaType.GAR)
        return asm_eq and gar_eq

    def __ne__(self, other):
        # Define the not equal comparison
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return self.text.__hash__()

    def to_spot(self, exp_type: Optional[GR1FormulaType] = None, ignore_initial: bool=False) -> str:
        """
        Returns spec as string that can be operated on by SPOT
        """
        exps_asm = extract_GR1_expressions_of_type_spot(str(GR1FormulaType.ASM), self.text.split("\n"), ignore_initial)
        exps_gar = extract_GR1_expressions_of_type_spot(str(GR1FormulaType.GAR), self.text.split("\n"), ignore_initial)
        match exp_type:
            case GR1FormulaType.ASM:
                return exps_asm
            case GR1FormulaType.GAR:
                return exps_gar
            case _:
                exps = f"({exps_asm})->({exps_gar})"
                return exps

    def implied_by(self, other, formula_type: Optional[GR1FormulaType] = None):
        return other.implies(self, formula_type)

    def implies(self, other, formula_type: Optional[GR1FormulaType] = None):
        ltl_op = LTLFiltOperation.IMPLIES
        return self.compare_to(other, formula_type, ltl_op)

    def equivalent_to(self, other, formula_type: GR1FormulaType):
        ltl_op = LTLFiltOperation.EQUIVALENT
        return self.compare_to(other, formula_type, ltl_op)

    def compare_to(self, other, formula_type: GR1FormulaType, ltl_op: LTLFiltOperation):
        this_exps = self.to_spot(formula_type)
        other_exps = other.to_spot(formula_type)
        return is_left_cmp_right(this_exps, ltl_op, other_exps)

    def get_spec(self):
        return self.text

    def is_equivalent_to_spot(self, spot_formula: str, formula_type: Optional[GR1FormulaType]=None, ignore_initial=False) -> bool:
        this_formula = self.to_spot(formula_type, ignore_initial)
        return is_left_cmp_right(this_formula, LTLFiltOperation.EQUIVALENT, spot_formula)

    def is_trivial_true(self, formula_type: Optional[GR1FormulaType]=None, ignore_initial=False) -> bool:
        return self.is_equivalent_to_spot("G(true)", formula_type, ignore_initial)

    def is_trivial_false(self, formula_type: Optional[GR1FormulaType]=None, ignore_initial=False) -> bool:
        return self.is_equivalent_to_spot("G(false)", formula_type, ignore_initial)


def is_left_cmp_right(this_exps: str, ltl_op: LTLFiltOperation, other_exps: str) -> bool:
    """
    The comparison `SpectraSpecification` makes, so both follow
    `config.COMPARISON_SEMANTICS`.
    """
    # Imported here: spectra_specification loads the whole model package.
    from spec_repair.model.spectra_specification import are_equivalent, does_left_imply_right
    match ltl_op:
        case LTLFiltOperation.EQUIVALENT:
            return are_equivalent(this_exps, other_exps)
        case LTLFiltOperation.IMPLIES:
            return does_left_imply_right(this_exps, other_exps)
        case _:
            raise ValueError(f"no comparison for {ltl_op}")


def extract_GR1_expressions_of_type_spot(exp_type: str, spec: list[str], ignore_initial: bool = False) -> str:
    variables = strip_vars(spec)
    spec = simplify_assignments(spec, variables)
    formulas = [re.sub(r"\s", "", spec[i + 1]) for i, line in enumerate(spec) if re.search(f"^{exp_type}", line)]
    if ignore_initial:
        formulas = [formula for formula in formulas if re.search(f"GF?\(", formula)]
    formulas = [shift_prev_to_next(formula, variables) for formula in formulas]
    if any([re.search("PREV", x) for x in formulas]):
        raise Exception("There are still PREVs in the expressions!")
    exp_conj = re.sub(";", "", '&'.join(formulas))
    return exp_conj
