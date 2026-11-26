"""Boundary tests use explicitly synthetic labels, never study replacements."""
from __future__ import annotations
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import replay
from verify_results import compare_hashes,independent_theory,numeric_hashes


class ReplayBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.synthetic = np.arange(570).reshape(57,10) < 280

    def test_all_responses_zero_effect_and_full_flips(self):
        condition = dict(condition_id=500,S=570,k=2,q=0.,h=0.,e=0.,mislabel=0.)
        unchanged,_ = replay.simulate_condition(self.synthetic,condition,912,25)
        self.assertTrue((unchanged["audit_realized"] == 280).all())
        self.assertTrue((unchanged["rand_realized"] == 280).all())
        condition.update(q=1.,h=1.)
        flipped,_ = replay.simulate_condition(self.synthetic,condition,912,25)
        self.assertTrue((flipped["audit_realized"] == 290).all())
        self.assertTrue((flipped["audit_rescued"] == 280).all())
        self.assertTrue((flipped["audit_harmed"] == 290).all())

    def test_floor_budget_and_infeasible_boundaries(self):
        condition = dict(condition_id=500,S=120,k=1,q=.8,h=.1,e=.5,mislabel=0.)
        _,accounting = replay.simulate_condition(self.synthetic,condition,912,5)
        self.assertEqual(accounting["unique_interventions"],91)
        self.assertEqual(accounting["used_slots"],119.5)
        self.assertEqual(accounting["unused_budget"],.5)
        condition.update(e=1.)
        _,accounting = replay.simulate_condition(self.synthetic,condition,912,5)
        self.assertEqual(accounting["unique_interventions"],63)
        self.assertEqual(accounting["used_slots"],120)
        condition.update(k=2)
        with self.assertRaises(ValueError):
            replay.simulate_condition(self.synthetic,condition,912,5)

    def test_negative_control_new_global_permutation_each_repeat(self):
        actual_evaluate = replay.evaluate
        seen = []
        def inspect(selected,truth,uniforms,q,h):
            seen.append(truth.copy())
            return actual_evaluate(selected,truth,uniforms,q,h)
        condition = dict(condition_id=500,S=120,k=1,q=.8,h=.1,e=0.,mislabel=0.)
        with mock.patch("replay.evaluate",side_effect=inspect):
            replay.simulate_condition(self.synthetic,condition,912,30,negative=True)
        self.assertEqual(len(seen),2)
        for truth in seen:
            self.assertEqual(truth.shape,(30,570))
            self.assertEqual(truth.reshape(30,57,10).shape,(30,57,10))
            self.assertTrue((truth.sum(axis=1) == 280).all())
            self.assertEqual(len(np.unique(truth,axis=0)),30)
        self.assertTrue(np.array_equal(seen[0],seen[1]))

    def test_unaudited_true_label_changes_do_not_change_selection(self):
        condition = dict(condition_id=500,S=120,k=1,q=.8,h=.1,e=0.,mislabel=0.)
        audit_rng = replay.rng_streams(912,500)[0]
        indices = np.argsort(audit_rng.random((1,57,10)),axis=2)[:,:,:1]
        audited = np.zeros((1,57,10),dtype=bool)
        np.put_along_axis(audited,indices,True,axis=2)
        changed = self.synthetic.copy()
        changed[~audited[0]] = ~changed[~audited[0]]
        actual_selection = replay.audit_selection
        masks = []
        def inspect(*args,**kwargs):
            selected,accounting = actual_selection(*args,**kwargs)
            masks.append(selected.copy())
            return selected,accounting
        with mock.patch("replay.audit_selection",side_effect=inspect):
            replay.simulate_condition(self.synthetic,condition,912,1)
            replay.simulate_condition(changed,condition,912,1)
        self.assertTrue(np.array_equal(masks[0],masks[1]))

    def test_independent_theory_and_hash_change_detection(self):
        result = independent_theory(570,280,120,.8,.1)
        self.assertAlmostEqual(result["mean"],238.94736842105263)
        self.assertEqual(independent_theory(570,280,570,.8,.1)["conditional_variance"],0)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"table.csv").write_text("value\n1\n",encoding="utf-8")
            (root/"ignored.log").write_text("timestamp",encoding="utf-8")
            before = numeric_hashes(root)
            self.assertEqual(set(before["files"]),{"table.csv"})
            self.assertTrue(compare_hashes(before,numeric_hashes(root))["match"])
            (root/"table.csv").write_text("value\n2\n",encoding="utf-8")
            mismatch = compare_hashes(before,numeric_hashes(root))
            self.assertFalse(mismatch["match"])
            self.assertEqual(mismatch["changed"],["table.csv"])


if __name__ == "__main__":
    unittest.main()
