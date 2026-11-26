"""Write the prospective 324-cell design, without reading outcome data."""
from __future__ import annotations
import argparse
import csv
import itertools
import json
from pathlib import Path


def make_config() -> dict:
    conditions = []
    for i, (s, k, q, h, e, noise) in enumerate(itertools.product(
        [120, 300], [1, 2], [.5, .8, 1.], [0., .1, .2], [0., .5, 1.], [0., .1, .2]
    )):
        cost = 57 * k * (1 + e)
        conditions.append(dict(condition_id=i, S=s, k=k, q=q, h=h, e=e,
                               mislabel=noise, audit_total_cost=cost, feasible=cost <= s))
    return dict(design="New 324-cell experiment; not a reproduction of the original 99 conditions",
                master_seed=20261127, repetitions=3000, questions=57, slots_per_question=10,
                rng="numpy PCG64 SeedSequence([master_seed, condition_id]); independent component streams",
                negative_control=dict(condition_id=10000, S=120, k=1, q=.8, h=.1, e=0., mislabel=0.),
                conditions=conditions)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("config"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    config = make_config()
    (args.output / "replay_config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    with (args.output / "conditions.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(config["conditions"][0]))
        writer.writeheader()
        writer.writerows(config["conditions"])
    print(f"Saved {len(config['conditions'])} candidate conditions without reading data")


if __name__ == "__main__":
    main()
