"""
Implication between formula sets that share most of their formulas (evaluation only).

`/\\L => r` is first asked of a subset `sub` of L: if `/\\sub => r` holds, so does
`/\\L => r`. If not, Spot gives a word that satisfies `/\\sub` and violates r. When
every formula of L accepts that word, it satisfies `/\\L`, so `/\\L => r` fails and the
word is the witness. Otherwise the formulas of L that reject it join `sub`, and the
check is asked again. `sub` only grows, so at worst it reaches L, the plain check.

`sub` starts as the formulas of L that share r's root: the name without its variant
suffix (unnamed_assumption_10_3 -> unnamed_assumption_10). On genbuf the repairs split
two roots of 28 into variants and keep the rest, so most checks stay within one root.
Roots only choose where to start; the verdicts do not depend on them.

Words are made concrete before they are tested: Spot's word letters may leave atoms
unset, and a formula "accepting" such a word only says that some completion of it is
accepted. Every atom left unset is made false, and the word is checked to still satisfy
`/\\sub` and violate r. It should: each letter is a cube labelling an accepting run, so
every completion follows the same run. Should the check ever fail, the piece falls back
to the plain check of `/\\L => r`, and is counted.
"""
import re
import subprocess
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from spec_repair.util.path_semantics import current_semantics

_ROOT = re.compile(r"^(.*?_\d+)_\d+$")
spot_calls = 0


def root(name: str) -> str:
    match = _ROOT.match(name)
    return match.group(1) if match else name


def _conj(formulas: List[str]) -> str:
    return " & ".join(f"({f})" for f in formulas) if formulas else "true"


def _spot(tool: str, args: List[str], lines: List[str]) -> str:
    from spec_repair.model.spectra_specification import _ltlfilt_cmd, _raise_stack_limit
    global spot_calls
    spot_calls += 1
    cmd = [_ltlfilt_cmd().rsplit("ltlfilt", 1)[0] + tool] + args
    proc = subprocess.run(cmd, input="\n".join(lines) + "\n", capture_output=True, text=True,
                          preexec_fn=_raise_stack_limit)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"{tool} failed (exit {proc.returncode}): {proc.stderr.strip()[:500]}")
    return proc.stdout


def atoms(formulas: List[str]) -> List[str]:
    out = _spot("ltlfilt", ["-F", "-", "--format=%[n]x"], formulas)
    return sorted({a for line in out.splitlines() for a in line.split()})


def counterexample(sub: List[str], r: str) -> Optional[str]:
    """A word of D(/\\sub) & !D(r), or None if D(/\\sub) => D(r)."""
    sem = current_semantics()
    # Any automaton for the language will do: skipping Spot's simplifications (--low --any)
    # took one genbuf check from 340 s to 0.4 s.
    word = _spot("ltl2tgba", ["--low", "--any", "-F", "-", "--stats=%w"],
                 [f"({sem.within_domain(_conj(sub))}) & !({sem.within_domain(r)})"])
    return word.strip() or None


def concrete(word: str, names: List[str]) -> str:
    """`word` with every atom of `names` set in every letter (unset atoms false)."""
    def letter(cube: str) -> str:
        if "|" in cube:
            raise ValueError(f"letter is not a cube: {cube}")
        lits = {} if cube.strip() in ("1", "true") else \
            {l.strip().lstrip("!"): not l.strip().startswith("!") for l in cube.split("&")}
        return " & ".join(a if lits.get(a, False) else f"!{a}" for a in names)
    prefix, _, cycle = word.partition("cycle{")
    if not cycle.endswith("}"):
        raise ValueError(f"not a lasso word: {word}")
    steps = [s for s in prefix.split(";") if s.strip()]
    loop = cycle[:-1].split(";")
    head = "".join(f"{letter(s)}; " for s in steps)
    return head + "cycle{" + "; ".join(letter(s) for s in loop) + "}"


def rejecting(formulas: List[str], word: str) -> List[int]:
    """Indices of the formulas f whose D(f) does not accept the concrete `word`."""
    sem = current_semantics()
    # Each automaton named by its formula's line; cheap translations (--low --any), as in
    # `counterexample`: ltlfilt --accept-word simplifies fully, which took minutes on genbuf.
    auts = _spot("ltl2tgba", ["--low", "--any", "-F", "-", "--name=%L"], [sem.within_domain(f) for f in formulas])
    out = _spot("autfilt", [f"--accept-word={word}", "--stats=%M"], [auts])
    accepted = {int(l) - 1 for l in out.split()}
    return [i for i in range(len(formulas)) if i not in accepted]


@dataclass
class Piece:
    right: str
    root: str
    holds: bool
    sub_size: int
    rounds: int
    seconds: float
    witness: Optional[str] = None
    fallback: bool = False


def implies_by_roots(left: List[Tuple[str, str]], right: Tuple[str, str], names: List[str]) -> Piece:
    """/\\L => r for L, r given as (root, formula); `names` are the atoms of both."""
    t0 = time.time()
    r_root, r = right
    formulas = [f for _, f in left]
    sub = {i for i, (k, _) in enumerate(left) if k == r_root}
    rounds = 0
    while True:
        rounds += 1
        word = counterexample([formulas[i] for i in sorted(sub)], r)
        if word is None:
            return Piece(r, r_root, True, len(sub), rounds, time.time() - t0)
        word = concrete(word, names)
        rej = set(rejecting(formulas, word))
        if rejecting([r], word) != [0] or rej & sub:
            holds = counterexample(formulas, r) is None
            return Piece(r, r_root, holds, len(formulas), rounds, time.time() - t0, fallback=True)
        if not rej:
            return Piece(r, r_root, False, len(sub), rounds, time.time() - t0, word)
        sub |= rej


@dataclass
class RootImplication:
    holds: bool
    pieces: List[Piece] = field(default_factory=list)
    skipped: int = 0                 # pieces whose formula is already in L


def set_implies_by_roots(left: List[Tuple[str, str, str]], right: List[Tuple[str, str, str]],
                         log=None) -> RootImplication:
    """
    /\\L => /\\R, asked as /\\L => r for each r in R, stopping at the first that fails.
    Each formula comes as (name, Spot form, translated form); an r whose Spot form or
    translated form is in L is skipped.
    """
    spot_l, tr_l = {s for _, s, _ in left}, {t for _, _, t in left}
    lhs = [(root(n), t) for n, _, t in left]
    names = None
    result = RootImplication(holds=True)
    for n, s, t in right:
        if s in spot_l or t in tr_l:
            result.skipped += 1
            continue
        if names is None:
            names = atoms([t for _, _, t in left] + [t for _, _, t in right]
                          + [current_semantics().within_domain("true")])
        piece = implies_by_roots(lhs, (root(n), t), names)
        result.pieces.append(piece)
        if log:
            log(piece)
        if not piece.holds:
            result.holds = False
            break
    return result
