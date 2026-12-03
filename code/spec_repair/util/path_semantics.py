"""
Which paths a semantic comparison of formulas quantifies over.

Every equivalence and implication between formulas or specifications goes
through `current_semantics()`: `SpectraSpecification.equivalent_to`, `implies`
and `implied_by`, `GR1Formula.__eq__`, the legacy `Spec` wrapper, and the
canonical forms of `five_step` and `directed_merging`. The choice is
`config.COMPARISON_SEMANTICS`, a `PathSemantics`; `use_semantics` overrides it
for a block of code.

`PathSemantics.INFINITE` is plain LTL over infinite words.

`PathSemantics.TRUNCATED` compares formulas on truncated paths as well: finite
paths, read with Eisner et al.'s weak view ("Reasoning with temporal logic on
truncated paths", CAV 2003), and infinite ones. It is the reading the ASP
encoding gives a finite trace: `next` in an antecedent is strong, false at the
trace's last step, and `next` in a consequent is weak, true there. The view
flips under negation, and an antecedent is under a negation.

The two differ. With phi = !highwater | !methane, on infinite words

    G(X methane -> phi) & G(X !methane -> phi)  ==  G(X true -> phi)  ==  G(phi)

but on a finite path `X true` is false at the last step, so the conjunction
does not constrain that step and G(phi) does. Under TRUNCATED the conjunction
is strictly weaker than G(phi), as OGIS's merged intermediate specification on
Minepump shows.

How TRUNCATED is decided: a fresh proposition `ALIVE` marks the positions of
the path, and each formula is rewritten into plain LTL over it (`translate`).
A weak temporal operator lets the path end (`!alive | f` under each operand),
a strong one demands it go on (`alive & f`). Comparisons then run under the
domain assumption that ALIVE holds at the start and, once false, stays false:
a nonempty finite path, or an infinite one. On an infinite path the
translation is the formula itself, so TRUNCATED never says two formulas are
equivalent when INFINITE says they are not.

The translation is pure string rewriting, and spot is not loaded into this
process for it: spot's parser applies `X true = true` and similar identities
as it reads a formula, and those are exactly the identities that do not hold
here. See `spectra_specification._are_equivalent_exact` for the other reason
to keep spot out of this process.
"""
import re
from abc import ABC, abstractmethod
from contextlib import contextmanager
from enum import Enum, auto
from functools import lru_cache
from typing import Iterator, List, Optional, Tuple

from spec_repair.ltl_types import PathSemantics


class View(Enum):
    """Eisner et al.'s views of a truncated path."""
    WEAK = auto()
    STRONG = auto()

    def flipped(self) -> "View":
        return View.STRONG if self is View.WEAK else View.WEAK


class ComparisonSemantics(ABC):
    """How formulas are prepared before ltlfilt compares them."""

    @abstractmethod
    def translate(self, formula: str) -> str:
        """`formula`, in Spot syntax, as the plain LTL formula that is compared."""

    @abstractmethod
    def domain(self) -> Optional[str]:
        """The paths compared, as a formula assumed throughout; None for all."""

    def within_domain(self, formula: str) -> str:
        """`formula` restricted to the paths `domain` admits."""
        domain = self.domain()
        return formula if domain is None else f"({domain})&({formula})"


class InfinitePathSemantics(ComparisonSemantics):
    """Plain LTL over infinite words; formulas are compared as they are."""

    def translate(self, formula: str) -> str:
        return formula

    def domain(self) -> Optional[str]:
        return None


class TruncatedPathSemantics(ComparisonSemantics):
    """Finite paths under the weak view, and infinite paths."""

    # Not a name the specifications use: their variables come from Spectra,
    # and the formatter writes PREV as `prev_<name>`.
    ALIVE = "truncated_path_alive"

    def translate(self, formula: str) -> str:
        return _translate_cached(formula, self.ALIVE)

    def domain(self) -> Optional[str]:
        alive = self.ALIVE
        return f"{alive} & G(!{alive} -> X(!{alive}))"


_STRATEGIES = {
    PathSemantics.INFINITE: InfinitePathSemantics(),
    PathSemantics.TRUNCATED: TruncatedPathSemantics(),
}

_override: Optional[PathSemantics] = None


def semantics_for(kind: PathSemantics) -> ComparisonSemantics:
    return _STRATEGIES[kind]


def current_semantics() -> ComparisonSemantics:
    """The semantics in force: `use_semantics`, else `config.COMPARISON_SEMANTICS`."""
    if _override is not None:
        return semantics_for(_override)
    # Read at call time, so a change to the config takes effect at once.
    from spec_repair import config
    return semantics_for(config.COMPARISON_SEMANTICS)


@contextmanager
def use_semantics(kind: PathSemantics) -> Iterator[ComparisonSemantics]:
    """Compare under `kind` inside the block, whatever the config says."""
    global _override
    previous = _override
    _override = kind
    try:
        yield semantics_for(kind)
    finally:
        _override = previous


# ---------------------------------------------------------------------------
# Spot syntax, the subset the formatters write
# ---------------------------------------------------------------------------

# A node is a tuple: (operator, operand, ...). Atoms are ("ap", name).
Node = Tuple

_TOKEN = re.compile(r"\s*(<->|->|&&|\|\||[!&|()^]|[A-Za-z_][A-Za-z0-9_]*|[01])")
_UNARY = {"X", "F", "G"}
_BINARY_TEMPORAL = {"U", "W", "R", "M"}


