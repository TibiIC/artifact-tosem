"""
all_minimal_hitting_sets (Berge's algorithm) against the exhaustive search it replaced, which tries every subset of
the elements: the same family of minimal hitting sets on fixed and on random small instances.
"""
import random
import unittest
from itertools import combinations

from spec_repair.util.set_util import all_minimal_hitting_sets, is_hitting_set, is_minimal


def exhaustive(sets):
    """The previous all_minimal_hitting_sets: every subset of the elements, in increasing size."""
    sets = list(sets)
    universe = set().union(*sets) if sets else set()
    found = []
    for size in range(1, len(universe) + 1):
        for combo in combinations(universe, size):
            c = set(combo)
            if is_hitting_set(c, sets) and is_minimal(c, sets) and c not in found:
                found.append(c)
    return found


def family(sets):
    return {frozenset(s) for s in sets}


class TestMinimalHittingSets(unittest.TestCase):
    def test_small(self):
        cores = [{"g1", "g2"}, {"g2", "g3"}, {"g1", "g3"}]
        self.assertEqual(family(all_minimal_hitting_sets(cores)),
                         {frozenset({"g1", "g2"}), frozenset({"g2", "g3"}), frozenset({"g1", "g3"})})

    def test_edge_cases(self):
        self.assertEqual(all_minimal_hitting_sets([]), [])
        self.assertEqual(all_minimal_hitting_sets([set()]), [])
        self.assertEqual(all_minimal_hitting_sets([{"a"}, set()]), [])
        self.assertEqual(all_minimal_hitting_sets([{"a"}]), [{"a"}])
        self.assertEqual(family(all_minimal_hitting_sets([{"a", "b"}, {"a", "b"}, {"a"}])), {frozenset({"a"})})

    def test_order_is_size_then_names(self):
        out = all_minimal_hitting_sets([{"c", "a"}, {"b"}])
        self.assertEqual(out, [{"a", "b"}, {"b", "c"}])

    def test_random_against_exhaustive(self):
        rnd = random.Random(20261206)
        for _ in range(400):
            n = rnd.randint(1, 15)
            names = [f"g{i}" for i in range(n)]
            sets = [set(rnd.sample(names, rnd.randint(1, min(n, 6)))) for _ in range(rnd.randint(1, 12))]
            got = all_minimal_hitting_sets(sets)
            self.assertEqual(len(got), len(family(got)))
            self.assertEqual(family(got), family(exhaustive(sets)), sets)


if __name__ == "__main__":
    unittest.main()
