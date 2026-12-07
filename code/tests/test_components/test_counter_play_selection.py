"""
The diverse counter-play selection (SPEC_REPAIR_COUNTER_PLAY_SELECTION=diverse): exact below the cap; above it, one
counter-trace per transition, each one the full expansion would produce, then turns over the violation groups.
Without it, the expansion is cut to the first counter-traces in depth-first order, as before.
"""
import os
import random
import unittest
from unittest import mock

from spec_repair.model.counter_strategy import CounterStrategy, CSTransition
from spec_repair.model.counter_trace import (CounterTrace, extract_trace, cs_to_named_cs_traces, coverage_paths,
                                             transition_coverage_traces, select_counter_traces)


def t(source, target, e, o):
    return CSTransition(source, target, {"e": e}, {"o": o})


def random_cs(rng, n_states):
    states = ["INI"] + [f"S{i}" for i in range(n_states)] + ["DEAD"]
    transitions = []
    for s in states[:-1]:
        e = rng.random() < 0.5
        for target in rng.sample(states[1:], rng.randint(1, min(3, len(states) - 1))):
            transitions.append(t(s, target, e, rng.random() < 0.5))
    return CounterStrategy(transitions)


def full_expansion(cs):
    traces = {}
    extract_trace(cs, "", cs.initial_state, 0, "ini", traces, 0)
    return traces


class TestCounterPlaySelection(unittest.TestCase):
    def test_coverage_traces_are_expansion_traces(self):
        rng = random.Random(0)
        for _ in range(300):
            cs = random_cs(rng, rng.randint(1, 5))
            full = full_expansion(cs)
            for trace, name in transition_coverage_traces(cs).items():
                self.assertEqual(full.get(trace), name)

    def test_every_transition_on_a_full_path_is_covered(self):
        rng = random.Random(1)
        for _ in range(300):
            cs = random_cs(rng, rng.randint(1, 5))
            used = {id(step) for path in coverage_paths(cs) for step in path}
            for path in coverage_paths(cs):
                self.assertTrue(path)
            # A transition lies on some recorded path exactly when the full expansion records one through it.
            reachable = set()
            def walk(state, name, seen):
                if name.split("_").count(state) > 1 or state == cs.dead_state:
                    reachable.update(seen)
                    return True
                found = False
                for tr in cs.transitions_from(state):
                    if walk(tr.target, name + "_" + tr.target, seen + [id(tr)]):
                        found = True
                return found
            walk(cs.initial_state, "ini", [])
            self.assertEqual(used, reachable)

    def test_exact_below_cap(self):
        rng = random.Random(2)
        for _ in range(100):
            cs = random_cs(rng, rng.randint(1, 4))
            full = full_expansion(cs)
            with mock.patch.dict(os.environ, {"SPEC_REPAIR_COUNTER_PLAY_SELECTION": "diverse",
                                              "SPEC_REPAIR_MAX_COUNTER_TRACES": str(len(full))}):
                self.assertEqual(cs_to_named_cs_traces(cs), full)

    def test_coverage_above_cap(self):
        rng = random.Random(3)
        checked = 0
        for _ in range(300):
            cs = random_cs(rng, rng.randint(2, 5))
            full = full_expansion(cs)
            if len(full) < 2:
                continue
            with mock.patch.dict(os.environ, {"SPEC_REPAIR_COUNTER_PLAY_SELECTION": "diverse",
                                              "SPEC_REPAIR_MAX_COUNTER_TRACES": str(len(full) - 1)}):
                self.assertEqual(cs_to_named_cs_traces(cs), transition_coverage_traces(cs))
            checked += 1
        self.assertGreater(checked, 50)

    def test_default_unchanged(self):
        cs = random_cs(random.Random(4), 5)
        expected = {}
        try:
            extract_trace(cs, "", cs.initial_state, 0, "ini", expected, 3)
        except Exception:
            pass
        with mock.patch.dict(os.environ, {"SPEC_REPAIR_MAX_COUNTER_TRACES": "3"}):
            os.environ.pop("SPEC_REPAIR_COUNTER_PLAY_SELECTION", None)
            self.assertEqual(cs_to_named_cs_traces(cs), expected)
            cts = [CounterTrace(f"trace{i}", f"ini_S{i}") for i in range(10)]
            self.assertEqual(select_counter_traces(cts), cts)

    def test_round_robin_over_violation_groups(self):
        cts = []
        for i in range(9):
            ct = CounterTrace(f"trace{i}", "ini" + "_S1" * (i % 3 + 1) + ("_DEAD" if i < 3 else ""))
            ct.violated_guarantees = frozenset({"g1"} if i < 6 else {"g2"})
            cts.append(ct)
        with mock.patch.dict(os.environ, {"SPEC_REPAIR_COUNTER_PLAY_SELECTION": "diverse",
                                          "SPEC_REPAIR_MAX_COUNTER_TRACES": "3"}):
            chosen = select_counter_traces(cts)
        # One from each group of (violated guarantees, deadlock), the shortest of each, in the original order.
        self.assertEqual([ct._raw_trace for ct in chosen], ["trace0", "trace3", "trace6"])


if __name__ == "__main__":
    unittest.main()