def _tokens(formula: str) -> List[str]:
    out, i = [], 0
    while i < len(formula):
        if formula[i].isspace():
            i += 1
            continue
        m = _TOKEN.match(formula, i)
        if not m:
            raise ValueError(f"cannot read the formula at {formula[i:i + 20]!r}: {formula}")
        token = m.group(1)
        # Spot reads a run of temporal operators such as `GF` as G F.
        if (len(token) > 1 and set(token) <= _UNARY
                and m.end() < len(formula) and not formula[m.end()].isalnum()):
            out.extend(token)
        else:
            out.append(token)
        i = m.end()
    return out


class _Parser:
    """
    Precedence, loosest first, as in spot: <->, ->, xor, |, &, U W R M,
    then the unary operators. `->` and the binary temporal operators
    associate to the right.
    """

    def __init__(self, formula: str):
        self._formula = formula
        self._tokens = _tokens(formula)
        self._i = 0

    def parse(self) -> Node:
        node = self._equiv()
        if self._i != len(self._tokens):
            raise ValueError(f"unexpected {self._peek()!r} in: {self._formula}")
        return node

    def _peek(self) -> Optional[str]:
        return self._tokens[self._i] if self._i < len(self._tokens) else None

    def _take(self) -> str:
        token = self._peek()
        if token is None:
            raise ValueError(f"formula ends early: {self._formula}")
        self._i += 1
        return token

    def _equiv(self) -> Node:
        node = self._implies()
        while self._peek() == "<->":
            self._take()
            node = ("equiv", node, self._implies())
        return node

    def _implies(self) -> Node:
        node = self._xor()
        if self._peek() == "->":
            self._take()
            return ("implies", node, self._implies())
        return node

    def _xor(self) -> Node:
        node = self._or()
        while self._peek() in ("xor", "^"):
            self._take()
            node = ("xor", node, self._or())
        return node

    def _or(self) -> Node:
        parts = [self._and()]
        while self._peek() in ("|", "||"):
            self._take()
            parts.append(self._and())
        return parts[0] if len(parts) == 1 else ("or", *parts)

    def _and(self) -> Node:
        parts = [self._until()]
        while self._peek() in ("&", "&&"):
            self._take()
            parts.append(self._until())
        return parts[0] if len(parts) == 1 else ("and", *parts)

    def _until(self) -> Node:
        node = self._unary()
        if self._peek() in _BINARY_TEMPORAL:
            op = self._take()
            return (op, node, self._until())
        return node

    def _unary(self) -> Node:
        token = self._take()
        if token == "!":
            return ("not", self._unary())
        if token in _UNARY:
            return (token, self._unary())
        if token == "(":
            node = self._equiv()
            if self._take() != ")":
                raise ValueError(f"unbalanced parentheses in: {self._formula}")
            return node
        if token in ("true", "1"):
            return ("tt",)
        if token in ("false", "0"):
            return ("ff",)
        if token in _BINARY_TEMPORAL or token in (")", "&", "|", "->", "<->"):
            raise ValueError(f"unexpected {token!r} in: {self._formula}")
        return ("ap", token)


def parse(formula: str) -> Node:
    return _Parser(formula).parse()


# ---------------------------------------------------------------------------
# The translation
# ---------------------------------------------------------------------------

def _wrap(operand: str, view: View, alive: str) -> str:
    """Weak: the path may end here. Strong: it must not."""
    if view is View.WEAK:
        return f"(!{alive} | ({operand}))"
    return f"({alive} & ({operand}))"


def to_ltl(node: Node, view: View, alive: str) -> str:
    """`node` under `view`, as plain LTL over `alive`."""
    op = node[0]
    if op == "ap":
        return node[1]
    if op == "tt":
        return "true"
    if op == "ff":
        return "false"
    if op == "not":
        return f"!({to_ltl(node[1], view.flipped(), alive)})"
    if op in ("and", "or"):
        joiner = "&" if op == "and" else "|"
        return joiner.join(f"({to_ltl(part, view, alive)})" for part in node[1:])
    if op == "implies":
        return (f"({to_ltl(node[1], view.flipped(), alive)})"
                f"->({to_ltl(node[2], view, alive)})")
    if op == "equiv":
        a, b = node[1], node[2]
        return (f"(({to_ltl(a, view.flipped(), alive)})->({to_ltl(b, view, alive)}))"
                f"&(({to_ltl(b, view.flipped(), alive)})->({to_ltl(a, view, alive)}))")
    if op == "xor":
        a, b = node[1], node[2]
        return (f"(({to_ltl(a, view, alive)})&!({to_ltl(b, view.flipped(), alive)}))"
                f"|(!({to_ltl(a, view.flipped(), alive)})&({to_ltl(b, view, alive)}))")
    if op in _UNARY:
        return f"{op}{_wrap(to_ltl(node[1], view, alive), view, alive)}"
    if op in _BINARY_TEMPORAL:
        left = _wrap(to_ltl(node[1], view, alive), view, alive)
        right = _wrap(to_ltl(node[2], view, alive), view, alive)
        return f"({left} {op} {right})"
    raise NotImplementedError(f"no truncated-path reading for {op!r}")


@lru_cache(maxsize=65536)
def _translate_cached(formula: str, alive: str) -> str:
    return to_ltl(parse(formula), View.WEAK, alive)
