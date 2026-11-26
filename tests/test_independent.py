"""Exact probability oracle tested independently of replay's selector."""
from fractions import Fraction
import importlib.util
import itertools
import math
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    "independent_replay", Path(__file__).resolve().parents[1] / "scripts" / "independent_replay_audit.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class IndependentReplayTests(unittest.TestCase):
    def test_random_theory_variances_by_exact_outcome_enumeration(self):
        replay_spec = importlib.util.spec_from_file_location(
            "independent_replay_target", Path(__file__).resolve().parents[1] / "scripts" / "replay.py")
        replay = importlib.util.module_from_spec(replay_spec)
        replay_spec.loader.exec_module(replay)
        n, errors, slots = 5, 2, 2
        q, h = Fraction(4, 5), Fraction(1, 10)
        realized, conditional = [], []
        selection_prob = Fraction(1, math.comb(n, slots))
        for subset in itertools.combinations(range(n), slots):
            selected_errors = sum(index < errors for index in subset)
            conditional.append((selection_prob, errors - q * selected_errors + h * (slots-selected_errors)))
            for events in itertools.product((0, 1), repeat=slots):
                probability = selection_prob
                outcome = errors
                for index, event in zip(subset, events):
                    chance = q if index < errors else h
                    probability *= chance if event else 1 - chance
                    outcome += (-event if index < errors else event)
                realized.append((probability, Fraction(outcome)))
        theory = replay.random_theory(n, errors, slots, float(q), float(h))
        for label, distribution in [("realized", realized), ("conditional", conditional)]:
            self.assertEqual(sum(prob for prob, _ in distribution), 1)
            mean = sum(prob * value for prob, value in distribution)
            variance = sum(prob * (value-mean)**2 for prob, value in distribution)
            self.assertAlmostEqual(float(mean), theory["mean"], places=14)
            self.assertAlmostEqual(float(variance), theory[f"{label}_variance"], places=14)

    def test_dp_equals_actual_question_exhaustion_enumeration(self):
        # Includes partial last questions and high/low group boundary crossings.
        for reviews in (3, 4, 5, 6, 7, 8, 9):
            oracle = audit.exact_one_audit([0, 1, 3], 3, reviews)
            enumerated = audit.brute_force_question_exhaustion([0, 1, 3], 3, reviews)
            self.assertEqual(oracle["expected_selected_errors"], enumerated)
            self.assertEqual(oracle["probability_mass_total"], Fraction(1))

    def test_all_correct_all_error_and_all_reviewed(self):
        for reviews in (57, 63, 120, 243, 300, 570):
            self.assertEqual(audit.exact_one_audit([0] * 57, 10, reviews)["expected_selected_errors"], 0)
            self.assertEqual(audit.exact_one_audit([10] * 57, 10, reviews)["expected_selected_errors"], reviews)
        counts = [j % 11 for j in range(57)]
        self.assertEqual(audit.exact_one_audit(counts, 10, 570)["expected_selected_errors"], sum(counts))
        self.assertEqual(audit.exact_one_audit(counts, 10, 57)["expected_selected_errors"], Fraction(sum(counts), 10))

    def test_permuting_question_order_preserves_expectation(self):
        self.assertEqual(audit.exact_one_audit([0, 2, 3, 1], 3, 7),
                         audit.exact_one_audit([1, 3, 2, 0], 3, 7))

    def test_invalid_counts_and_unfunded_audits(self):
        for counts, size, reviews in [([], 10, 0), ([1], 1, 1),
                                       ([4], 3, 3), ([1, 2], 3, 1),
                                       ([1, 2], 3, 7), ([-1], 3, 1)]:
            with self.assertRaises(ValueError):
                audit.exact_one_audit(counts, size, reviews)


if __name__ == "__main__":
    unittest.main()
