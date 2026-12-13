"""
Conformance audit (A), check 1 (thesis session 12-07, read-only): an evaluator of the weak view of the truncated
semantics, Definition def:truncated_semantics_of_ltl (thesis 2.1), written from the definition and sharing no code with
the pipeline. It parses the .spectra text itself (G, GF, F, next, PREV, !, &, |, ->, <->, x=true/false) and reads the
violation trace from its holds_at/not_holds_at facts.

    from trunc_eval import parse_spec, read_trace, holds
    holds(formula_text, trace, view="-")      # (tau, 0) |=^- phi

Positions i >= |tau| stand for the empty suffix. Y (PREV) fails at 0 and reads i-1 otherwise, also at i >= |tau|
(Definition 2.1; the GR(1) variant of 5.1 differs only there, and Lemma weak_extension_and_weak_view says the two agree on
the formula shapes of the case studies). F, G and GF are derived: F p = T U p, G p = !F!p, GF p = G F p, with the
position-dependent clauses for T and bottom. Beyond n + depth + 1 every value is constant, so U scans k up to that bound.
"""
import re
from functools import lru_cache

_TOK = re.compile(r"\s*(<->|->|!=|[()!&|=;]|[A-Za-z_][A-Za-z0-9_\.]*)")
UNARY = {"G": "G", "GF": "GF", "F": "F", "next": "X", "X": "X", "PREV": "Y", "Y": "Y", "alw": "G", "alwEv": "GF",
         "always": "G", "eventually": "F"}


def tokenize(s):
    s = s.strip().rstrip(";")
    out, i = [], 0
    while i < len(s):
        m = _TOK.match(s, i)
        if not m:
            if s[i:].strip() == "":
                break
            raise ValueError(f"cannot tokenize at {s[i:i + 30]!r}")
        out.append(m.group(1)); i = m.end()
    return out


class _P:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self, x=None):
        tok = self.peek()
        if x is not None and tok != x:
            raise ValueError(f"expected {x!r}, got {tok!r} in {' '.join(self.t)}")
        self.i += 1
        return tok

    def imp(self):                      # lowest: -> (right assoc) and <->
        left = self.disj()
        if self.peek() == "->":
            self.eat(); return ("imp", left, self.imp())
        if self.peek() == "<->":
            self.eat(); return ("iff", left, self.imp())
        return left

    def disj(self):
        x = self.conj()
        while self.peek() == "|":
            self.eat(); x = ("or", x, self.conj())
        return x

    def conj(self):
        x = self.unary()
        while self.peek() == "&":
            self.eat(); x = ("and", x, self.unary())
        return x

    def unary(self):
        tok = self.peek()
        if tok == "!":
            self.eat(); return ("not", self.unary())
        if tok in UNARY and self.i + 1 < len(self.t) and self.t[self.i + 1] == "(":
            self.eat(); op = UNARY[tok]
            self.eat("("); x = self.imp(); self.eat(")")
            return (op, x)
        return self.atom()

    def atom(self):
        tok = self.eat()
        if tok == "(":
            x = self.imp(); self.eat(")"); return x
        if tok in ("true", "TRUE", "false", "FALSE"):
            c = tok.lower() == "true"
            if self.peek() in ("=", "!="):            # the printer writes the constant FALSE as FALSE=true
                op = self.eat(); val = self.eat()
                if val not in ("true", "false"):
                    raise ValueError(f"non-boolean value {tok}{op}{val}")
                c = (c == (val == "true")) == (op == "=")
            return ("top",) if c else ("bot",)
        if not re.match(r"[A-Za-z_]", tok or ""):
            raise ValueError(f"unexpected {tok!r} in {' '.join(self.t)}")
        if self.peek() in ("=", "!="):
            op = self.eat(); val = self.eat()
            if val not in ("true", "false"):
                raise ValueError(f"non-boolean value {tok}{op}{val}")
            pos = (val == "true") == (op == "=")
            return ("ap", tok) if pos else ("not", ("ap", tok))
        return ("ap", tok)


