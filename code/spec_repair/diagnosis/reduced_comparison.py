"""
Implication between formula sets, with each set shrunk first (evaluation only).

Comparing two specifications asks whether the conjunction of one formula set
implies the conjunction of another. On genbuf the sets hold about 65 formulas
over 24 variables, and a single ltlfilt check on the whole conjunctions did not
finish within an hour. Two exact reductions make the checks smaller:

* `reduce_formulas` drops a formula when the rest of the set already implies
  it: textual duplicates, then one formula per equivalence class, then any
  formula implied by another one alone, and last any formula implied by the
  conjunction of all the others (each such check has its own time limit, and a
  check that runs out keeps the formula, which is always safe). The conjunction
  of what is kept is equivalent to the conjunction of the set.
* `set_implies` checks `/\\L => /\\R` as `/\\L => r` for each r in R, which is the
  same question asked in pieces.

Neither changes a verdict; both only change what Spot is given. Comparisons run
under `config.COMPARISON_SEMANTICS`, as everywhere else.
"""
import os
import signal
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from spec_repair.ltl_types import GR1FormulaType
from spec_repair.util.path_semantics import current_semantics


def spot_formulas(spec, formula_type: GR1FormulaType) -> List[str]:
    """The formulas of one type of `spec`, each in Spot syntax, in file order."""
    df = spec._formulas_df
    return [f.to_str(formatter=f.spot_formatter) for f in df[df["type"] == formula_type]["formula"]]


def _conj(formulas: List[str]) -> str:
    return " & ".join(f"({f})" for f in formulas) if formulas else "true"


def translate_and_simplify(formulas: List[str]) -> List[str]:
    """
    Each formula translated by the current semantics (for TRUNCATED, the plain LTL
    formula over ALIVE it is compared as), then simplified by Spot (`ltlfilt -r`).
    Spot's simplification preserves equivalence over infinite words, which is the
    reading of the translated formula, so the truncated meaning is unchanged.
    """
    from spec_repair.model.spectra_specification import _ltlfilt_cmd, _raise_stack_limit
    sem = current_semantics()
    translated = [sem.translate(f) for f in formulas]
    if not translated:
        return []
    proc = subprocess.run([_ltlfilt_cmd(), "-r", "-F", "-"], input="\n".join(translated) + "\n",
                          capture_output=True, text=True, preexec_fn=_raise_stack_limit)
    out = [l for l in proc.stdout.splitlines() if l.strip()]
    if proc.returncode != 0 or len(out) != len(translated):
        raise RuntimeError(f"ltlfilt -r failed (exit {proc.returncode}): {proc.stderr.strip()[:300]}")
    return out


def implies(left: str, right: str, timeout: Optional[float] = None,
            translated: bool = False) -> Optional[bool]:
    """
    `left => right` on the paths of the current semantics; None if ltlfilt ran out
    of `timeout`. With `translated`, both are already translated (and possibly
    simplified) and only the domain is added.
    """
    from spec_repair.model.spectra_specification import _ltlfilt_cmd, _raise_stack_limit
    sem = current_semantics()
    lhs = sem.within_domain(left if translated else sem.translate(left))
    rhs = sem.within_domain(right if translated else sem.translate(right))
    # The formulas go in on stdin: genbuf's conjunctions exceed the argument limit.
    cmd = [_ltlfilt_cmd(), "-c", "-F", "-", "--imply", rhs]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, start_new_session=True, preexec_fn=_raise_stack_limit)
    try:
        out, err = proc.communicate(lhs + "\n", timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        return None
    line = out.strip().splitlines()[-1] if out.strip() else ""
    if line not in ("0", "1"):
        raise RuntimeError(f"ltlfilt failed (exit {proc.returncode}): {err.strip()[:500]}")
    return line == "1"


@dataclass
class Reduction:
    kept: List[str]
    size: int
    dropped_duplicate: int = 0
    dropped_by_one: int = 0
    dropped_by_rest: int = 0
    undecided_by_rest: int = 0
    checks: int = 0


def reduce_formulas(formulas: List[str], rest_timeout: Optional[float] = 600.0,
                    pair_timeout: Optional[float] = 60.0, translated: bool = False,
                    pairwise: bool = True) -> Reduction:
    """A subset of `formulas` whose conjunction is equivalent to the conjunction of all of them."""
    red = Reduction(kept=[], size=len(formulas))
    seen = []
    for f in formulas:
        if f in seen:
            red.dropped_duplicate += 1
        else:
            seen.append(f)
    # One formula alone implying another: keep the first of each equivalence class,
    # and drop anything strictly implied by a formula that is itself kept.
    n = len(seen) if pairwise else 0
    # The pairwise pass costs n^2 checks. It can be skipped: the pass below,
    # which drops each formula the rest of the set implies, also leaves one
    # formula per equivalence class, in n checks.
    imp: Dict[Tuple[int, int], Optional[bool]] = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                imp[(i, j)] = implies(seen[i], seen[j], timeout=pair_timeout, translated=translated)
                red.checks += 1
    dropped = set()
    for j in range(n):
        for i in range(n):
            if i == j or i in dropped or not imp[(i, j)]:
                continue
            equivalent = bool(imp[(j, i)])
            if not equivalent or i < j:       # strictly stronger, or an earlier equivalent
                dropped.add(j)
                break
    red.dropped_by_one = len(dropped)
    kept = [seen[k] for k in range(len(seen)) if k not in dropped]
    # The conjunction of the others implying a formula. Each drop keeps the conjunction
    # equivalent, so the later checks are made against what is left.
    k = 0
    while k < len(kept):
        others = kept[:k] + kept[k + 1:]
        answer = implies(_conj(others), kept[k], timeout=rest_timeout, translated=translated) if others else False
        red.checks += 1
        if answer:
            kept.pop(k)
            red.dropped_by_rest += 1
        else:
            red.undecided_by_rest += answer is None
            k += 1
    red.kept = kept
    return red


@dataclass
class SetImplication:
    holds: Optional[bool]               # None if some piece ran out of time and none failed
    pieces: int = 0
    undecided: List[str] = field(default_factory=list)


def set_implies(left: List[str], right: List[str], timeout: Optional[float] = None,
                translated: bool = False) -> SetImplication:
    """/\\left => /\\right, asked as /\\left => r for each r in right."""
    result = SetImplication(holds=True)
    left_conj = _conj(left)
    left_set = set(left)
    for r in right:
        if r in left_set:
            continue
        result.pieces += 1
        answer = implies(left_conj, r, timeout=timeout, translated=translated)
        if answer is False:
            result.holds = False
            return result
        if answer is None:
            result.undecided.append(r)
    if result.undecided:
        result.holds = None
    return result
