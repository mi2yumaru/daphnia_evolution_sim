"""Run 300 paired founder-position sensitivity trials against patch4 uniform.

3 extra placements (inside/near/far) x 2 seasonal regimes x 5 exchange
conditions x 10 seeds = 300 runs; use the existing 100 patch4/uniform
main-experiment trials as the baseline.

From repository root:
    python src/run_initial_placement_300.py --list
    python src/run_initial_placement_300.py --limit 2
    python src/run_initial_placement_300.py
    python src/run_initial_placement_300.py --placements inside

Outputs are separate. Completed runs are skipped; interrupted runs
restart from step 0. No plots are generated during runs.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

try:
    from src.run_main_experiment import (
        ROOT, SEASONAL, EXCHANGE, SEEDS, build_config,
    )
    from src.run_zero_exchange_control import complete_run
except ImportError:
    from run_main_experiment import (
        ROOT, SEASONAL, EXCHANGE, SEEDS, build_config,
    )
    from run_zero_exchange_control import complete_run


EXPERIMENT = "initial_placement_300"
PLACEMENTS = ("inside", "near", "far")


def build_placement_config(
    base: dict, placement: str, seasonal: bool, exchange: str, seed: int
) -> dict:
    """Change only initial placement relative to the patch4 main experiment."""
    if placement not in PLACEMENTS:
        raise ValueError(f"Unsupported initial placement: {placement}")
    config = build_config(base, "patch4", seasonal, exchange, seed)
    config["organism"]["initial_placement_mode"] = placement
    if (
        config["environment"]["mode"] != "patch"
        or config["environment"]["patch_count"] != 4
        or config["environment"]["periodic_boundary"] is not True
        or config["organism"]["paired_initialization"] is not True
        or config["organism"]["initial_placement_distance_mode"] != "relative"
        or config["simulation"]["duration_mode"] != "years"
        or config["simulation"]["duration_years"] != 5
    ):
        raise ValueError("Controlled placement requires the calibrated 4-patch baseline")
    return config


def condition_path(placement: str, seasonal: bool, exchange: str) -> str:
    return f"patch4/{placement}/{'seasonal' if seasonal else 'constant'}/{exchange}"


def cases(placements=PLACEMENTS, seeds=SEEDS):
    return [
        (placement, seasonal, exchange, seed)
        for placement in placements
        for seasonal in SEASONAL
        for exchange in EXCHANGE
        for seed in seeds
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Paired 4-patch initial-position experiment: 3 x 2 x 5 x 10 = 300 trials"
    )
    parser.add_argument("--list", action="store_true", help="Display conditions without running")
    parser.add_argument("--limit", type=int, default=None, help="Max NEW trials per invocation")
    parser.add_argument(
        "--placements", nargs="+", choices=PLACEMENTS, default=list(PLACEMENTS),
        help="Subset of the three new initial placements"
    )
    parser.add_argument("--seeds", nargs="+", type=int, default=list(SEEDS))
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if len(set(args.placements)) != len(args.placements):
        parser.error("Repeated placements are not allowed")
    if not args.seeds or len(set(args.seeds)) != len(args.seeds) or any(
        seed not in SEEDS for seed in args.seeds
    ):
        parser.error("Seeds must be unique integers in 0..9")

    chosen = cases(args.placements, args.seeds)
    if args.list:
        for placement in args.placements:
            for seasonal in SEASONAL:
                for exchange in EXCHANGE:
                    print(condition_path(placement, seasonal, exchange))
        print(
            f"{len(args.placements)} placements x 2 seasons x 5 exchange modes "
            f"x {len(args.seeds)} seeds = {len(chosen)} trials"
        )
        return

    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        base = yaml.safe_load(f)
    root = ROOT / "results" / "experiments" / EXPERIMENT

    # Check every selected prior snapshot before creating any new output.
    for placement, seasonal, exchange, seed in chosen:
        config = build_placement_config(base, placement, seasonal, exchange, seed)
        folder = root / condition_path(placement, seasonal, exchange) / f"seed_{seed}"
        snapshot = folder / "config_used.yaml"
        if snapshot.exists():
            with snapshot.open(encoding="utf-8") as f:
                previous = yaml.safe_load(f)
            if previous != config:
                raise RuntimeError(f"Previous config differs: {snapshot}")
        elif folder.exists() and any(folder.iterdir()):
            raise RuntimeError(f"Output directory lacks config_used.yaml: {folder}")

    started, skipped = 0, 0
    for placement, seasonal, exchange, seed in chosen:
        config = build_placement_config(base, placement, seasonal, exchange, seed)
        name = condition_path(placement, seasonal, exchange)
        folder = root / name / f"seed_{seed}"
        if complete_run(folder, seed):
            skipped += 1
            print(f"SKIP {name}, seed={seed}", flush=True)
            continue
        if args.limit is not None and started >= args.limit:
            break

        folder.mkdir(parents=True, exist_ok=True)
        for filename in ("config_used.yaml", "run_config.yaml"):
            with (folder / filename).open("w", encoding="utf-8") as f:
                yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)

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
                command, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, check=False,
            )
        if finished.returncode != 0:
            raise RuntimeError(
                f"Experiment failed ({name}, seed={seed}); see {folder / 'run_output.txt'}"
            )
        if not complete_run(folder, seed):
            raise RuntimeError(f"Missing or incomplete five-year output: {folder}")
        started += 1

    print(f"New runs: {started}; skipped complete: {skipped}; selected: {len(chosen)}")


if __name__ == "__main__":
    main()
