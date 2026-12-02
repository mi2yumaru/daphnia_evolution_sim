"""Control experiment: zero-initialized exchange traits, exchange disabled.

40 runs = 2 spatial layouts x 2 seasonal modes x 10 paired seeds.
The reference is the existing "evolvable_zero" condition in the 200-run
main experiment. Only exchange execution is disabled; the encoded exchange
loci can still mutate and drift, and remain available in the saved logs.

Commands (from repository root):
  python src/run_zero_exchange_control.py --list
  python src/run_zero_exchange_control.py --limit 2
  python src/run_zero_exchange_control.py

Results are kept separate from the 200 main-experiment runs.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

try:
    from src.run_main_experiment import (
        ROOT, SPATIAL, SEASONAL, SEEDS, EXPECTED_STEPS, build_config
    )
except ImportError:
    from run_main_experiment import (
        ROOT, SPATIAL, SEASONAL, SEEDS, EXPECTED_STEPS, build_config
    )

EXPERIMENT = "control_zero_no_exchange_40"
CONDITION = "zero_initial_exchange_disabled"


def build_control_config(base: dict, spatial: str, seasonal: bool, seed: int) -> dict:
    """Reuse the exact existing evolvable_zero baseline and disable gene exchange."""
    config = build_config(base, spatial, seasonal, "evolvable_zero", seed)
    config["gene_exchange"]["enabled"] = False
    # These keys are ignored in evolvable mode, but 0 avoids misleading snapshots.
    config["gene_exchange"]["probability"] = 0.0
    config["gene_exchange"]["fraction"] = 0.0
    assert config["gene_exchange"]["mode"] == "evolvable"
    assert config["gene_exchange"]["initial_trait_mode"] == "zero"
    return config


def condition_path(spatial: str, seasonal: bool) -> str:
    return f"{spatial}/{'seasonal' if seasonal else 'constant'}/{CONDITION}"


def complete_run(folder: Path, seed: int) -> bool:
    """Check a completed run, not just that its files were created."""
    log_path = folder / f"seed_{seed}" / "log.csv"
    summary_path = folder / "summary.csv"
    final_year_path = folder / "summary_last_year_across_seeds.csv"
    lineage_path = folder / f"seed_{seed}" / "lineage.csv"
    if not all(p.is_file() for p in (log_path, summary_path, final_year_path, lineage_path)):
        return False
    try:
        with log_path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or "step" not in reader.fieldnames:
                return False
            n, first_step, last_step = 0, None, None
            for row in reader:
                step = int(row["step"])
                if first_step is None:
                    first_step = step
                if step != n:
                    return False
                last_step = step
                n += 1
            if n != EXPECTED_STEPS or first_step != 0 or last_step != EXPECTED_STEPS - 1:
                return False
        summary = pd.read_csv(summary_path)
        if len(summary) != 1 or int(summary.iloc[0]["seed"]) != seed:
            return False
        return str(summary.iloc[0]["last_year_complete"]).lower() in ("true", "1")
    except (OSError, ValueError, KeyError, TypeError, pd.errors.ParserError):
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 40 zero-initialized, no-exchange controls")
    parser.add_argument("--list", action="store_true", help="List without executing")
    parser.add_argument("--limit", type=int, default=None, help="Maximum NEW runs this invocation")
    parser.add_argument("--seeds", nargs="+", type=int, default=list(SEEDS))
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")
    if not args.seeds or len(set(args.seeds)) != len(args.seeds) or any(
        seed not in SEEDS for seed in args.seeds
    ):
        parser.error("Choose unique seeds from 0 through 9")
    cases = [(spatial, seasonal, seed)
             for spatial in SPATIAL for seasonal in SEASONAL for seed in args.seeds]

    if args.list:
        for spatial in SPATIAL:
            for seasonal in SEASONAL:
                print(condition_path(spatial, seasonal))
        print(f"4 conditions x {len(args.seeds)} seeds = {len(cases)} runs")
        return

    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        base = yaml.safe_load(f)
    result_root = ROOT / "results/experiments" / EXPERIMENT

    # Validate ALL previously saved snapshots before launching any job.
    for spatial, seasonal, seed in cases:
        cfg = build_control_config(base, spatial, seasonal, seed)
        folder = result_root / condition_path(spatial, seasonal) / f"seed_{seed}"
        snapshot_path = folder / "config_used.yaml"
        if snapshot_path.exists():
            with snapshot_path.open(encoding="utf-8") as f:
                existing = yaml.safe_load(f)
            if existing != cfg:
                raise RuntimeError(f"Saved config differs: {snapshot_path}")
        elif folder.exists() and any(folder.iterdir()):
            raise RuntimeError(f"Outputs exist without config snapshot: {folder}")

    started, skipped = 0, 0
    for spatial, seasonal, seed in cases:
        cfg = build_control_config(base, spatial, seasonal, seed)
        name = condition_path(spatial, seasonal)
        folder = result_root / name / f"seed_{seed}"
        if complete_run(folder, seed):
            skipped += 1
            print(f"SKIP {name}, seed={seed}", flush=True)
            continue
        if args.limit is not None and started >= args.limit:
            break

        folder.mkdir(parents=True, exist_ok=True)
        for config_file in ("config_used.yaml", "run_config.yaml"):
            with (folder / config_file).open("w", encoding="utf-8") as f:
                yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
        command = [
            sys.executable, str(ROOT / "src/run_experiments.py"),
            "--config", str(folder / "run_config.yaml"),
            "--seeds", str(seed),
            "--experiment-name", f"{EXPERIMENT}/{name}/seed_{seed}",
            "--no-plots",
        ]
        print(f"RUN {name}, seed={seed}", flush=True)
        with (folder / "run_output.txt").open("w", encoding="utf-8") as f:
            completed = subprocess.run(
                command, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, check=False
            )
        if completed.returncode:
            raise RuntimeError(f"Run failed ({name}, seed={seed}): see {folder / 'run_output.txt'}")
        if not complete_run(folder, seed):
            raise RuntimeError(f"Run did not produce a complete 5-year result: {folder}")
        started += 1
    print(f"New runs={started}, skipped completed={skipped}, selected={len(cases)}")


if __name__ == "__main__":
    main()
