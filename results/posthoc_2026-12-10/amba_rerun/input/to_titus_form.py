"""Rewrite a Spectra spec into the formula shapes Buckworth et al.'s translator parses.

His translator (SpectraASPTranslators, Specification.spectra_to_DataFrames) splits a
formula once on "->", then on "|", then on "&", and reads each part as one literal:
x, !x, next(x), next(!x), PREV(x) or PREV(!x). A negation over a group, such as
!(x=true) or !(a&b), becomes the atom "!x", which clingo cannot parse, so his
violation check finds nothing and the run crashes. This script rewrites only the
formulas his splitter would misread, into
    G(A->C);  G(C);  GF(C);  G(A->F(C));  or an initial C;
with A and C as disjunctions of conjunctions of literals. Negation is pushed inward
by De Morgan and through next, but never through PREV: in Spectra !PREV(x) and
PREV(!x) differ at time 0, so a formula that needs it is reported and left alone.

Every rewritten formula is checked against the original with spot. PREV(f) is
replaced by a fresh atom p with !p & G(X p <-> f), which fixes p on every trace.

2026-11-21 additions (colorsort and genbuf):
- TRUE/FALSE are constants, so G(A->FALSE=true) becomes G(!A) in DNF. His
  pRespondsToS matcher (^G[^-]*->F) misreads "->FALSE" as a response.
- v <-> X with PREV inside X, written (X&v)|(!X&!v), becomes (v|X)->(v&X): a
  propositional identity with PREV(..) as an opaque atom, so it also holds at time 0,
  and no negation lands on a PREV.
- A response G(A->F(C)) is rewritten when his pRespondsToS_substitution would cut
  unbalanced arguments out of it (an extra bracket around the implication).
- A formula is also rewritten when some part his splitter produces (split on "->",
  "|", "&", brackets stripped) is not one literal, e.g. PREV((!a & !b)).

    python to_titus_form.py <original.spectra> <out.spectra>
"""
import re
import subprocess
import sys
from itertools import product

LTLFILT = __import__("os").environ.get("LTLFILT", "ltlfilt")
MAX_DISJUNCTS = 4096


class Unsupported(Exception):
    pass


# ---------- parsing ----------
TOKEN = re.compile(r"\s*(<->|->|[()!&|]|[A-Za-z_][A-Za-z0-9_]*(?:\s*=\s*(?:true|false))?)")


def tokenize(s):
    s = s.strip().rstrip(";").strip()
    out, i = [], 0
    while i < len(s):
        m = TOKEN.match(s, i)
        if not m:
            raise Unsupported(f"cannot tokenize at {s[i:i + 20]!r}")
        out.append(re.sub(r"\s", "", m.group(1)))
        i = m.end()
    return out


class Parser:
    def __init__(self, tokens):
        self.t, self.i = tokens, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, want=None):
        tok = self.peek()
        if want is not None and tok != want:
            raise Unsupported(f"expected {want!r}, got {tok!r}")
        self.i += 1
        return tok

    def parse(self):
        e = self.iff()
        if self.peek() is not None:
            raise Unsupported(f"trailing {self.peek()!r}")
        return e

    def iff(self):
        e = self.imp()
        while self.peek() == "<->":
            self.take()
            e = ("iff", e, self.imp())
        return e

    def imp(self):
        e = self.disj()
        if self.peek() == "->":
            self.take()
            return ("imp", e, self.imp())
        return e

    def disj(self):
        e = [self.conj()]
        while self.peek() == "|":
            self.take()
            e.append(self.conj())
        return e[0] if len(e) == 1 else ("or", *e)

    def conj(self):
        e = [self.unary()]
        while self.peek() == "&":
            self.take()
            e.append(self.unary())
        return e[0] if len(e) == 1 else ("and", *e)

    def unary(self):
        tok = self.peek()
        if tok == "!":
            self.take()
            return ("not", self.unary())
        if tok == "(":
            self.take()
            e = self.iff()
            self.take(")")
            return e
        if tok in ("next", "PREV", "G", "GF", "F") and self.t[self.i + 1:self.i + 2] == ["("]:
            self.take()
            self.take("(")
            e = self.iff()
            self.take(")")
            return (tok, e)
        self.take()
        if tok in ("true", "false"):
            return ("const", tok == "true")
        name, _, val = tok.partition("=")
        if name in ("TRUE", "FALSE"):
            return ("const", (name == "TRUE") == (val != "false"))
        return ("lit", "", name, val != "false")


