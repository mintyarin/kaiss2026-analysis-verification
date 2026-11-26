"""Independently reconcile saved replay ledgers and hash numerical artifacts.

This verifier reads completed outputs; it does not regenerate or tune outcomes.
MC z and variance ratios are diagnostics, not p-values for policy efficacy.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

TOL = 1e-8  # CSVs are stored to 12 significant digits.
Z95 = 1.959963984540054


def require(condition: bool, message: str) -> None:
    if not bool(condition):
        raise AssertionError(message)


def close(actual, expected, message: str) -> None:
    require(np.allclose(actual, expected, atol=TOL, rtol=1e-10, equal_nan=False), message)


def statistics(values) -> dict:
    x = np.asarray(values, dtype=float)
    mean, sd = float(np.mean(x)), float(np.std(x, ddof=1))
    mcse = sd / math.sqrt(len(x))
    return dict(repetitions=len(x), mean=mean, sd=sd, mcse=mcse,
                mc95_low=mean-Z95*mcse, mc95_high=mean+Z95*mcse)


def independent_theory(n: int, total_errors: int, s: int, q: float, h: float) -> dict:
    # Re-derive from X~Hypergeometric rather than import the simulation helper.
    proportion = total_errors/n
    expected_x = s*proportion
    variance_x = s*proportion*(1-proportion)*(n-s)/(n-1)
    cond_variance = (q+h)**2*variance_x
    return dict(mean=total_errors+h*s-(q+h)*expected_x,
                conditional_variance=cond_variance,
                realized_variance=cond_variance+q*(1-q)*expected_x+h*(1-h)*(s-expected_x))


def numeric_hashes(root: Path) -> dict:
    root = root.resolve()
    hashes = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and (path.name.endswith(".csv") or path.name.endswith(".csv.gz")):
            hashes[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(algorithm="SHA-256", scope="All .csv and .csv.gz recursively; includes deterministic gzip bytes",
                files=hashes)


def compare_hashes(reference: dict, current: dict) -> dict:
    old, new = reference["files"], current["files"]
    missing = sorted(set(old)-set(new))
    added = sorted(set(new)-set(old))
    changed = sorted(name for name in set(old)&set(new) if old[name] != new[name])
    return dict(match=not (missing or added or changed), compared_files=len(set(old)&set(new)),
                missing=missing, added=added, changed=changed)


def check_condition(frame: pd.DataFrame, condition: dict, summary: pd.DataFrame,
                    paired: pd.DataFrame, n: int, total_errors: int,
                    repetitions: int) -> list[dict]:
    cid = condition["condition_id"]
    s, k, e = int(condition["S"]), int(condition["k"]), float(condition["e"])
    q, h = float(condition["q"]), float(condition["h"])
    require(len(frame) == repetitions, f"{cid}: repetition count")
    require(np.array_equal(np.sort(frame["repeat"].to_numpy()), np.arange(repetitions)), f"{cid}: duplicate/missing repeat IDs")
    require(frame.notna().all().all(), f"{cid}: missing ledger value")
    audit_count = 57*k
    audit_extra = audit_count*e
    audit_unique = audit_count+min(n-audit_count, math.floor(s-audit_count-audit_extra))
    require(audit_unique+audit_extra <= s, f"{cid}: audit budget")
    diagnostics = []
    theory = independent_theory(n,total_errors,s,q,h)
    for policy in ["rand", "audit"]:
        expected_unique = s if policy == "rand" else audit_unique
        errors = frame[f"{policy}_selected_errors"].to_numpy()
        correct = frame[f"{policy}_selected_correct"].to_numpy()
        rescued = frame[f"{policy}_rescued"].to_numpy()
        harmed = frame[f"{policy}_harmed"].to_numpy()
        for values, name in [(errors,"errors"),(correct,"correct"),(rescued,"rescued"),(harmed,"harmed")]:
            require(np.all(values == values.astype(int)), f"{cid}/{policy}: {name} noninteger")
            require(np.all(values >= 0), f"{cid}/{policy}: negative {name}")
        require(np.all(errors+correct == expected_unique), f"{cid}/{policy}: wrong unique review count")
        require(np.all(errors <= total_errors), f"{cid}/{policy}: too many errors selected")
        require(np.all(correct <= n-total_errors), f"{cid}/{policy}: too many correct selected")
        require(np.all(rescued <= errors), f"{cid}/{policy}: rescue on originally correct response")
        require(np.all(harmed <= correct), f"{cid}/{policy}: harm on originally wrong response")
        close(frame[f"{policy}_realized"], total_errors-rescued+harmed, f"{cid}/{policy}: realized accounting")
        close(frame[f"{policy}_conditional"], total_errors-q*errors+h*correct, f"{cid}/{policy}: conditional expectation")
        for estimator in ["realized", "conditional"]:
            values = frame[f"{policy}_{estimator}"].to_numpy()
            require(np.all((values >= -TOL)&(values <= n+TOL)), f"{cid}/{policy}/{estimator}: outcome bounds")
            rows = summary.loc[(summary["condition_id"] == cid)&(summary["policy"] == policy)&(summary["estimator"] == estimator)]
            require(len(rows) == 1, f"{cid}/{policy}/{estimator}: summary key uniqueness")
            row = rows.iloc[0]
            computed = statistics(values)
            for name, value in computed.items():
                close(row[name],value,f"{cid}/{policy}/{estimator}: summary {name}")
            overhead = 0 if policy == "rand" else audit_extra
            close(row["unique_interventions"],expected_unique,f"{cid}/{policy}: summary reviews")
            close(row["audit_extra_cost"],overhead,f"{cid}/{policy}: summary overhead")
            close(row["used_slots"],expected_unique+overhead,f"{cid}/{policy}: summary used slots")
            close(row["unused_budget"],s-expected_unique-overhead,f"{cid}/{policy}: summary unused")
            if policy == "rand":
                variance = theory[f"{estimator}_variance"]
                empirical_variance = computed["sd"]**2
                theoretical_mcse = math.sqrt(variance/repetitions)
                z = (computed["mean"]-theory["mean"])/theoretical_mcse if variance else 0.
                for name, value in [("theory_mean",theory["mean"]),("theory_variance",variance),
                                    ("empirical_variance",empirical_variance),("theory_mcse",theoretical_mcse),
                                    ("mean_minus_theory_in_mcse",z)]:
                    close(row[name],value,f"{cid}/{estimator}: {name}")
                diagnostics.append(dict(condition_id=cid,estimator=estimator,mean=computed["mean"],
                                        theory_mean=theory["mean"],z_mc=z,
                                        theory_variance=variance,empirical_variance=empirical_variance,
                                        variance_ratio=empirical_variance/variance if variance else 1.))
    for estimator in ["realized", "conditional"]:
        differences = frame[f"audit_{estimator}"]-frame[f"rand_{estimator}"]
        close(frame[f"paired_{estimator}"],differences,f"{cid}/{estimator}: paired ledger")
        rows = paired.loc[(paired["condition_id"] == cid)&(paired["estimator"] == estimator)]
        require(len(rows) == 1,f"{cid}/{estimator}: paired summary key")
        require(rows.iloc[0]["difference"] == "audit_minus_rand",f"{cid}/{estimator}: difference definition")
        for name,value in statistics(differences).items():
            close(rows.iloc[0][name],value,f"{cid}/{estimator}: paired {name}")
    return diagnostics


def verify_replay(results: Path, config_path: Path) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    meta = json.loads((results/"replay_run_metadata.json").read_text(encoding="utf-8"))
    require(meta["mode"] == "full","Verification requires the full experiment, not smoke results")
    require(meta["master_seed"] == config["master_seed"],"Master seed differs")
    require(meta["config_sha256"] == hashlib.sha256(config_path.read_bytes()).hexdigest(),"Configuration hash differs")
    repetitions = int(config["repetitions"])
    require(meta["repetitions"] == repetitions,"Metadata repeat count")
    labels = json.loads((results/"response_audit.json").read_text(encoding="utf-8"))
    n,total_errors = int(labels["responses"]),int(labels["errors"])
    require(n == config["questions"]*config["slots_per_question"],"Question slot geometry")
    conditions = {c["condition_id"]:c for c in config["conditions"] if c["feasible"]}
    invalid = {c["condition_id"]:c for c in config["conditions"] if not c["feasible"]}
    infeasible = pd.read_csv(results/"infeasible_conditions.csv")
    require(set(infeasible["condition_id"]) == set(invalid),"Infeasible condition IDs")
    require((infeasible["audit_total_cost"] > infeasible["S"]).all(),"Infeasible budget reason")
    summary = pd.read_csv(results/"replay_summary.csv")
    paired = pd.read_csv(results/"replay_paired_differences.csv")
    require(len(summary) == len(conditions)*4,"Full summary row count")
    require(len(paired) == len(conditions)*2,"Full paired row count")
    require(set(summary["condition_id"]) == set(conditions),"Summary condition IDs")
    require(set(paired["condition_id"]) == set(conditions),"Paired condition IDs")
    # The writer emits one contiguous condition of R rows; enforce that exact ledger layout.
    seen,diagnostics = set(),[]
    for frame in pd.read_csv(results/"replay_repetitions.csv.gz",chunksize=repetitions):
        require(frame["condition_id"].nunique() == 1,"Mixed condition chunk")
        cid = int(frame["condition_id"].iloc[0])
        require(cid in conditions and cid not in seen,"Unexpected/duplicate condition ledger")
        seen.add(cid)
        diagnostics.extend(check_condition(frame,conditions[cid],summary,paired,n,total_errors,repetitions))
    require(seen == set(conditions),"Missing condition ledger")
    negative = config["negative_control"]
    neg_frame = pd.read_csv(results/"negative_control_repetitions.csv")
    neg_summary = pd.read_csv(results/"negative_control_summary.csv")
    neg_paired = pd.read_csv(results/"negative_control_paired.csv")
    require(set(neg_frame["condition_id"]) == {negative["condition_id"]},"Negative control ID")
    neg_diagnostics = check_condition(neg_frame,negative,neg_summary,neg_paired,n,total_errors,repetitions)
    classification = pd.read_csv(results/"sensitivity_counts.csv")
    for estimator in ["realized","conditional"]:
        group = paired.loc[paired["estimator"] == estimator]
        row = classification.loc[classification["estimator"] == estimator]
        require(len(row) == 1,"Sensitivity count estimator key")
        expected = dict(feasible_conditions=len(group),mean_improvement=int((group["mean"] < 0).sum()),
                        mean_worsening=int((group["mean"] > 0).sum()),mean_equal=int((group["mean"] == 0).sum()),
                        mc95_improvement=int((group["mc95_high"] < 0).sum()),
                        mc95_worsening=int((group["mc95_low"] > 0).sum()),
                        mc95_contains_zero=int(((group["mc95_low"] <= 0)&(group["mc95_high"] >= 0)).sum()))
        for name,value in expected.items():
            close(row.iloc[0][name],value,f"Sensitivity count {estimator}/{name}")
    diagnostics_frame = pd.DataFrame(diagnostics)
    diagnostics_summary = []
    for estimator,part in diagnostics_frame.groupby("estimator"):
        diagnostics_summary.append(dict(estimator=estimator,conditions=len(part),
                                        max_abs_z_mc=float(part["z_mc"].abs().max()),
                                        min_variance_ratio=float(part["variance_ratio"].min()),
                                        max_variance_ratio=float(part["variance_ratio"].max()),
                                        mean_variance_ratio=float(part["variance_ratio"].mean())))
    return dict(status="passed",candidate_conditions=len(config["conditions"]),
                verified_conditions=len(seen),infeasible_conditions=len(invalid),
                verified_main_repetitions=len(seen)*repetitions,
                verified_negative_control_repetitions=len(neg_frame),
                checks=["all saved repetition counts and unique repeat IDs",
                        "selected error/correct counts, realized and conditional accounting",
                        "rescue limited to originally wrong; harm limited to originally correct",
                        "all policy budgets, overhead, unique reviews, unused budget",
                        "all policy means, SD, MCSE, MC95 limits recomputed from repetitions",
                        "paired differences and paired MCSE recomputed from the same repetitions",
                        "independent finite-population random-policy mean and variance",
                        "infeasible IDs, sensitivity classification counts, negative-control ledgers"],
                limitation="Response-ID uniqueness and permutation geometry are asserted inside simulation and boundary tests; aggregate saved ledgers do not contain per-response IDs.",
                mc_diagnostic_scope="Fixed-label Monte Carlo diagnostics, not confidence in service efficacy; no seed changed based on these diagnostics",
                random_theory_diagnostics=diagnostics_summary,
                random_theory_by_condition=diagnostics,
                negative_control_random_theory=neg_diagnostics)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results",type=Path,default=Path("results/replay"))
    parser.add_argument("--config",type=Path,default=Path("config/replay_config.json"))
    parser.add_argument("--output",type=Path,default=Path("results/replay_verification.json"))
    parser.add_argument("--hash-root",type=Path)
    parser.add_argument("--hash-output",type=Path)
    parser.add_argument("--compare-hashes",type=Path)
    parser.add_argument("--hash-only",action="store_true")
    args = parser.parse_args()
    result = {} if args.hash_only else verify_replay(args.results,args.config)
    if args.hash_root:
        hashes = numeric_hashes(args.hash_root)
        result["numerical_hash_files"] = len(hashes["files"])
        if args.hash_output:
            args.hash_output.parent.mkdir(parents=True,exist_ok=True)
            args.hash_output.write_text(json.dumps(hashes,indent=2)+"\n",encoding="utf-8")
        if args.compare_hashes:
            comparison = compare_hashes(json.loads(args.compare_hashes.read_text(encoding="utf-8")),hashes)
            result["hash_comparison"] = comparison
            require(comparison["match"],f"Numerical hashes differ: {comparison}")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ["random_theory_by_condition"]},indent=2))


if __name__ == "__main__":
    main()
