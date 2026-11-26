"""Exact one-audit expectation and independent comparison with replay outputs.

The moment-DP idea was reviewed in the preserved earlier NEW99 artifact
outputs/2026-11-25_KAISS_reproduction_v01/package/tests/test_independent_audit.py.
This implementation is newly written with Fraction arithmetic and derives the
expectation for the current question-exhaustion tie policy. Equal remaining
question sizes make its first moment equal to response-pool tie breaking;
the two policies need not have equal variances or equal realized outcomes.
No manuscript simulation means are used as targets or inputs.
"""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path


def exact_one_audit(counts: list[int], per_question: int, reviews: int) -> dict:
    """Exact E[selected errors], integrating random audits and random ties.

    A_j is the true audited-error indicator; H=sum(A_j). DP carries P(H)
    and M(H)=E[sum_j A_j(E_j-1) * 1(sum A=H)]. Given H, the high-priority
    pool has (m-1)H equal-sized slots. Random question ordering plus random
    within-question order gives every slot the same marginal inclusion rate.
    Therefore the expected selection is linear in H and the high-pool moment.
    """
    questions = len(counts)
    if not questions or per_question < 2:
        raise ValueError("Need at least one question and two responses per question")
    if any(not isinstance(k, int) or not 0 <= k <= per_question for k in counts):
        raise ValueError("Invalid question error count")
    if not questions <= reviews <= questions * per_question:
        raise ValueError("Review count must fund audits and not exceed population")
    mass = [Fraction(1)]
    high_moment = [Fraction(0)]
    for error_count in counts:
        chance = Fraction(error_count, per_question)
        next_mass = [Fraction(0)] * (len(mass) + 1)
        next_moment = [Fraction(0)] * (len(mass) + 1)
        for audit_errors in range(len(mass)):
            next_mass[audit_errors] += (1 - chance) * mass[audit_errors]
            next_moment[audit_errors] += (1 - chance) * high_moment[audit_errors]
            next_mass[audit_errors + 1] += chance * mass[audit_errors]
            next_moment[audit_errors + 1] += chance * (
                high_moment[audit_errors] + (error_count - 1) * mass[audit_errors])
        mass, high_moment = next_mass, next_moment
    if sum(mass) != 1:
        raise AssertionError("DP probability does not sum to one")
    total_errors = sum(counts)
    expected_audit_errors = sum(Fraction(h) * prob for h, prob in enumerate(mass))
    expected_selected = expected_audit_errors
    additional = reviews - questions
    remaining = per_question - 1
    for h, prob in enumerate(mass):
        high_size = remaining * h
        high_take = min(additional, high_size)
        low_take = additional - high_take
        if high_size:
            expected_selected += Fraction(high_take, high_size) * high_moment[h]
        low_size = remaining * (questions - h)
        if low_take:
            if low_size == 0:
                raise AssertionError("Impossible low-pool allocation")
            low_moment = (total_errors - h) * prob - high_moment[h]
            expected_selected += Fraction(low_take, low_size) * low_moment
    return {"expected_selected_errors": expected_selected,
            "expected_audit_errors": expected_audit_errors,
            "probability_mass_total": sum(mass), "dp_states": len(mass)}


def brute_force_question_exhaustion(counts: list[int], per_question: int,
                                    reviews: int) -> Fraction:
    """Enumerate audits, tied question orders and within-question orders.

    Restricted to tiny fixtures: no random-number generator or simulation.
    """
    questions = len(counts)
    truth = [[int(i < e) for i in range(per_question)] for e in counts]
    audit_means = []
    for audits in itertools.product(range(per_question), repeat=questions):
        high = [j for j in range(questions) if truth[j][audits[j]]]
        low = [j for j in range(questions) if not truth[j][audits[j]]]
        remaining_orders = [list(itertools.permutations(
            [slot for slot in range(per_question) if slot != audits[j]]))
            for j in range(questions)]
        selected_audit_errors = sum(truth[j][audits[j]] for j in range(questions))
        outcomes = []
        for high_order in itertools.permutations(high):
            for low_order in itertools.permutations(low):
                question_order = high_order + low_order
                for response_orders in itertools.product(*remaining_orders):
                    sequence = [(j, slot) for j in question_order for slot in response_orders[j]]
                    additional = sequence[:reviews - questions]
                    outcomes.append(selected_audit_errors + sum(truth[j][slot] for j, slot in additional))
        audit_means.append(Fraction(sum(outcomes), len(outcomes)))
    return sum(audit_means) / len(audit_means)


