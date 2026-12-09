"""Additional food-richness experiment: 400 five-year trials.

Two new resource regeneration levels (mean 0.01 and 0.03) x two
spatial environments x two temporal environments x five gene-exchange
conditions x ten seeds = 400 trials. Existing main_experiment_20
(mean 0.02, 200 trials) is reused as the baseline; it is NEVER rerun.

Example commands (from repository root):
    python src/run_food_richness_400.py --list
    python src/run_food_richness_400.py --levels low high --spatial patch4 --seasons constant seasonal --exchange none --seeds 0
    python src/run_food_richness_400.py

Outputs are isolated under results/experiments/food_richness_400/.
Completed runs are skipped; incomplete runs are restarted from step 0.
"""
from __future__ import annotations

import argparse
import csv
import math
import subprocess
import sys
from pathlib import Path

import yaml

try:
    from src.run_main_experiment import (
        ROOT, EXCHANGE, SEASONAL, SEEDS, SPATIAL, build_config,
    )
    from src.run_zero_exchange_control import complete_run
except ImportError:
    from run_main_experiment import (
        ROOT, EXCHANGE, SEASONAL, SEEDS, SPATIAL, build_config,
    )
    from run_zero_exchange_control import complete_run


EXPERIMENT = "food_richness_400"
SEASONS = ("constant", "seasonal")
LEVELS = ("low", "high")
MEAN_RATES = {"low": 0.01, "high": 0.03}
SCALE_FACTORS = {"low": 0.5, "high": 1.5}
SEASONAL_PATHS = {
    "base": "data/kasumigaura_sta9_food_respawn_365_mean002.csv",
    "low": "data/kasumigaura_sta9_food_respawn_365_mean001.csv",
    "high": "data/kasumigaura_sta9_food_respawn_365_mean003.csv",
}


