"""
Deadlock completion (2026-12-04): tau.s_{k+1} is read like any finite trace under the truncated semantics,
and a completion must keep the assumptions. Needs Spectra (unrealisable cores).
    python -m unittest tests.test_components.test_deadlock_completion -v
"""
import os
import re
import tempfile
import unittest

from spec_repair.model import counter_trace as ctm
from spec_repair.model.counter_trace import CounterTrace
from spec_repair.model.spectra_specification import SpectraSpecification
from spec_repair.components.new_spec_encoder import NewSpecEncoder
from spec_repair.wrappers.asp_wrappers import run_clingo

FORCED = """module Forced
env boolean x;
sys boolean y;

guarantee -- g1
	G(x -> next(y));

guarantee -- g2
	G(x -> next(!y));
"""

# a1 & a2 == G((h & m) -> next(false)) == G(next(true) -> !(h & m)) under the truncated semantics:
# h & m is allowed only in the last state of a finite trace.
XTOP = """module XTop
env boolean h;
env boolean m;
sys boolean y;

assumption -- a1
	G((h & m) -> next(m));

assumption -- a2
	G((h & m) -> next(!m));

guarantee -- g1
	G(h -> next(y));

guarantee -- g2
	G(h -> next(!y));
"""


def spec_of(text):
    with tempfile.NamedTemporaryFile("w", suffix=".spectra", delete=False) as f:
        f.write(text)
    try:
        return SpectraSpecification.from_file(f.name)
    finally:
        os.unlink(f.name)


def deadlock_ct(state):
    """A one-state deadlock counter-trace: s_0 = state, then no move for the system."""
    raw = "\n".join(f"{'' if v else 'not_'}holds_at({a},0,ini_DEAD)." for a, v in state.items()) + "\n"
    return CounterTrace(raw, "ini_DEAD", "counter_strat_0_0")


def old_asp_form_awaiting_deadlock(ct):
    """The encoding before 2026-12-04 (weak tail after s_k, s_{k+1} final), for the before/after comparison."""
    asp_form = ct.get_asp_form()
    k = ct.get_max_timepoint(asp_form)
    n = ct.get_name()
    asp_form += f"\n% Extension awaiting deadlock resolution\ntimepoint({k + 1},{n}).\nnext({k + 1},{k},{n}).\n\n"
    asp_form += f"1 {{ holds_at(A,{k + 1},{n}); not_holds_at(A,{k + 1},{n}) }} 1 :- atom(A).\n\n"
    asp_form += f"atom_set_to(A,true) :- holds_at(A,{k + 1},{n}), atom(A).\n"
    asp_form += f"atom_set_to(A,false) :- not_holds_at(A,{k + 1},{n}), atom(A).\n"
    return asp_form


def completions(spec, ct, old=False):
    """{frozenset((atom, value)): frozenset(violated names)} for every completion."""
    saved = CounterTrace.get_asp_form_awaiting_deadlock
    if old:
        CounterTrace.get_asp_form_awaiting_deadlock = old_asp_form_awaiting_deadlock
    try:
        out = run_clingo(NewSpecEncoder.encode_ASP_deadlock_extension(spec, ct), n_models=0)
    finally:
        CounterTrace.get_asp_form_awaiting_deadlock = saved
    return {frozenset((p.name, p.value) for p in a): frozenset(v) for a, v in ctm.extract_answers("\n".join(out))}


def show(title, comps):
    print(f"  {title}:")
    for a, v in sorted(comps.items(), key=lambda kv: sorted(kv[0])):
        print(f"    {dict(sorted(a))} violates {sorted(v) or '-'}")


class TestDeadlockCompletion(unittest.TestCase):
    def test_extended_trace_has_one_successor_and_the_weak_tail_after_it(self):
        asp = deadlock_ct({"x": True, "y": False}).get_asp_form_awaiting_deadlock()
        nexts = set(re.findall(r"^next\(([^,]+),([^,]+),counter_strat_0_0\)\.", asp, re.M))
        self.assertEqual(nexts, {("1", "0"), ("weak_t", "1"), ("weak_t", "weak_t")})
        self.assertIn("weak_timepoint(weak_t,counter_strat_0_0).", asp)

    def test_next_obligation_of_the_deadlock_state_is_forced(self):
        spec, ct = spec_of(FORCED), deadlock_ct({"x": True, "y": False})
        before, after = completions(spec, ct, old=True), completions(spec, ct)
        print("\nFORCED: G(x -> X y), G(x -> X !y); s_0 = (x, !y), deadlock")
        show("before (weak tail after s_0, s_1 final)", before)
        show("after (s_1 then the weak tail)", after)
        # after: s_0's obligations are judged on s_1, so each completion breaks exactly one of g1, g2
        for a, v in after.items():
            self.assertEqual(v, {"g2"} if ("y", True) in a else {"g1"})
        admitted = ctm.find_all_possible_deadlock_completion_assignments(ct, spec)
        self.assertEqual(len(admitted), 4)

    def test_completion_that_breaks_an_assumption_is_rejected(self):
        spec, ct = spec_of(XTOP), deadlock_ct({"h": True, "m": True, "y": False})
        after = completions(spec, ct)
        print("\nXTOP: a1 G(h&m -> X m), a2 G(h&m -> X !m) (together G(X true -> !(h&m))); s_0 = (h, m, !y), deadlock")
        show("before (weak tail after s_0, s_1 final)", completions(spec, ct, old=True))
        show("after (s_1 then the weak tail)", after)
        # every completion gives s_0 a real successor, so a1 or a2 fails at s_0: the environment's fault
        for v in after.values():
            self.assertTrue(v & {"a1", "a2"})
        self.assertEqual(ctm.find_all_possible_deadlock_completion_assignments(ct, spec), [])


if __name__ == "__main__":
    unittest.main()