# ---------- negation normal form and DNF ----------
# A literal is ("lit", op, name, positive) with op in "", "next", "PREV".

def nnf(e, neg=False):
    k = e[0]
    if k == "const":
        return ("const", e[1] != neg)
    if k == "lit":
        return ("lit", e[1], e[2], e[3] != neg)
    if k == "not":
        return nnf(e[1], not neg)
    if k in ("and", "or"):
        kk = k if not neg else {"and": "or", "or": "and"}[k]
        return (kk, *[nnf(x, neg) for x in e[1:]])
    if k == "imp":
        return nnf(("or", ("not", e[1]), e[2]), neg)
    if k == "iff":
        a, b = e[1], e[2]
        return nnf(("or", ("and", a, b), ("and", ("not", a), ("not", b))), neg)
    if k in ("next", "PREV"):
        if k == "PREV" and neg:
            raise Unsupported("negation over PREV (differs from PREV(!x) at time 0)")
        return push(k, nnf(e[1], neg))
    raise Unsupported(f"{k} inside a state formula")


def push(op, e):
    k = e[0]
    if k == "const":
        if op == "PREV":
            raise Unsupported("PREV of a constant")
        return e
    if k == "lit":
        if e[1]:
            raise Unsupported(f"nested {op}({e[1]}(...))")
        return ("lit", op, e[2], e[3])
    return (k, *[push(op, x) for x in e[1:]])


def dnf(e):
    """Set of frozensets of literals (name tuples); [] is false, [frozenset()] is true."""
    k = e[0]
    if k == "const":
        return [frozenset()] if e[1] else []
    if k == "lit":
        return [frozenset([e[1:]])]
    if k == "or":
        return simplify([c for x in e[1:] for c in dnf(x)])
    if k == "and":
        acc = [frozenset()]
        for x in e[1:]:
            acc = simplify([a | b for a, b in product(acc, dnf(x))])
            if len(acc) > MAX_DISJUNCTS:
                raise Unsupported(f"DNF over {MAX_DISJUNCTS} disjuncts")
        return acc
    raise Unsupported(f"{k} in DNF")


KEEP_NEXT_CONTRADICTIONS = [False]   # set only for a formula whose 11-26 rewrite fails the TRUNCATED check


def simplify(cs):
    # 2026-12-09: a conjunction is dropped as contradictory only for a complementary pair of current or PREV literals.
    # A pair next(x) & next(!x) is next(false): false over infinite words, but over a truncated path (the paper's
    # TRUNCATED semantics) it holds at the last position, so dropping it made AMBA g40 strictly stronger.
    cs = [c for c in set(cs) if not any((op, n, not p) in c for op, n, p in c if KEEP_NEXT_CONTRADICTIONS[0] is False or op != "next")]
    cs = [c for c in cs if not any(d < c for d in cs)]  # absorption
    return sorted(cs, key=lambda c: (len(c), sorted(c)))


def lit_str(l):
    op, name, pos = l
    s = name if pos else "!" + name
    return f"{op}({s})" if op else s


def dnf_str(cs):
    if not cs:
        raise Unsupported("a side is false")
    if cs == [frozenset()]:
        raise Unsupported("a side is true")
    return "|".join("(" + "&".join(lit_str(l) for l in sorted(c, key=lambda l: (l[1], l[0]))) + ")" for c in cs)


def iff_parts(e):
    """(X&v)|(!X&!v), in either order inside each conjunction, as (v, X); else None."""
    if e[0] != "or" or len(e) != 3:
        return None
    a, b = e[1], e[2]
    if a[0] != "and" or b[0] != "and" or len(a) != 3 or len(b) != 3:
        return None
    for x, y in ((a[1], a[2]), (a[2], a[1])):
        if {("not", x), ("not", y)} == {b[1], b[2]} or {("not", x), ("not", y)} == {b[2], b[1]}:
            return x, y
    return None


