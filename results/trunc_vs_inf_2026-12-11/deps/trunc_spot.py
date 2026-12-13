"""
Conformance audit (A), checks 2, 3, 6 (thesis session 12-07, read-only): weakness over truncated traces
(Definition def:weakness_over_truncated_traces) decided by Spot, through a translation written from the definitions and
sharing no code with the pipeline (the parser is trunc_eval's).

A non-empty finite or infinite trace over V is an infinite word over V + {e}: e marks the empty suffix, so
dom = !e & G(e -> X e). The views translate as
    T-(top) = true      T+(top) = !e         T-(bot) = e        T+(bot) = false
    T-(p)   = e | p     T+(p)   = !e & p     T-(!f)  = !T+(f)   T+(!f)  = !T-(f)
    &, |, X, U: componentwise in the same view; F, G, GF through U and !.
Y (PREV) has no future counterpart, so each Y f in view v is a fresh atom y with the definition !y & G(X y <-> Tv(f))
(Y fails at 0 and reads i-1 everywhere, also at i >= |tau|, as in Definition 2.1). The definitions determine the fresh
atoms on every word, so

    L <=^- R  iff  dom & defs & T-(L)  ->  T-(R)   is valid,

asked as `ltlfilt -f LEFT --imply RIGHT` (Spot 2.14.5, 128 acceptance sets).
"""
import itertools, os, subprocess
from trunc_eval import parse_formula

LTLFILT = os.environ.get("AUDIT_LTLFILT", "/vol/bitbucket/tg4018/spot-maxacc/bin/ltlfilt")
E = '"__e"'


class Tr:
    def __init__(self):
        self.defs, self.ys = [], {}
        self.n = itertools.count()

    def t(self, x, weak):
        op = x[0]
        if op == "top":
            return "1" if weak else f"!{E}"
        if op == "bot":
            return E if weak else "0"
        if op == "ap":
            a = f'"{x[1]}"'
            return f"({E} | {a})" if weak else f"(!{E} & {a})"
        if op == "not":
            return f"!{self.t(x[1], not weak)}"
        if op in ("and", "or"):
            return f"({self.t(x[1], weak)} {'&' if op == 'and' else '|'} {self.t(x[2], weak)})"
        if op == "imp":
            return self.t(("or", ("not", x[1]), x[2]), weak)
        if op == "iff":
            return self.t(("and", ("imp", x[1], x[2]), ("imp", x[2], x[1])), weak)
        if op == "X":
            return f"X{self.t(x[1], weak)}"
        if op == "U":
            return f"({self.t(x[1], weak)} U {self.t(x[2], weak)})"
        if op == "F":
            return self.t(("U", ("top",), x[1]), weak)
        if op == "G":
            return self.t(("not", ("F", ("not", x[1]))), weak)
        if op == "GF":
            return self.t(("G", ("F", x[1])), weak)
        if op == "Y":
            key = (x[1], weak)
            if key not in self.ys:
                y = f'"__y{next(self.n)}"'
                self.ys[key] = y
                self.defs.append(f"(!{y} & G(X{y} <-> {self.t(x[1], weak)}))")
            return self.ys[key]
        raise ValueError(op)


def _ast(f):
    return parse_formula(f) if isinstance(f, str) else f


def implication(left, right):
    """(LEFT, RIGHT) Spot strings: dom & defs & T-(/\\left) -> T-(/\\right)."""
    tr = Tr()
    l = [tr.t(_ast(f), True) for f in left] or ["1"]
    r = [tr.t(_ast(f), True) for f in right] or ["1"]
    dom = f"(!{E} & G({E} -> X{E}))"
    return " & ".join([dom] + tr.defs + l), " & ".join(r)


def implies(left, right, timeout=None):
    """True iff /\\left <=^- /\\right (every non-empty finite or infinite trace weakly satisfying left satisfies right)."""
    L, R = implication(left, right)
    p = subprocess.run([LTLFILT, "-c", "-f", L, f"--imply={R}"], capture_output=True, text=True, timeout=timeout)
    out = p.stdout.strip()
    if out not in ("0", "1"):
        raise RuntimeError(f"ltlfilt exit {p.returncode}: {p.stderr.strip()[:300]}")
    return out == "1"


def trace_formula(trace):
    """The finite trace as a word formula: its states at 0..n-1, then e from n on."""
    n, val = trace
    parts = []
    for i in range(n):
        st = " & ".join(f'{"" if val[v][i] else "!"}"{v}"' for v in sorted(val))
        parts.append("X" * i + f"(!{E} & {st})")
    parts.append("X" * n + E)
    return " & ".join(parts)


def holds_via_spot(formula, trace):
    """tau |=^- formula, decided by Spot through the translation (cross-check of trunc_eval.holds)."""
    tr = Tr()
    f = tr.t(_ast(formula), True)
    L = " & ".join([f"(!{E} & G({E} -> X{E}))", trace_formula(trace)] + tr.defs)
    p = subprocess.run([LTLFILT, "-c", "-f", L, f"--imply={f}"], capture_output=True, text=True)
    out = p.stdout.strip()
    if out not in ("0", "1"):
        raise RuntimeError(f"ltlfilt exit {p.returncode}: {p.stderr.strip()[:300]}")
    return out == "1"
