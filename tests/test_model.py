"""Boundary and independent finite-population checks for the capacity model."""
from fractions import Fraction
import importlib.util
import math
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    "capacity_model", Path(__file__).resolve().parents[1] / "scripts" / "model.py")
model = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(model)


class CapacityModelTests(unittest.TestCase):
    def test_no_alerts_zero_capacity_no_intervention(self):
        self.assertEqual(model.residual_rate(.3, 0, 0, .5, .8, .1), .3)
        self.assertEqual(model.residual_rate(.3, .6, .2, 0, .8, .1), .3)
        self.assertEqual(model.residual_rate(.3, .6, .2, .5, 0, 0), .3)

    def test_full_review_plateau(self):
        for capacity in (.078, .1, .5, 1, 2):
            self.assertAlmostEqual(model.residual_rate(.1, .6, .02, capacity, .8, .1), .0538)

    def test_rational_crossover_and_regime(self):
        exact = model.exact_policy_values()
        self.assertEqual(exact["positive_crossover"], Fraction(231, 1300))
        c = float(exact["positive_crossover"])
        self.assertLess(.078, c)
        self.assertLess(c, .225)
        self.assertAlmostEqual(model.residual_rate(.1, .6, .02, c, .8, .1),
                               model.residual_rate(.1, .9, .15, c, .8, .1))
        self.assertLess(model.residual_rate(.1, .6, .02, .177, .8, .1),
                        model.residual_rate(.1, .9, .15, .177, .8, .1))
        self.assertGreater(model.residual_rate(.1, .6, .02, .178, .8, .1),
                           model.residual_rate(.1, .9, .15, .178, .8, .1))

    def test_jointly_constrained_ranking_cannot_reverse(self):
        for c in (.001, .02, .05, .078):
            self.assertLess(model.residual_rate(.1, .6, .02, c, .8, .1),
                            model.residual_rate(.1, .9, .15, c, .8, .1))
        with self.assertRaises(ValueError):
            model.constrained_residual(.1, .6, .02, .1, .8, .1)

    def test_exhaustive_boundaries_and_finite_population(self):
        checks = model.boundary_checks()
        self.assertEqual(checks["probability_capacity_cases"], 3 ** 5 * 6)
        self.assertEqual(len(checks["finite_population"]["checks"]), 6)

    def test_invalid_probabilities_and_capacity(self):
        good = dict(p=.1, d=.6, f=.02, c=.1, q=.8, h=.1)
        for name in ("p", "d", "f", "q", "h"):
            for value in (-.01, 1.01, math.nan, math.inf):
                with self.assertRaises(ValueError):
                    model.residual_rate(**{**good, name: value})
        for value in (-.01, math.nan, math.inf):
            with self.assertRaises(ValueError):
                model.residual_rate(**{**good, "c": value})


if __name__ == "__main__":
    unittest.main()
