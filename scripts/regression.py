"""Recalculate education outcomes and audit the released GPT labels.

One-way cluster sandwich matches sandwich::vcovCL(lm, cluster=~Class)
defaults HC1 and cadjust=TRUE. No student records are written to results.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

NUMERIC = ["GPTBase", "GPTTutor", "gpa_prev"]
FACTORS = ["teacher", "Session", "Grader", "Year"]
ARMS = [("control", "Control"), ("vanilla", "GPT Base"), ("augmented", "GPT Tutor")]
PRINTED = {"Part2Tot": {"GPTBase": (.137, .031), "GPTTutor": (.361, .032), "gpa_prev": (.802, .076)},
           "Part3Tot": {"GPTBase": (-.054, .022), "GPTTutor": (-.004, .013), "gpa_prev": (1.334, .069)}}


def native(value):
    if isinstance(value, dict):
        return {str(k): native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [native(x) for x in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def model_matrix(frame: pd.DataFrame, outcome: str):
    columns = [outcome, "Class"] + NUMERIC + FACTORS
    complete = frame.dropna(subset=columns).copy()
    numeric = complete[NUMERIC].reset_index(drop=True).astype(float)
    # Numeric factor levels sort numerically as R factor() does for these columns.
    categorical = complete[FACTORS].reset_index(drop=True).copy()
    for column in FACTORS:
        levels = sorted(categorical[column].unique())
        categorical[column] = pd.Categorical(categorical[column], categories=levels)
    dummies = pd.get_dummies(categorical, drop_first=True, dtype=float)
    design = pd.concat([numeric, dummies], axis=1)
    design.insert(0, "Intercept", 1.0)
    return complete, design


def cluster_ols(frame: pd.DataFrame, outcome: str):
    data, design = model_matrix(frame, outcome)
    x, y = design.to_numpy(dtype=float), data[outcome].to_numpy(dtype=float)
    groups = data["Class"].to_numpy()
    n, k = x.shape
    rank = int(np.linalg.matrix_rank(x))
    if rank != k:
        raise ValueError(f"Rank deficient model: rank {rank}, columns {k}")
    unique = np.unique(groups)
    g = len(unique)
    if g < 2 or n <= k:
        raise ValueError("Insufficient observations or clusters")
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    residuals = y - x @ beta
    bread = np.linalg.inv(x.T @ x)
    scores = np.stack([x[groups == group].T @ residuals[groups == group] for group in unique])
    meat = scores.T @ scores
    correction = g / (g - 1) * (n - 1) / (n - k)
    covariance = bread @ meat @ bread * correction
    se = np.sqrt(np.diag(covariance))
    z = beta / se
    critical = stats.t.ppf(.975, g - 1)
    table = pd.DataFrame({"outcome": outcome, "term": design.columns, "estimate": beta,
        "cluster_se_HC1": se, "ci95_low_t_cluster": beta - critical * se,
        "ci95_high_t_cluster": beta + critical * se, "p_t_cluster": 2 * stats.t.sf(abs(z), g - 1),
        "ci95_low_normal_original_stargazer": beta - stats.norm.ppf(.975) * se,
        "ci95_high_normal_original_stargazer": beta + stats.norm.ppf(.975) * se,
        "p_normal_original_stargazer": 2 * stats.norm.sf(abs(z)),
        "N": n, "G": g, "K": k, "rank": rank, "t_cluster_df": g - 1,
        "original_stargazer_reference_df": "infinity", "residual_df": n - k,
        "small_sample_covariance_multiplier": correction})
    r2 = 1 - float(residuals @ residuals) / float(((y - y.mean()) ** 2).sum())
    metadata = {"outcome": outcome, "observations": n, "clusters": g, "parameters": k,
        "rank": rank, "residual_df": n - k, "cluster_t_df": g - 1, "small_sample_multiplier": correction,
        "HC1_df_factor": (n - 1) / (n - k), "cluster_factor": g / (g - 1),
        "formula": f"{outcome} ~ GPTBase + GPTTutor + gpa_prev + factor(teacher) + factor(Session) + factor(Grader) + factor(Year)",
        "factor_levels": {c: sorted(data[c].unique().tolist()) for c in FACTORS},
        "r_squared": r2, "adjusted_r_squared": 1 - (1 - r2) * (n - 1) / (n - k),
        "outcome_scale": "0 to 1", "GPA_scale": "previous GPA normalized 0 to 1",
        "covariance_method": "(X'X)^-1 sum_g [(X_g'u_g)(X_g'u_g)'] (X'X)^-1 * G/(G-1) * (N-1)/(N-K)",
        "inference": "Report t(G-1) CI/p separately from the original stargazer default standard-normal p (se supplied, p.auto=TRUE)."}
    return table, metadata, covariance, data, design


def gpt_audit(gpt: pd.DataFrame):
    labels = gpt[[f"g{i}" for i in range(10)]].to_numpy()
    if labels.shape != (57, 10):
        raise ValueError(f"Unexpected GPT label shape {labels.shape}")
    if pd.isna(labels).any() or set(np.unique(labels)) != {"correct", "logical", "arithmetic"}:
        raise ValueError("Missing or unknown GPT correctness label")
    correct = (labels == "correct").sum(axis=1)
    logical = (labels == "logical").sum(axis=1)
    arithmetic = (labels == "arithmetic").sum(axis=1)
    for observed, name in [(correct, "total_correct"), (logical, "logical_errors"), (arithmetic, "arithmetic_errors")]:
        if not np.array_equal(observed, gpt[name].to_numpy()):
            raise ValueError(f"Released aggregate {name} conflicts with cell labels")
    error = 10 - correct
    # All ordered distinct-response pairs within a problem: 10*9 per problem.
    error_error = int((error * (error - 1)).sum())
    correct_error = int((correct * error).sum())
    error_first = int((error * 9).sum())
    correct_first = int((correct * 9).sum())
    summary = {"problems": int(gpt["problem"].nunique()), "responses_per_problem": 10,
        "total_responses": int(labels.size), "correct": int(correct.sum()), "errors": int(error.sum()),
        "logical_errors": int(logical.sum()), "arithmetic_errors": int(arithmetic.sum()),
        "label_mapping": {"correct": "originally correct", "logical": "originally erroneous logical solution", "arithmetic": "originally erroneous arithmetic calculation"},
        "conditional_pair_definition": "Choose an ordered pair of two DISTINCT responses from the SAME problem; pool all 57*10*9 equally weighted ordered pairs. Response columns are repeated independent queries, without temporal ordering.",
        "ordered_pairs_total": int(labels.shape[0] * 10 * 9), "error_given_error_numerator": error_error,
        "error_given_error_denominator": error_first, "error_given_error": error_error / error_first,
        "error_given_correct_numerator": correct_error, "error_given_correct_denominator": correct_first,
        "error_given_correct": correct_error / correct_first,
        "temporal_causal_interpretation": False,
        "recoding": "Released labels used unchanged; no new GPT calls and no fresh blinded human recoding."}
    return summary


def run(source: Path, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    raw_path = source / "main_regressions/final_data.csv"
    gpt_path = source / "main_regressions/gpt_answers_full.csv"
    raw = pd.read_csv(raw_path)
    main = raw.loc[raw["Honors"].eq(0)].copy()
    all_needed = ["Part2Tot", "Part3Tot", "Class"] + NUMERIC + FACTORS
    complete = main.dropna(subset=all_needed)
    counts = {"raw_rows": len(raw), "raw_unique_students": raw["Student ID"].nunique(),
        "raw_unique_classes": raw["Class"].nunique(), "excluded_honors_rows": int(raw["Honors"].eq(1).sum()),
        "excluded_missing_or_other_Honors_rows": int((~raw["Honors"].isin([0,1])).sum()),
        "non_honors_rows": len(main), "non_honors_students": main["Student ID"].nunique(),
        "non_honors_classes": main["Class"].nunique(), "complete_both_outcomes_rows": len(complete),
        "complete_both_outcomes_students": complete["Student ID"].nunique(),
        "complete_both_outcomes_classes": complete["Class"].nunique(),
        "excluded_for_missing_after_honors": len(main) - len(complete),
        "duplicate_full_rows_raw": int(raw.duplicated().sum()),
        "duplicate_student_session_keys_raw": int(raw.duplicated(["Student ID", "Session"]).sum()),
        "duplicate_student_session_keys_non_honors": int(main.duplicated(["Student ID", "Session"]).sum()),
        "missing_key_values_raw": raw[["Student ID", "Session"]].isna().sum().to_dict(),
        "student_observation_count_distribution_non_honors": main.groupby("Student ID").size().value_counts().sort_index().to_dict(),
        "missing_by_model_column_non_honors": main[all_needed].isna().sum().to_dict(),
        "maximum_treatment_arms_within_class": int(main.groupby("Class")["Treatment arm"].nunique().max()),
        "interpretation": "One row is a student-session. Multiple sessions per student are repeated observations, not duplicates. Exclude Honors!=0; drop missing outcome or required covariate per model. No non-complier or survey-only exclusion is added to the main ITT model."}
    if counts["duplicate_student_session_keys_raw"]:
        raise ValueError("Duplicate student-session composite keys must be resolved")
    descriptive = []
    for arm, name in ARMS:
        arm_data = main.loc[main["Treatment arm"].eq(arm)]
        descriptive.append({"arm_code": arm, "arm": name, "N_student_sessions": len(arm_data),
            "N_students": arm_data["Student ID"].nunique(), "N_classes": arm_data["Class"].nunique(),
            "practice_N_nonmissing": arm_data["Part2Tot"].notna().sum(), "exam_N_nonmissing": arm_data["Part3Tot"].notna().sum(),
            "practice_mean": arm_data["Part2Tot"].mean(), "exam_mean": arm_data["Part3Tot"].mean(),
            "practice_mean_percent": arm_data["Part2Tot"].mean() * 100,
            "exam_mean_percent": arm_data["Part3Tot"].mean() * 100,
            "practice_sd": arm_data["Part2Tot"].std(ddof=1), "exam_sd": arm_data["Part3Tot"].std(ddof=1)})
    pd.DataFrame(descriptive).to_csv(output / "descriptive_by_arm.csv", index=False, float_format="%.15g")
    tables, models, checks = [], [], []
    for outcome in ["Part2Tot", "Part3Tot"]:
        table, metadata, covariance, data, design = cluster_ols(main, outcome)
        tables.append(table)
        models.append(metadata)
        pd.DataFrame(covariance, index=design.columns, columns=design.columns).to_csv(output / f"covariance_{outcome}.csv", float_format="%.15g")
        # Independent statsmodels implementation of one-way cluster covariance.
        import statsmodels.api as sm
        fit = sm.OLS(data[outcome].to_numpy(), design.to_numpy()).fit()
        from statsmodels.stats.sandwich_covariance import cov_cluster
        reference = cov_cluster(fit, data["Class"].to_numpy(), use_correction=True)
        max_difference = float(np.max(np.abs(reference - covariance)))
        if not np.allclose(reference, covariance, atol=1e-10, rtol=1e-8):
            raise AssertionError("Independent cluster covariance cross-check failed")
        checks.append({"check": "statsmodels_cluster_covariance_match", "outcome": outcome,
            "max_abs_difference": max_difference, "passed": True})
    regression = pd.concat(tables, ignore_index=True)
    regression.to_csv(output / "regression_coefficients.csv", index=False, float_format="%.15g")
    published = []
    for outcome, terms in PRINTED.items():
        for term, (estimate, se) in terms.items():
            row = regression.loc[(regression.outcome == outcome) & (regression.term == term)].iloc[0]
            published.append({"source_location": "Bastani et al. (2025) published Table 1", "outcome": outcome, "term": term,
                "paper_estimate": estimate, "calculated_estimate": row.estimate, "estimate_difference": row.estimate - estimate,
                "paper_se": se, "calculated_cluster_se": row.cluster_se_HC1, "se_difference": row.cluster_se_HC1 - se,
                "matches_estimate_at_published_3_decimals": abs(row.estimate - estimate) < .0005,
                "matches_se_at_published_3_decimals": abs(row.cluster_se_HC1 - se) < .0005})
    pd.DataFrame(published).to_csv(output / "published_table1_comparison.csv", index=False, float_format="%.15g")
    gpt = gpt_audit(pd.read_csv(gpt_path))
    outputs = {"data_audit.json": counts, "models.json": models, "gpt_label_audit.json": gpt,
        "regression_crosschecks.json": checks,
        "input_hashes.json": {str(p.relative_to(source)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in [raw_path, gpt_path]}}
    for filename, payload in outputs.items():
        (output / filename).write_text(json.dumps(native(payload), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(native({"data_audit": counts, "models": models, "GPT_label_audit": gpt, "independent_covariance_checks": checks}), ensure_ascii=False, indent=2))
    return counts, models, gpt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("data/source"))
    parser.add_argument("--output", type=Path, default=Path("results/regression"))
    args = parser.parse_args()
    run(args.source, args.output)
