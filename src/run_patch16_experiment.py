"""Run 100 five-year 16-patch trials matched to the main experiment.

2 temporal regimes x 5 exchange conditions x 10 seeds = 100 runs.
The sole configuration changes relative to the corresponding four-patch
main experiment are patch_count, patch_radius and patch_centers.

From the repository root:
    python src/run_patch16_experiment.py --list
    python src/run_patch16_experiment.py --limit 2
    python src/run_patch16_experiment.py

This does not rerun or overwrite the 200 main-experiment trials.
Completed runs are skipped; interrupted runs restart from step zero.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import yaml

try:
    from src.run_main_experiment import (
        ROOT, EXCHANGE, SEASONAL, SEEDS, EXPECTED_STEPS, build_config,
    )
    from src.run_zero_exchange_control import complete_run
except ImportError:
    from run_main_experiment import (
        ROOT, EXCHANGE, SEASONAL, SEEDS, EXPECTED_STEPS, build_config,
    )
    from run_zero_exchange_control import complete_run


EXPERIMENT = "patch16_experiment_100"
GEOMETRY_FIELDS = ("patch_count", "patch_radius", "patch_centers")


def load_bases() -> tuple[dict, dict]:
    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        default_base = yaml.safe_load(f)
    with (ROOT / "configs/patch16.yaml").open(encoding="utf-8") as f:
        patch16_base = yaml.safe_load(f)
    validate_bases(default_base, patch16_base)
    return default_base, patch16_base


def validate_bases(default_base: dict, patch16_base: dict) -> None:
    """Abort if the two base configurations differ beyond intended geometry."""
    if set(default_base) != set(patch16_base):
        raise ValueError("Baseline configs differ in section names")
    for section in default_base:
        if section == "environment":
            continue
        if default_base[section] != patch16_base[section]:
            raise ValueError(f"Unexpected patch16 config difference: {section}")
    a = default_base["environment"]
    b = patch16_base["environment"]
    if set(a) != set(b):
        raise ValueError("Environment keys differ between 4- and 16-patch baselines")
    for key in a:
        if key not in GEOMETRY_FIELDS and a[key] != b[key]:
            raise ValueError(f"Unexpected patch16 environment difference: {key}")
    if (a["patch_count"] != 4 or b["patch_count"] != 16
            or float(a["patch_radius"]) != 7.0
            or float(b["patch_radius"]) != 3.2
            or len(a["patch_centers"]) != 4
            or len(b["patch_centers"]) != 16
            or len({tuple(center) for center in b["patch_centers"]}) != 16):
        raise ValueError("Unexpected patch geometry; inspect both YAML files")


def build_patch16_config(default_base: dict, patch16_base: dict,
                         seasonal: bool, exchange: str, seed: int) -> dict:
    """Reuse main-experiment condition logic, changing only patch geometry."""
    config = build_config(default_base, "patch4", seasonal, exchange, seed)
    for key in GEOMETRY_FIELDS:
        config["environment"][key] = deepcopy(patch16_base["environment"][key])
    if (config["environment"]["mode"] != "patch"
            or config["environment"]["patch_count"] != 16
            or config["simulation"]["duration_mode"] != "years"
            or config["simulation"]["duration_years"] != 5
            or config["organism"]["initial_placement_mode"] != "uniform"
            or not config["organism"]["paired_initialization"]):
        raise ValueError("Unexpected 16-patch trial settings")
    return config


def condition_name(seasonal: bool, exchange: str) -> str:
    return f"patch16/{'seasonal' if seasonal else 'constant'}/{exchange}"


def cases(seeds=SEEDS):
    return [(seasonal, exchange, seed)
            for seasonal in SEASONAL for exchange in EXCHANGE for seed in seeds]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run 16-patch sensitivity experiment: 2 x 5 x 10 = 100 trials"
    )
    parser.add_argument("--list", action="store_true", help="List conditions without running")
    parser.add_argument("--limit", type=int, default=None, help="Max new runs in this invocation")
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")
    if not args.seeds or len(set(args.seeds)) != len(args.seeds) or any(
        seed not in SEEDS for seed in args.seeds
    ):
        parser.error("Choose distinct seeds in the range 0..9")

    all_cases = cases(args.seeds)
    if args.list:
        for seasonal in SEASONAL:
            for exchange in EXCHANGE:
                print(condition_name(seasonal, exchange))
        print(f"10 conditions x {len(args.seeds)} seeds = {len(all_cases)} runs")
        return

    default_base, patch16_base = load_bases()
    output_root = ROOT / "results/experiments" / EXPERIMENT

    # Validate all saved configs up front, before starting any run.
    for seasonal, exchange, seed in all_cases:
        cfg = build_patch16_config(default_base, patch16_base, seasonal, exchange, seed)
        folder = output_root / condition_name(seasonal, exchange) / f"seed_{seed}"
        snapshot = folder / "config_used.yaml"
        if snapshot.exists():
            with snapshot.open(encoding="utf-8") as f:
                previous = yaml.safe_load(f)
            if previous != cfg:
                raise RuntimeError(f"Saved config differs from intended trial: {snapshot}")
        elif folder.exists() and any(folder.iterdir()):
            raise RuntimeError(f"Existing output without config snapshot: {folder}")

    started = 0
    skipped = 0
    for seasonal, exchange, seed in all_cases:
        cfg = build_patch16_config(default_base, patch16_base, seasonal, exchange, seed)
        name = condition_name(seasonal, exchange)
        folder = output_root / name / f"seed_{seed}"
        if complete_run(folder, seed):
            skipped += 1
            print(f"SKIP {name}, seed={seed}", flush=True)
            continue
        if args.limit is not None and started >= args.limit:
            break
        folder.mkdir(parents=True, exist_ok=True)
        for config_filename in ("config_used.yaml", "run_config.yaml"):
            with (folder / config_filename).open("w", encoding="utf-8") as f:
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
            finished = subprocess.run(
                command, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                check=False,
            )
        if finished.returncode != 0:
            raise RuntimeError(
                f"Run failed: {name}, seed={seed}; inspect {folder / 'run_output.txt'}"
            )
        if not complete_run(folder, seed):
            raise RuntimeError(f"Incomplete 5-year result: {folder}")
        started += 1

    print(f"New runs: {started}; skipped completed: {skipped}; selected: {len(all_cases)}")


if __name__ == "__main__":
    main()