def rewrite(text):
    e = Parser(tokenize(text)).parse()
    top = e[0] if e[0] in ("G", "GF") else ""
    body = e[1] if top else e
    if top and body[0] != "imp":
        try:
            return f"{top}({dnf_str(dnf(nnf(body)))});"
        except Unsupported:
            parts = iff_parts(body)
            if parts is None:
                raise
            x, y = parts
            body = ("imp", ("or", x, y), ("and", x, y))
    if top and body[0] == "imp":
        ante, cons = body[1], body[2]
        if cons[0] != "F" and dnf(nnf(cons)) == []:
            return f"{top}({dnf_str(dnf(nnf(('not', ante))))});"
        a = dnf_str(dnf(nnf(ante)))
        if cons[0] == "F":
            return f"{top}({a}->F({dnf_str(dnf(nnf(cons[1])))}));"
        return f"{top}({a}->{dnf_str(dnf(nnf(cons)))});"
    if top:
        return f"{top}({dnf_str(dnf(nnf(body)))});"
    return f"{dnf_str(dnf(nnf(body)))};"


LITERAL = re.compile(r"^!?(?:(?:next|PREV)\(!?\w+(?:=(?:true|false))?\)|\w+(?:=(?:true|false))?)$")


def his_parts(t):
    """The parts his splitter reads as literals: split on "->" once, then "|", then "&"."""
    t = re.sub(r"^(GF|G)\(", "", t)
    if t.startswith(("GF(", "G(")) or t.endswith(")"):
        t = t[:-1] if t.endswith(")") else t
    out = []
    for side in t.split("->", 1):
        side = re.sub(r"^F\(", "", side)
        for d in side.split("|"):
            for c in d.split("&"):
                c = c.strip("()")
                if c.startswith(("next", "PREV")) and not c.endswith(")"):
                    c += ")"
                out.append(c)
    return out


def balanced(x):
    d = 0
    for ch in x:
        d += {"(": 1, ")": -1}.get(ch, 0)
        if d < 0:
            return False
    return d == 0


def his_response_args_ok(t):
    """His pRespondsToS_substitution cuts s = G\(([^-]*) and p = F\((.*) minus "))".
    With an extra bracket around the implication both come out unbalanced, and he
    writes pRespondsToS((s,p)), which Spectra rejects (amba, 11-20)."""
    if not re.search(r"^\s*G[^-]*->\s*F", t):
        return True
    s_ = re.search(r"G\(([^-]*)", t)
    p_ = re.search(r"F\((.*)", t)
    if not s_ or not p_ or p_.group(1)[-2:] != "))":
        return False
    return balanced(s_.group(1)) and balanced(p_.group(1)[:-2])


def needs_rewrite(text):
    t = re.sub(r"\s", "", text).rstrip(";")
    if not his_response_args_ok(t):
        return True
    if "!(" in t or t.count("->") > 1 or "<->" in t or re.search(r"\b(TRUE|FALSE)\b", t):
        return True
    return not all(LITERAL.match(p) for p in his_parts(t))


# ---------- equivalence with spot ----------

def to_spot(e, prevs):
    k = e[0]
    if k == "const":
        return "true" if e[1] else "false"
    if k == "lit":
        op, name, pos = e[1:]
        s = f'"{name}"' if pos else f'!"{name}"'
        if op == "next":
            return f"X({s})"
        if op == "PREV":
            return prev_atom(s, prevs)
        return s
    if k == "not":
        return f"!({to_spot(e[1], prevs)})"
    if k in ("and", "or"):
        j = " & " if k == "and" else " | "
        return "(" + j.join(to_spot(x, prevs) for x in e[1:]) + ")"
    if k == "imp":
        return f"(({to_spot(e[1], prevs)}) -> ({to_spot(e[2], prevs)}))"
    if k == "iff":
        return f"(({to_spot(e[1], prevs)}) <-> ({to_spot(e[2], prevs)}))"
    if k == "next":
        return f"X({to_spot(e[1], prevs)})"
    if k == "PREV":
        return prev_atom(to_spot(e[1], prevs), prevs)
    if k in ("G", "F"):
        return f"{k}({to_spot(e[1], prevs)})"
    if k == "GF":
        return f"G(F({to_spot(e[1], prevs)}))"
    raise Unsupported(k)


