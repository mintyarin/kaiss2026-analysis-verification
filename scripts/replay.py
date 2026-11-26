"""Fixed-design replay on released GPT correctness labels; no new GPT calls.

Selection uses only audited pre-intervention labels. Real labels of unaudited
responses are passed to the evaluator, never to the selection routine.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd


def load_labels(source: Path) -> tuple[np.ndarray, dict]:
    frame = pd.read_csv(source)
    cols = [f"g{i}" for i in range(10)]
    labels = frame[cols].to_numpy()
    allowed = {"correct", "logical", "arithmetic"}
    if not set(labels.ravel()).issubset(allowed) or labels.shape != (57, 10):
        raise ValueError("Expected 57 questions, 10 categorical labels per question")
    if frame["problem"].duplicated().any():
        raise ValueError("Duplicate problem IDs")
    if not frame[[str(i) for i in range(10)]].notna().all().all():
        raise ValueError("Missing released response text")
    for name, column in [("correct", "total_correct"), ("logical", "logical_errors"),
                         ("arithmetic", "arithmetic_errors")]:
        if not np.array_equal((labels == name).sum(axis=1), frame[column].to_numpy()):
            raise ValueError(f"Label mapping disagrees with released row totals: {name}")
    errors = labels != "correct"
    total_err = int(errors.sum())
    # Ordered pairs of DISTINCT response slots within the same question.
    ep = errors.sum(axis=1)
    numerator_error = int((ep * (ep - 1)).sum())
    denom_error = int((ep * 9).sum())
    numerator_correct = int(((10 - ep) * ep).sum())
    denom_correct = int(((10 - ep) * 9).sum())
    return errors, dict(
        questions=57, responses_per_question=10, responses=570,
        correct=int((~errors).sum()), errors=total_err,
        logical=int((labels == "logical").sum()), arithmetic=int((labels == "arithmetic").sum()),
        label_mapping={"correct": "correct", "logical": "error", "arithmetic": "error"},
        conditional_error_given_other_error=numerator_error / denom_error,
        conditional_error_given_other_correct=numerator_correct / denom_correct,
        error_pair_numerator=numerator_error, error_pair_denominator=denom_error,
        correct_pair_numerator=numerator_correct, correct_pair_denominator=denom_correct,
        pair_definition="Ordered distinct response pairs within question; no temporal interpretation",
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())


def random_theory(n: int, errors: int, s: int, q: float, h: float) -> dict:
    """Exact finite population mean/variance for both supported estimators."""
    p = errors / n
    var_x = s * p * (1 - p) * (n - s) / (n - 1) if n > 1 else 0.
    conditional_var = (q + h) ** 2 * var_x
    realized_var = conditional_var + q * (1 - q) * s * p + h * (1 - h) * s * (1 - p)
    return dict(mean=errors - q * s * p + h * s * (1 - p),
                conditional_variance=conditional_var, realized_variance=realized_var,
                selected_error_variance=var_x)


def rng_streams(seed: int, condition_id: int) -> list[np.random.Generator]:
    return [np.random.Generator(np.random.PCG64(s))
            for s in np.random.SeedSequence([seed, condition_id]).spawn(6)]


def audit_selection(audit_indices: np.ndarray, observed_audit_labels: np.ndarray,
                    tie_scores: np.ndarray, response_scores: np.ndarray,
                    s: int, e: float) -> tuple[np.ndarray, dict]:
    """Does not accept unaudited true labels. Arrays are batch x question x k."""
    b, questions, k = audit_indices.shape
    per_question = response_scores.shape[2]
    n = questions * per_question
    audit_n = questions * k
    extra_cost = audit_n * e
    cost = audit_n + extra_cost
    if cost > s:
        raise ValueError("Infeasible audit cost")
    additional = min(n - audit_n, math.floor(s - cost))
    selected = np.zeros((b, questions, per_question), dtype=bool)
    np.put_along_axis(selected, audit_indices, True, axis=2)
    # Stable ranking by initial observed error count, then continuous uniform tie-break.
    question_order = np.argsort(-(observed_audit_labels.sum(axis=2) + tie_scores), axis=1)
    question_rank = np.argsort(question_order, axis=1)
    priorities = question_rank[:, :, None] * 2 + response_scores
    priorities[selected] = np.inf
    flat = selected.reshape(b, n)
    if additional:
        chosen = np.argsort(priorities.reshape(b, n), axis=1)[:, :additional]
        np.put_along_axis(flat, chosen, True, axis=1)
    unique = flat.sum(axis=1)
    if not np.all(unique == audit_n + additional):
        raise AssertionError("Duplicate review or wrong selection count")
    used = audit_n + additional + extra_cost
    if used > s or not np.isfinite(used):
        raise AssertionError("Budget exceeded")
    return flat, dict(audit_responses=audit_n, additional_reviews=additional,
                      audit_extra_cost=extra_cost, used_slots=used,
                      unique_interventions=audit_n + additional, unused_budget=s-used)


def evaluate(selected: np.ndarray, truth: np.ndarray, uniforms: np.ndarray,
             q: float, h: float) -> dict[str, np.ndarray]:
    original_errors = truth.sum(axis=1)
    selected_errors = (selected & truth).sum(axis=1)
    selected_correct = (selected & ~truth).sum(axis=1)
    rescued = (selected & truth & (uniforms < q)).sum(axis=1)
    harmed = (selected & ~truth & (uniforms < h)).sum(axis=1)
    return dict(selected_errors=selected_errors, selected_correct=selected_correct,
                rescued=rescued, harmed=harmed,
                realized=original_errors-rescued+harmed,
                conditional=original_errors-q*selected_errors+h*selected_correct)


def simulate_condition(errors: np.ndarray, condition: dict, seed: int, repetitions: int,
                       negative: bool = False, batch_size: int = 250) -> tuple[pd.DataFrame, dict]:
    s, k, e = int(condition["S"]), int(condition["k"]), float(condition["e"])
    q, h, mislabel = (float(condition[x]) for x in ["q", "h", "mislabel"])
    questions, per_question = errors.shape
    n = errors.size
    if questions*k*(1+e) > s:
        raise ValueError("Infeasible condition")
    audit_rng, review_rng, tie_rng, noise_rng, intervention_rng, perm_rng = rng_streams(seed, int(condition["condition_id"]))
    frames = []
    accounting = None
    for start in range(0, repetitions, batch_size):
        b = min(batch_size, repetitions-start)
        truth = np.broadcast_to(errors, (b, questions, per_question)).copy()
        if negative:
            # A fresh global permutation in EACH repeat; fixed total and slot geometry.
            permutations = np.argsort(perm_rng.random((b, n)), axis=1)
            truth = np.take_along_axis(truth.reshape(b, n), permutations, axis=1).reshape(b, questions, per_question)
            if not np.all(truth.sum(axis=(1,2)) == errors.sum()):
                raise AssertionError("Negative control changed total errors")
        audit_indices = np.argsort(audit_rng.random((b, questions, per_question)), axis=2)[:, :, :k]
        observed = np.take_along_axis(truth, audit_indices, axis=2)
        observed = observed ^ (noise_rng.random(observed.shape) < mislabel)
        review_scores = review_rng.random((b, questions, per_question))
        tie_scores = tie_rng.random((b, questions))
        audit, accounting = audit_selection(audit_indices, observed, tie_scores, review_scores, s, e)
        rand = np.zeros((b, n), dtype=bool)
        np.put_along_axis(rand, np.argsort(review_scores.reshape(b, n), axis=1)[:, :s], True, axis=1)
        if not np.all(rand.sum(axis=1) == s):
            raise AssertionError("Random sampling without replacement failed")
        uniforms = intervention_rng.random((b, n))
        flat_truth = truth.reshape(b, n)
        rand_values = evaluate(rand, flat_truth, uniforms, q, h)
        audit_values = evaluate(audit, flat_truth, uniforms, q, h)
        row = dict(condition_id=np.repeat(condition["condition_id"], b), repeat=np.arange(start, start+b))
        for policy, values in [("rand", rand_values), ("audit", audit_values)]:
            row.update({f"{policy}_{name}": value for name, value in values.items()})
        row["paired_realized"] = audit_values["realized"] - rand_values["realized"]
        row["paired_conditional"] = audit_values["conditional"] - rand_values["conditional"]
        frames.append(pd.DataFrame(row))
    return pd.concat(frames, ignore_index=True), accounting


def moments(values: np.ndarray) -> dict:
    values = np.asarray(values, dtype=float)
    n = len(values)
    mean = float(values.mean())
    sd = float(values.std(ddof=1)) if n > 1 else float("nan")
    mcse = sd / math.sqrt(n)
    return dict(repetitions=n, mean=mean, sd=sd, mcse=mcse,
                mc95_low=mean-1.959963984540054*mcse,
                mc95_high=mean+1.959963984540054*mcse)


def summarize(frame: pd.DataFrame, condition: dict, accounting: dict,
              errors: np.ndarray, negative: bool = False) -> tuple[list[dict], list[dict]]:
    summaries, comparisons = [], []
    theory = random_theory(errors.size, int(errors.sum()), int(condition["S"]), condition["q"], condition["h"])
    for estimator in ["realized", "conditional"]:
        for policy in ["rand", "audit"]:
            row = dict(condition, negative_control=negative, policy=policy, estimator=estimator,
                       **moments(frame[f"{policy}_{estimator}"].to_numpy()))
            if policy == "audit":
                row.update(accounting)
            else:
                row.update(audit_responses=0, additional_reviews=condition["S"], audit_extra_cost=0,
                           used_slots=condition["S"], unique_interventions=condition["S"], unused_budget=0)
                variance = theory[f"{estimator}_variance"]
                row.update(theory_mean=theory["mean"], theory_variance=variance,
                           empirical_variance=row["sd"]**2,
                           theory_mcse=math.sqrt(variance/row["repetitions"]),
                           mean_minus_theory_in_mcse=(row["mean"]-theory["mean"])/math.sqrt(variance/row["repetitions"]) if variance else 0.)
            summaries.append(row)
        comparisons.append(dict(condition, negative_control=negative, estimator=estimator,
                                difference="audit_minus_rand",
                                **moments(frame[f"paired_{estimator}"].to_numpy())))
    return summaries, comparisons


def run(source: Path, output: Path, config_path: Path, smoke: bool = False) -> dict:
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    if config["master_seed"] != 20261127 or len(config["conditions"]) != 324:
        raise ValueError("Unexpected fixed design")
    errors, audit = load_labels(source)
    output.mkdir(parents=True, exist_ok=True)
    (output / "response_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    repetitions = 30 if smoke else int(config["repetitions"])
    conditions = config["conditions"]
    if smoke:
        conditions = [c for c in conditions if c["q"] == .8 and c["h"] == .1 and c["mislabel"] == 0]
    all_summaries, all_comparisons, infeasible = [], [], []
    reps_path = output / "replay_repetitions.csv.gz"
    # mtime=0 prevents gzip wall-clock metadata from changing reproducibility hashes.
    with reps_path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            first = True
            for c in conditions:
                if not c["feasible"]:
                    infeasible.append(dict(c, status="infeasible_audit_cost_exceeds_budget"))
                    continue
                frame, accounting = simulate_condition(errors, c, config["master_seed"], repetitions)
                gz.write(frame.to_csv(index=False, header=first, float_format="%.12g", lineterminator="\n").encode())
                first = False
                summary, comparison = summarize(frame, c, accounting, errors)
                all_summaries.extend(summary)
                all_comparisons.extend(comparison)
                print(f"condition {c['condition_id']:03d}: {repetitions} repeats completed", flush=True)
    pd.DataFrame(all_summaries).to_csv(output / "replay_summary.csv", index=False, float_format="%.12g", lineterminator="\n")
    pd.DataFrame(all_comparisons).to_csv(output / "replay_paired_differences.csv", index=False, float_format="%.12g", lineterminator="\n")
    pd.DataFrame(infeasible).to_csv(output / "infeasible_conditions.csv", index=False, lineterminator="\n")
    negative = config["negative_control"]
    frame, accounting = simulate_condition(errors, negative, config["master_seed"], repetitions, negative=True)
    frame.to_csv(output / "negative_control_repetitions.csv", index=False, float_format="%.12g", lineterminator="\n")
    summary, comparison = summarize(frame, negative, accounting, errors, negative=True)
    pd.DataFrame(summary).to_csv(output / "negative_control_summary.csv", index=False, float_format="%.12g", lineterminator="\n")
    pd.DataFrame(comparison).to_csv(output / "negative_control_paired.csv", index=False, float_format="%.12g", lineterminator="\n")
    differences = pd.DataFrame(all_comparisons)
    classification = []
    for estimator, group in differences.groupby("estimator"):
        classification.append(dict(estimator=estimator, feasible_conditions=len(group),
                                   mean_improvement=int((group["mean"] < 0).sum()),
                                   mean_worsening=int((group["mean"] > 0).sum()),
                                   mean_equal=int((group["mean"] == 0).sum()),
                                   mc95_improvement=int((group["mc95_high"] < 0).sum()),
                                   mc95_worsening=int((group["mc95_low"] > 0).sum()),
                                   mc95_contains_zero=int(((group["mc95_low"] <= 0) & (group["mc95_high"] >= 0)).sum())))
    pd.DataFrame(classification).to_csv(output / "sensitivity_counts.csv", index=False)
    meta = dict(mode="smoke" if smoke else "full", master_seed=config["master_seed"],
                repetitions=repetitions, config_sha256=hashlib.sha256(config_bytes).hexdigest(),
                candidate_conditions=len(conditions), feasible_conditions=len(all_comparisons)//2,
                infeasible_conditions=len(infeasible), negative_control_repetitions=repetitions,
                numpy_version=np.__version__, pandas_version=pd.__version__)
    (output / "replay_run_metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--config", type=Path, default=Path("config/replay_config.json"))
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.output, args.config, args.smoke), indent=2))


if __name__ == "__main__":
    main()
