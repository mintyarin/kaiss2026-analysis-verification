"""Meaningful invariants, analytic checks, and determinism; synthetic test fixtures only."""
from __future__ import annotations
import math
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from replay import audit_selection, evaluate, random_theory, simulate_condition
from make_replay_config import make_config


class ReplayTests(unittest.TestCase):
    def test_grid_and_feasibility(self):
        config = make_config()
        self.assertEqual(len(config["conditions"]), 324)
        self.assertEqual(sum(c["feasible"] for c in config["conditions"]), 270)

    def test_budget_duplicate_and_no_label_leak(self):
        indices = np.array([[[0], [1]]])
        observed = np.array([[[True], [False]]])
        scores = np.array([[[.2,.1,.3], [.1,.2,.3]]])
        selected, accounting = audit_selection(indices, observed, np.array([[.2,.4]]), scores, 4, .5)
        self.assertEqual(selected.sum(), 3)
        self.assertEqual(accounting["used_slots"], 4)
        self.assertEqual(accounting["unused_budget"], 0)
        # Selection interface accepts no unaudited true labels: cannot depend on them.
        self.assertTrue(selected[0, 0])
        self.assertTrue(selected[0, 1])
        self.assertTrue(selected[0, 4])
        with self.assertRaises(ValueError):
            audit_selection(indices, observed, np.array([[.2,.4]]), scores, 1, .5)

    def test_original_label_only_interventions(self):
        selected = np.ones((1,4), dtype=bool)
        truth = np.array([[True, True, False, False]])
        uniforms = np.array([[.1,.9,.05,.8]])
        out = evaluate(selected, truth, uniforms, .8,.1)
        self.assertEqual(out["rescued"][0], 1)
        self.assertEqual(out["harmed"][0], 1)
        self.assertEqual(out["realized"][0], 2)
        self.assertAlmostEqual(out["conditional"][0], .6)
        # With q=1,h=0 all originally wrong selected responses are rescued exactly once.
        out = evaluate(selected, truth, uniforms, 1, 0)
        self.assertEqual(out["realized"][0], 0)
        self.assertEqual(out["harmed"][0], 0)

    def test_finite_population_theory(self):
        out = random_theory(570,280,120,.8,.1)
        self.assertAlmostEqual(out["mean"],238.94736842105263)
        out2 = random_theory(570,280,300,.8,.1)
        self.assertAlmostEqual(out2["mean"],177.3684210526316)
        self.assertAlmostEqual(random_theory(570,280,570,.8,.1)["conditional_variance"],0)
        self.assertGreater(out["realized_variance"],out["conditional_variance"])

    def test_determinism_permutation_and_random_moments(self):
        fixture = np.arange(570).reshape(57,10) < 280
        c = dict(condition_id=321, S=120,k=1,q=.8,h=.1,e=0.,mislabel=.1)
        a, ac = simulate_condition(fixture,c,20261127,100)
        b, bc = simulate_condition(fixture,c,20261127,100)
        self.assertTrue(a.equals(b))
        self.assertEqual(ac,bc)
        neg, _ = simulate_condition(fixture,c,20261127,100,negative=True)
        self.assertEqual(len(neg),100)
        self.assertTrue((neg["audit_selected_errors"]+neg["audit_selected_correct"] == 120).all())
        # Distribution test on a fixed synthetic fixture, not selected to match manuscript.
        sample, _ = simulate_condition(fixture,c,87142,12000)
        theory = random_theory(570,280,120,.8,.1)
        for name in ["realized","conditional"]:
            vals = sample[f"rand_{name}"].to_numpy()
            variance = theory[f"{name}_variance"]
            self.assertLess(abs(vals.mean()-theory["mean"]),6*math.sqrt(variance/len(vals)))
            self.assertLess(abs(vals.var(ddof=1)/variance-1),.08)


if __name__ == "__main__":
    unittest.main()