def load_counts(source: Path) -> list[int]:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    counts = []
    problems = set()
    for row in rows:
        if row["problem"] in problems:
            raise ValueError("Duplicate question")
        problems.add(row["problem"])
        labels = [row[f"g{i}"] for i in range(10)]
        if not set(labels) <= {"correct", "logical", "arithmetic"}:
            raise ValueError("Unknown correctness label")
        counts.append(sum(label != "correct" for label in labels))
    if len(counts) != 57:
        raise ValueError("Expected 57 questions")
    return counts


def run(source: Path, replay_output: Path, config_path: Path, output: Path) -> dict:
    import pandas as pd
    counts = load_counts(source)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    baselines = [c for c in config["conditions"]
                 if c["k"] == 1 and c["q"] == .8 and c["h"] == .1
                 and c["mislabel"] == 0 and c["e"] in (0, 1)]
    if len(baselines) != 4:
        raise ValueError("Expected four prespecified one-audit baseline conditions")
    summaries = pd.read_csv(replay_output / "replay_summary.csv")
    wanted = {c["condition_id"] for c in baselines}
    chunks = []
    columns = ["condition_id", "audit_selected_errors", "rand_selected_errors"]
    for chunk in pd.read_csv(replay_output / "replay_repetitions.csv.gz", usecols=columns,
                             chunksize=100000):
        selected = chunk[chunk.condition_id.isin(wanted)]
        if not selected.empty:
            chunks.append(selected)
    reps = pd.concat(chunks, ignore_index=True)
    rows = []
    q, h = Fraction(4, 5), Fraction(1, 10)
    total_errors, n = sum(counts), 10 * len(counts)
    for condition in baselines:
        cid, s, e = condition["condition_id"], int(condition["S"]), condition["e"]
        reviews = math.floor(s - len(counts) * e)
        exact = exact_one_audit(counts, 10, reviews)
        for policy in ("audit", "rand"):
            expected_selected = (exact["expected_selected_errors"] if policy == "audit"
                                 else Fraction(s * total_errors, n))
            policy_reviews = reviews if policy == "audit" else s
            expected_residual = total_errors - q * expected_selected + h * (policy_reviews - expected_selected)
            values = reps.loc[reps.condition_id == cid, f"{policy}_selected_errors"]
            selected_mcse = float(values.std(ddof=1) / math.sqrt(len(values)))
            selected_mean = float(values.mean())
            for estimator in ("realized", "conditional"):
                group = summaries[(summaries.condition_id == cid) & (summaries.policy == policy)
                                  & (summaries.estimator == estimator)]
                if len(group) != 1:
                    raise ValueError("Missing or duplicated baseline summary")
                empirical = group.iloc[0]
                mcse = float(empirical.mcse)
                deviation = float(empirical["mean"]) - float(expected_residual)
                rows.append({"condition_id": cid, "S": s, "e": e, "k": 1,
                             "q": .8, "h": .1, "mislabel": 0, "policy": policy,
                             "estimator": estimator, "reviews": policy_reviews,
                             "exact_selected_errors_fraction": str(expected_selected),
                             "exact_selected_errors_mean": float(expected_selected),
                             "empirical_selected_errors_mean": selected_mean,
                             "selected_errors_mcse": selected_mcse,
                             "selected_error_deviation_in_mcse":
                                 (selected_mean - float(expected_selected)) / selected_mcse if selected_mcse else 0.,
                             "exact_residual_fraction": str(expected_residual),
                             "exact_residual_mean": float(expected_residual),
                             "empirical_residual_mean": float(empirical["mean"]),
                             "residual_mcse": mcse, "deviation": deviation,
                             "residual_deviation_in_mcse": deviation / mcse if mcse else 0.,
                             "repetitions": int(empirical.repetitions),
                             "dp_probability_mass_exact": str(exact["probability_mass_total"])})
    output.mkdir(parents=True, exist_ok=True)
    result = pd.DataFrame(rows)
    result.to_csv(output / "baseline_exact_expectations.csv", index=False, float_format="%.12g")
    metadata = {"method": "Fraction DP probability and unnormalised high-pool first moment",
                "scope": "S120/300 k1 e0/1 q.8 h.1 mislabel0 only",
                "source_errors": total_errors, "source_responses": n,
                "baseline_conditions": len(baselines), "comparisons": len(rows),
                "cross_policy_tie_mean_equivalence": True,
                "cross_policy_tie_variance_equivalence_claimed": False,
                "adaptation_note": "Moment-DP idea reviewed from preserved 20261125 independent audit; newly written Fraction implementation and question-exhaustion enumeration",
                "max_abs_residual_deviation_in_mcse": float(result.residual_deviation_in_mcse.abs().max())}
    (output / "independent_audit_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--replay-output", type=Path, default=Path("results/replay"))
    parser.add_argument("--config", type=Path, default=Path("config/replay_config.json"))
    parser.add_argument("--output", type=Path, default=Path("results/independent"))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.replay_output, args.config, args.output), indent=2))
