"""Run the complete pinned analysis, retaining actual subprocess evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def stamp():
    return datetime.now(timezone.utc).isoformat()


def run_logged(name, command):
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    start = stamp()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED="0", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print(f"START {name}: {command}", flush=True)
    p = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    end = stamp()
    (logs / f"{name}.stdout.txt").write_text(p.stdout, encoding="utf-8")
    (logs / f"{name}.stderr.txt").write_text(p.stderr, encoding="utf-8")
    record = {"name": name, "command": [str(x) for x in command], "cwd": str(ROOT), "start_utc": start, "end_utc": end, "exit_code": p.returncode}
    (logs / f"{name}.execution.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(p.stdout[-2500:], flush=True)
    if p.stderr:
        print(p.stderr[-2500:], file=sys.stderr, flush=True)
    print(f"END {name}: exit={p.returncode}", flush=True)
    if p.returncode:
        raise SystemExit(p.returncode)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-fetch", action="store_true")
    parser.add_argument("--skip-report", action="store_true")
    parser.add_argument("--stages", nargs="+", choices=["fetch", "regression", "model", "replay", "independent", "verify", "tests", "report"])
    args = parser.parse_args()
    (ROOT / "logs").mkdir(exist_ok=True)
    env = {"python": sys.version, "executable": sys.executable, "platform": platform.platform(), "start_utc": stamp(), "packages": {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}}
    (ROOT / "logs/environment.json").write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
    commands = {
        "fetch": [sys.executable, "scripts/fetch_sources.py", "--output", "data/source"],
        "regression": [sys.executable, "scripts/regression.py", "--source", "data/source", "--output", "results/regression"],
        "model": [sys.executable, "scripts/model.py", "--output", "results/model"],
        "replay": [sys.executable, "scripts/replay.py", "--source", "data/source/main_regressions/gpt_answers_full.csv", "--output", "results/replay", "--config", "config/replay_config.json"],
        "independent": [sys.executable, "scripts/independent_replay_audit.py", "--source", "data/source/main_regressions/gpt_answers_full.csv", "--replay-output", "results/replay", "--config", "config/replay_config.json", "--output", "results/independent"],
        "verify": [sys.executable, "scripts/verify_results.py"],
        "tests": [sys.executable, "-m", "pytest", "-q", "tests"],
        "report": [sys.executable, "scripts/build_report.py"],
    }
    stages = args.stages or list(commands)
    for stage in stages:
        if stage == "fetch" and args.skip_fetch or stage == "report" and args.skip_report:
            continue
        run_logged(stage, commands[stage])
    print("Completed requested stages.", flush=True)


if __name__ == "__main__":
    main()
