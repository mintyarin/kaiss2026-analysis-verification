"""Meaningful covariance, row-key, and GPT-label integrity checks."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from regression import cluster_ols, gpt_audit


def test_cluster_covariance_differs_from_individual_HC1():
    rng = np.random.default_rng(17)
    n, g = 240, 12
    group = np.repeat(np.arange(g), n // g)
    x = rng.normal(size=n)
    frame = pd.DataFrame({"GPTBase": x, "GPTTutor": rng.normal(size=n), "gpa_prev": rng.normal(size=n),
        "Class": group, "teacher": 1, "Session": 1, "Grader": 1, "Year": 9})
    frame["y"] = 2*x + rng.normal(size=g)[group] + rng.normal(size=n)/3
    table, metadata, covariance, data, design = cluster_ols(frame, "y")
    import statsmodels.api as sm
    from statsmodels.stats.sandwich_covariance import cov_cluster
    fit = sm.OLS(data.y.to_numpy(), design.to_numpy()).fit()
    np.testing.assert_allclose(covariance, cov_cluster(fit, group), atol=1e-12)
    assert not np.allclose(covariance, fit.get_robustcov_results(cov_type="HC1").cov_params())
    assert metadata["cluster_t_df"] == g - 1
    assert metadata["small_sample_multiplier"] == g/(g-1) * (n-1)/(n-design.shape[1])


def test_per_model_missing_exclusion():
    rng = np.random.default_rng(19)
    n = 80
    frame = pd.DataFrame({"GPTBase": rng.normal(size=n), "GPTTutor": rng.normal(size=n), "gpa_prev": rng.normal(size=n),
        "Class": np.repeat(np.arange(8),10), "teacher": 1, "Session": 1, "Grader": 1, "Year": 9,
        "y": rng.normal(size=n)})
    frame.loc[0,"gpa_prev"] = np.nan
    frame.loc[1,"y"] = np.nan
    _, metadata, *_ = cluster_ols(frame,"y")
    assert metadata["observations"] == 78


def test_actual_source_integrity_if_downloaded():
    root = Path(__file__).resolve().parents[1]
    path = root / "data/source/main_regressions/gpt_answers_full.csv"
    if not path.exists():
        pytest.skip("Run fetch_sources.py first")
    summary = gpt_audit(pd.read_csv(path))
    assert summary["total_responses"] == 570
    assert summary["correct"] + summary["errors"] == 570
    assert summary["logical_errors"] + summary["arithmetic_errors"] == summary["errors"]
    assert summary["ordered_pairs_total"] == 57*10*9


def test_unknown_gpt_labels_rejected():
    fake = pd.DataFrame({"problem":range(57), **{f"g{i}":["correct"]*57 for i in range(10)},
        "total_correct":[10]*57, "logical_errors":[0]*57, "arithmetic_errors":[0]*57})
    fake.loc[0,"g0"]="unknown"
    with pytest.raises(ValueError, match="Missing or unknown"):
        gpt_audit(fake)