def parse_formula(text):
    p = _P(tokenize(text))
    x = p.imp()
    if p.peek() is not None:
        raise ValueError(f"trailing {p.t[p.i:]} in {text!r}")
    return x


_BLOCK = re.compile(r"^[ \t]*(assumption|guarantee|asm|gar)\b([^\n]*)\n(.*?);", re.M | re.S)
_KEYWORD = re.compile(r"^[ \t]*(assumption|guarantee|asm|gar)\b", re.M)


def _name(header):
    """The block's name as the pipeline writes it: '-- no pause, is eternal' -> 'no_pause_is_eternal'."""
    return re.sub(r"\W+", "_", header.strip()[2:].strip()).strip("_")


def parse_spec(path):
    """[(kind 'asm'|'gar', name, formula text)] in file order. Every assumption/guarantee keyword must give a block."""
    src = re.sub(r"//[^\n]*", "", open(path).read())
    out = []
    for k, header, body in _BLOCK.findall(src):
        if header.strip().startswith("--"):
            n, f = _name(header), body
        else:
            n, f = "", header + "\n" + body
        out.append(("asm" if k in ("assumption", "asm") else "gar", n, " ".join(f.split())))
    if len(out) != len(_KEYWORD.findall(src)):
        raise ValueError(f"{path}: {len(_KEYWORD.findall(src))} assumption/guarantee keywords, {len(out)} blocks parsed")
    return out


def read_trace(path):
    """(n, {var: [bool]*n})"""
    facts = re.findall(r"(not_)?holds_at\(([^,]+),(\d+),[^)]*\)", open(path).read())
    n = 1 + max(int(t) for _, _, t in facts)
    val = {}
    for neg, v, t in facts:
        val.setdefault(v, [None] * n)[int(t)] = not neg
    for v, xs in val.items():
        if any(x is None for x in xs):
            raise ValueError(f"trace misses {v} at some position")
    return n, val


def _depth(x):
    if x[0] in ("ap", "top", "bot"):
        return 0
    return (1 if x[0] in ("X", "Y") else 0) + max(_depth(c) for c in x[1:])


def holds(formula, trace, view="-"):
    """(tau, 0) |=^view formula, view '-' (weak) or '+' (strong)."""
    x = parse_formula(formula) if isinstance(formula, str) else formula
    n, val = trace
    N = n + _depth(x) + 2

    @lru_cache(maxsize=None)
    def ev(node, i, weak):
        i = min(i, N)
        op = node[0]
        if op == "top":
            return True if weak else i < n
        if op == "bot":
            return i >= n if weak else False
        if op == "ap":
            if node[1] not in val:
                raise KeyError(f"variable {node[1]} not in the trace")
            return (i >= n or val[node[1]][i]) if weak else (i < n and val[node[1]][i])
        if op == "not":
            return not ev(node[1], i, not weak)
        if op == "and":
            return ev(node[1], i, weak) and ev(node[2], i, weak)
        if op == "or":
            return ev(node[1], i, weak) or ev(node[2], i, weak)
        if op == "imp":
            return ev(("or", ("not", node[1]), node[2]), i, weak)
        if op == "iff":
            return ev(("and", ("imp", node[1], node[2]), ("imp", node[2], node[1])), i, weak)
        if op == "X":
            return ev(node[1], i + 1, weak)
        if op == "Y":
            return i > 0 and ev(node[1], i - 1, weak)
        if op == "U":
            for k in range(i, N + 1):
                if ev(node[2], k, weak):
                    return True
                if not ev(node[1], k, weak):
                    return False
            return False
        if op == "F":
            return ev(("U", ("top",), node[1]), i, weak)
        if op == "G":
            return ev(("not", ("F", ("not", node[1]))), i, weak)
        if op == "GF":
            return ev(("G", ("F", node[1])), i, weak)
        raise ValueError(op)

    return ev(x, 0, view == "-")