def prev_atom(inner, prevs):
    if inner not in prevs:
        prevs[inner] = f'"prev_{len(prevs)}"'
    return prevs[inner]


def equivalent(old, new):
    # 2026-12-09: equivalent under BOTH path semantics: infinite LTL (spot, below) and TRUNCATED, the paper's
    # comparison semantics (spec_repair are_equivalent; needs the artifact code on PYTHONPATH). The 11-26 version
    # checked infinite LTL only, which passed a g40 rewrite that is strictly stronger over truncated paths.
    return _equivalent_infinite(old, new) and _equivalent_truncated(old, new)


def _equivalent_truncated(old, new):
    from spec_repair.helpers.parsers.spectra_formula_parser import SpectraFormulaParser
    from spec_repair.model.gr1_formula import GR1Formula
    from spec_repair.model.spectra_specification import are_equivalent
    from spec_repair.ltl_types import PathSemantics
    from spec_repair.util.path_semantics import semantics_for
    p = SpectraFormulaParser()
    f = [GR1Formula.from_str(x.strip().rstrip(";"), p) for x in (old, new)]
    s = [x.to_str(formatter=x.spot_formatter) for x in f]
    return are_equivalent(s[0], s[1], semantics=semantics_for(PathSemantics.TRUNCATED))


def _equivalent_infinite(old, new):
    prevs = {}
    a = to_spot(Parser(tokenize(old)).parse(), prevs)
    b = to_spot(Parser(tokenize(new)).parse(), prevs)
    c = " & ".join(f"!{p} & G(X({p}) <-> ({f}))" for f, p in prevs.items()) or "true"
    r = subprocess.run([LTLFILT, "-f", f"({c}) & ({a})", "--equivalent-to", f"({c}) & ({b})"],
                       capture_output=True, text=True, timeout=600)
    return r.returncode == 0 and r.stdout.strip() != ""


def main(src, dst):
    lines = open(src).read().split("\n")
    out, report = [], []
    for i, line in enumerate(lines):
        prev = lines[i - 1].strip() if i else ""
        is_formula = prev.startswith(("assumption", "guarantee")) and line.strip()
        if not is_formula or not needs_rewrite(line):
            out.append(line)
            continue
        name = prev.split("--", 1)[-1].strip()
        try:
            new = rewrite(line)
        except Unsupported as err:
            report.append(f"KEPT {i + 1} {name}: {err}")
            out.append(line)
            continue
        if not equivalent(line, new):
            # 2026-12-09: retry keeping next(x) & next(!x) conjunctions (next(false), true at a truncated end)
            KEEP_NEXT_CONTRADICTIONS[0] = True
            try:
                new2 = rewrite(line)
            finally:
                KEEP_NEXT_CONTRADICTIONS[0] = False
            if new2 != new and equivalent(line, new2):
                report.append(f"REWRITTEN {i + 1} {name}: {len(new2)} chars, equivalent (keeping next-contradictions)")
                out.append("\t" + new2)
                continue
            report.append(f"NOT EQUIVALENT {i + 1} {name}: kept")
            out.append(line)
            continue
        report.append(f"REWRITTEN {i + 1} {name}: {len(new)} chars, equivalent")
        out.append("\t" + new)
    open(dst, "w").write("\n".join(out))
    print("\n".join(report))
    print(f"{sum(r.startswith('REWRITTEN') for r in report)} rewritten, "
          f"{sum(not r.startswith('REWRITTEN') for r in report)} kept")


if __name__ == "__main__":
    main(*sys.argv[1:3])
