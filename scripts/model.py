"""Independently verify the manuscript's fixed-rate correction-capacity model.

This is a mathematical calculation, not a fitted statistical or causal model.
All rates and the crossover are also calculated with exact rational arithmetic.
"""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path


def residual_rate(p: float, d: float, f: float, c: float,
                  q: float, h: float) -> float:
    """Expected residual-error fraction with one intervention per reviewed alert."""
    values = {"p": p, "d": d, "f": f, "q": q, "h": h}
    for name, value in values.items():
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{name} must be finite and in [0,1]")
    if not math.isfinite(c) or c < 0:
        raise ValueError("c must be finite and nonnegative")
    a = p * d + (1 - p) * f
    m = 1.0 if a == 0 else min(1.0, c / a)
    return p - m * q * p * d + m * h * (1 - p) * f


def constrained_residual(p: float, d: float, f: float, c: float,
                         q: float, h: float) -> float:
    """Equivalent precision formula, valid only for a>0 and 0<=c<=a."""
    # Calling the full function validates the probability domain.
    residual_rate(p, d, f, c, q, h)
    a = p * d + (1 - p) * f
    if a <= 0 or c > a + 1e-14:
        raise ValueError("Precision formula requires a>0 and c<=a")
    precision = p * d / a
    return p - c * ((q + h) * precision - h)


def exact_policy_values() -> dict:
    """Use rational inputs to establish the positive crossover independently."""
    p, q, h = Fraction(1, 10), Fraction(4, 5), Fraction(1, 10)
    policies = {}
    for label, d, f in [("A", Fraction(3, 5), Fraction(1, 50)),
                        ("B", Fraction(9, 10), Fraction(3, 20))]:
        a = p * d + (1 - p) * f
        precision = p * d / a
        gain = q * p * d - h * (1 - p) * f
        slope_gain = gain / a
        policies[label] = {"d": d, "f": f, "a": a,
                           "precision": precision, "slope_gain": slope_gain,
                           "full_review_gain": gain, "plateau": p - gain}
    # In the mixed regime A has exhausted its alerts, while B is still constrained.
    cross = policies["A"]["full_review_gain"] / policies["B"]["slope_gain"]
    if not policies["A"]["a"] < cross < policies["B"]["a"]:
        raise AssertionError("Calculated crossover is not in the mixed regime")
    return {"p": p, "q": q, "h": h, "policies": policies,
            "positive_crossover": cross, "crossover_L": policies["A"]["plateau"]}


def finite_population_check() -> dict:
    """Enumerate every reviewed subset of fixed alerts in a small population.

    N=8, three initial errors, two error-alerts and two correct-alerts. Outcomes
    are evaluated conditionally on review selection, so there is no MC noise.
    """
    errors_among_alerts = [1, 1, 0, 0]
    checks = []
    for budget in (0, 1, 2, 3, 4, 6):
        reviewed = min(budget, 4)
        outcomes = []
        for chosen in itertools.combinations(range(4), reviewed):
            e = sum(errors_among_alerts[j] for j in chosen)
            outcomes.append((3 - .8 * e + .1 * (reviewed - e)) / 8)
        enumerated = sum(outcomes) / len(outcomes)
        formula = residual_rate(3 / 8, 2 / 3, 2 / 5, budget / 8, .8, .1)
        if not math.isclose(enumerated, formula, abs_tol=1e-14):
            raise AssertionError("Finite-population enumeration disagrees")
        checks.append({"budget": budget, "subsets": len(outcomes),
                       "enumerated": enumerated, "formula": formula})
    return {"population_size": 8, "initial_errors": 3, "alerts": 4,
            "checks": checks}


