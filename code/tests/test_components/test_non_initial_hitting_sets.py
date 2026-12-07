"""
trivialGD never removes an initial guarantee: its hitting sets are taken over the cores without the initial
guarantees, which gives exactly the minimal hitting sets of the cores that contain no initial guarantee.
"""
import os
import random
import unittest

from spec_repair.diagnosis.trivial_solution import _non_initial
from spec_repair.model.spectra_specification import SpectraSpecification
from spec_repair.util.set_util import all_minimal_hitting_sets

MINEPUMP = os.path.join(os.path.dirname(__file__), "..", "..", "input-files", "case-studies", "spectra",
                        "case_study_2", "minepump", "original.spectra")
INI = "initial_guarantee"
GARS = [INI, "guarantee1_1", "guarantee2_1"]


def family(sets):
    return {frozenset(s) for s in sets}


class TestNonInitialHittingSets(unittest.TestCase):
    def setUp(self):
        self.spec = SpectraSpecification.from_file(MINEPUMP)

    def test_initial_guarantee_never_hit(self):
        cores = [{INI, "guarantee1_1"}, {"guarantee1_1", "guarantee2_1"}]
        self.assertEqual(family(all_minimal_hitting_sets(_non_initial(self.spec, cores))), {frozenset({"guarantee1_1"})})

    def test_same_as_filtering_unrestricted_family(self):
        rng = random.Random(0)
        for _ in range(500):
            cores = [set(rng.sample(GARS, rng.randint(1, 3))) for _ in range(rng.randint(1, 4))]
            if any(c == {INI} for c in cores):
                continue
            expected = {h for h in family(all_minimal_hitting_sets(cores)) if INI not in h}
            self.assertEqual(family(all_minimal_hitting_sets(_non_initial(self.spec, cores))), expected)

    def test_core_of_initial_guarantees_only(self):
        with self.assertRaises(RuntimeError):
            _non_initial(self.spec, [{INI}])


if __name__ == "__main__":
    unittest.main()