def seasonal_rows(relative_path: str) -> list[dict[str, str]]:
    """Read 365 days in sequence, retaining the original biomass proxy."""
    with (ROOT / relative_path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != ["day_of_year", "estimated_pzd", "food_respawn_rate"]:
            raise ValueError(f"Unexpected seasonal CSV columns: {relative_path}")
        rows = list(reader)
    if len(rows) != 365 or any(
        int(row["day_of_year"]) != i + 1 for i, row in enumerate(rows)
    ):
        raise ValueError(f"Seasonal CSV must contain days 1..365: {relative_path}")
    for row in rows:
        value = float(row["food_respawn_rate"])
        if not (math.isfinite(value) and 0 <= value <= 1):
            raise ValueError(f"Invalid seasonal food regeneration rate: {relative_path}")
    return rows


def validate_seasonal_curves() -> None:
    """Make sure the two committed CSVs preserve the baseline shape."""
    original = seasonal_rows(SEASONAL_PATHS["base"])
    mean_original = sum(float(row["food_respawn_rate"]) for row in original) / 365
    if not math.isclose(mean_original, 0.02, abs_tol=1e-10, rel_tol=0):
        raise ValueError("Original seasonal curve does not have mean 0.02")

    for level in LEVELS:
        scaled = seasonal_rows(SEASONAL_PATHS[level])
        factor = SCALE_FACTORS[level]
        for base_row, row in zip(original, scaled):
            if base_row["day_of_year"] != row["day_of_year"]:
                raise ValueError("Seasonal day mismatch")
            if base_row["estimated_pzd"] != row["estimated_pzd"]:
                raise ValueError("Seasonal biomass proxy differs from baseline")
            expected = float(base_row["food_respawn_rate"]) * factor
            if not math.isclose(
                float(row["food_respawn_rate"]), expected,
                abs_tol=1e-12, rel_tol=0,
            ):
                raise ValueError(f"Seasonal scaling mismatch: {level}")
        mean = sum(float(row["food_respawn_rate"]) for row in scaled) / 365
        if not math.isclose(mean, MEAN_RATES[level], abs_tol=1e-10, rel_tol=0):
            raise ValueError(f"Wrong seasonal mean for {level}: {mean}")


def build_richness_config(
    base: dict, level: str, spatial: str, seasonal: bool, exchange: str, seed: int
) -> dict:
    """Reuse every main-experiment parameter except food regeneration rate."""
    if level not in LEVELS:
        raise ValueError(f"Unknown food-richness level: {level}")
    if not isinstance(seasonal, bool) or seasonal not in SEASONAL:
        raise ValueError("seasonal must be bool")
    config = build_config(base, spatial, seasonal, exchange, seed)
    config["environment"]["food_respawn_rate"] = MEAN_RATES[level]
    if seasonal:
        config["seasonal_food"]["csv_path"] = SEASONAL_PATHS[level]

    if (
        config["simulation"]["duration_years"] != 5
        or config["simulation"]["steps_per_day"] != 10
        or config["simulation"]["days_per_year"] != 365
        or config["organism"]["paired_initialization"] is not True
        or config["organism"]["initial_placement_mode"] != "uniform"
        or config["environment"]["initial_food_count"] != 500
        or config["environment"]["food_energy"] != 5
        or config["organism"]["living_cost"] != 0.15
        or config["organism"]["move_cost"] != 1.0
        or config["organism"]["reproduction_threshold"] != 15
        or config["organism"]["reproduction_cost"] != 10
        or config["organism"]["offspring_energy"] != 5
    ):
        raise ValueError("Base config differs from calibrated main-experiment settings")
    return config


def condition_name(level: str, spatial: str, seasonal: bool, exchange: str) -> str:
    return f"{level}/{spatial}/{'seasonal' if seasonal else 'constant'}/{exchange}"


def cases(
    levels=LEVELS,
    spatial_modes=SPATIAL,
    seasons=SEASONS,
    exchanges=EXCHANGE,
    seeds=SEEDS,
):
    return [
        (level, spatial, season == "seasonal", exchange, seed)
        for level in levels
        for spatial in spatial_modes
        for season in seasons
        for exchange in exchanges
        for seed in seeds
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="400 food-richness runs (means 0.01 / 0.03), 5 years each"
    )
    parser.add_argument("--list", action="store_true", help="List selected conditions without running")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of NEW runs")
    parser.add_argument("--levels", nargs="+", choices=LEVELS, default=list(LEVELS))
    parser.add_argument("--spatial", nargs="+", choices=SPATIAL, default=list(SPATIAL))
    parser.add_argument("--seasons", nargs="+", choices=SEASONS, default=list(SEASONS))
    parser.add_argument("--exchange", nargs="+", choices=EXCHANGE, default=list(EXCHANGE))
    parser.add_argument("--seeds", nargs="+", type=int, default=list(SEEDS))
    args = parser.parse_args()

    for field in ("levels", "spatial", "seasons", "exchange", "seeds"):
        selected = getattr(args, field)
        if not selected or len(selected) != len(set(selected)):
            parser.error(f"--{field}: provide at least one non-repeated value")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")
    if any(seed not in SEEDS for seed in args.seeds):
        parser.error("--seeds must be unique integers in 0..9")

    selected = cases(args.levels, args.spatial, args.seasons, args.exchange, args.seeds)
    if args.list:
        for level in args.levels:
            for spatial in args.spatial:
                for season in args.seasons:
                    for exchange in args.exchange:
                        print(condition_name(level, spatial, season == "seasonal", exchange))
        print(
            f"{len(args.levels) * len(args.spatial) * len(args.seasons) * len(args.exchange)} "
            f"conditions x {len(args.seeds)} seeds = {len(selected)} runs"
        )
        return

    # Read-only verification; no results are touched until everything is checked.
    validate_seasonal_curves()
    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        base = yaml.safe_load(f)
    output_root = ROOT / "results" / "experiments" / EXPERIMENT

    # Fail before running if even one existing snapshot is incompatible.
    for level, spatial, seasonal, exchange, seed in selected:
        config = build_richness_config(base, level, spatial, seasonal, exchange, seed)
        folder = output_root / condition_name(level, spatial, seasonal, exchange) / f"seed_{seed}"
        snapshot = folder / "config_used.yaml"
        if snapshot.exists():
            with snapshot.open(encoding="utf-8") as f:
                old = yaml.safe_load(f)
            if old != config:
                raise RuntimeError(f"Saved config mismatch: {snapshot}")
        elif folder.exists() and any(folder.iterdir()):
            raise RuntimeError(f"Output exists without config snapshot: {folder}")

    started = skipped = 0
    for level, spatial, seasonal, exchange, seed in selected:
        config = build_richness_config(base, level, spatial, seasonal, exchange, seed)
        name = condition_name(level, spatial, seasonal, exchange)
        folder = output_root / name / f"seed_{seed}"

        if complete_run(folder, seed):
            skipped += 1
            print(f"SKIP {name} seed={seed}", flush=True)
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
        print(f"RUN {name} seed={seed}", flush=True)
        with (folder / "run_output.txt").open("w", encoding="utf-8") as f:
            process = subprocess.run(
                command, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, check=False
            )
        if process.returncode != 0:
            raise RuntimeError(
                f"Run failed for {name} seed={seed}; see {folder / 'run_output.txt'}"
            )
        if not complete_run(folder, seed):
            raise RuntimeError(f"Missing or incomplete 5-year outputs: {folder}")
        started += 1

    print(f"New runs: {started}; skipped completed: {skipped}; total selected: {len(selected)}")


if __name__ == "__main__":
    main()