def boundary_checks() -> dict:
    checked = 0
    precision_checked = 0
    for p, d, f, q, h in itertools.product((0., .37, 1.), repeat=5):
        a = p * d + (1 - p) * f
        for c in (0., .01, .2, .5, 1., 2.):
            value = residual_rate(p, d, f, c, q, h)
            assert -1e-14 <= value <= 1 + 1e-14
            if a == 0 or c == 0 or q == h == 0:
                assert math.isclose(value, p, abs_tol=1e-14)
            if c >= a:
                full = p - q * p * d + h * (1 - p) * f
                assert math.isclose(value, full, abs_tol=1e-14)
            if a > 0 and c <= a:
                precision = constrained_residual(p, d, f, c, q, h)
                assert math.isclose(value, precision, abs_tol=1e-14)
                precision_checked += 1
            checked += 1
    return {"probability_capacity_cases": checked,
            "precision_equivalence_cases": precision_checked,
            "finite_population": finite_population_check()}


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(output: Path, figures: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    exact = exact_policy_values()
    crossover = float(exact["positive_crossover"])
    p, q, h = (float(exact[k]) for k in ("p", "q", "h"))
    curve = []
    key_values = []
    capacities = sorted(set([j / 1000 for j in range(301)] + [crossover]))
    keys = {0., .078, .12, .177, crossover, .178, .225, .3}
    policy_rows = []
    for label, params in exact["policies"].items():
        d, f, a = (float(params[k]) for k in ("d", "f", "a"))
        policy_rows.append({"policy": label, **{k: float(v) for k, v in params.items()}})
        for c in capacities:
            L = residual_rate(p, d, f, c, q, h)
            row = {"policy": label, "capacity_fraction": c,
                   "slots_per_1000": c * 1000, "alert_rate": a,
                   "precision": float(params["precision"]),
                   "reviewed_alert_fraction": min(1., c / a),
                   "capacity_constrained": c < a,
                   "residual_rate": L, "residual_per_1000": L * 1000}
            curve.append(row)
            if c in keys:
                key_values.append(row)
    write_csv(output / "model_capacity_curve.csv", curve)
    write_csv(output / "model_key_values.csv", key_values)
    write_csv(output / "model_policy_parameters.csv", policy_rows)
    checks = boundary_checks()
    summary = {"scope": "Mathematical verification, fixed hypothetical parameters",
               "p": p, "q": q, "h": h,
               "positive_crossover_fraction_exact": str(exact["positive_crossover"]),
               "positive_crossover_capacity": crossover,
               "positive_crossover_slots_per_1000": crossover * 1000,
               "positive_crossover_residual_rate": float(exact["crossover_L"]),
               "first_integer_slot_B_better_per_1000": math.floor(crossover * 1000) + 1,
               "crossover_regime": "A unconstrained; B capacity-constrained",
               "zero_capacity_is_also_equality": True,
               "checks": checks}
    (output / "model_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9.2, 5.4), constrained_layout=True)
    ax.axvspan(0, 78, color="#dcecf8", alpha=.55)
    ax.axvspan(78, 225, color="#fff0c9", alpha=.6)
    ax.axvspan(225, 300, color="#e2efdf", alpha=.6)
    for label, color in [("A", "#1965a8"), ("B", "#b84a18")]:
        points = [r for r in curve if r["policy"] == label]
        ax.plot([r["slots_per_1000"] for r in points],
                [r["residual_per_1000"] for r in points],
                label=f"Policy {label}", color=color, linewidth=2.4)
    for value in (78, 225):
        ax.axvline(value, color="#777777", linestyle=":", linewidth=1)
    ax.axvline(crossover * 1000, color="#333333", linestyle="--", linewidth=1.2)
    ax.scatter([crossover * 1000], [float(exact["crossover_L"]) * 1000],
               color="#222222", s=35, zorder=5)
    ax.annotate(f"Crossover: {crossover * 1000:.3f} slots\nA unconstrained; B constrained",
                xy=(crossover * 1000, float(exact["crossover_L"]) * 1000),
                xytext=(105, 78), arrowprops={"arrowstyle": "->", "color": "#333333"},
                fontsize=10)
    ax.text(39, 103, "Both constrained", ha="center", fontsize=9)
    ax.text(151.5, 103, "Mixed regime", ha="center", fontsize=9)
    ax.text(262.5, 103, "Both unconstrained", ha="center", fontsize=9)
    ax.set(xlim=(0, 300), ylim=(35, 108),
           xlabel="Review slots per 1,000 responses",
           ylabel="Expected residual error equivalents per 1,000 responses",
           title="Capacity changes policy ranking only after A exhausts its alerts")
    ax.grid(axis="y", alpha=.2)
    ax.legend(loc="lower left", frameon=False)
    fig.savefig(figures / "model_policy_crossover.png", dpi=180)
    fig.savefig(figures / "model_policy_crossover.svg")
    fig.savefig(figures / "model_policy_crossover.pdf")
    plt.close(fig)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/model"))
    parser.add_argument("--figures", type=Path, default=Path("figures"))
    args = parser.parse_args()
    result = run(args.output, args.figures)
    print(json.dumps(result, ensure_ascii=False, indent=2))
