"""Read existing daily logs and export Section 6.4 data without editing them."""
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
INPUT_DIR = ROOT / "results" / "thesis_analysis"
OUTPUT = DATA_ROOT / "section6_4_daily_by_seed.csv.gz"
MAIN = "main_experiment_20"
CONTROL = "control_zero_no_exchange_40"
SPATIAL = ("random", "patch4")
SEASONS = ("constant", "seasonal")
EXCHANGES = ("none", "fixed_100_50", "fixed_50_25", "evolvable_zero", "evolvable_random")
ZERO_DISABLED = "zero_initial_exchange_disabled"
SEEDS = set(range(10))
DAYS = 1825
STEPS_PER_DAY = 10
EXPECTED_CONDITIONS = 24
EXPECTED_TRIALS = 240
EXPECTED_ROWS = EXPECTED_TRIALS * DAYS

COLUMNS = [
    # Time and trial identity
    "seed", "period", "start_step", "end_step", "period_steps",
    # Encoded exchange traits (not the fixed parameters used in reproduction)
    "average_gene_exchange_probability", "std_gene_exchange_probability",
    "average_gene_exchange_fraction", "std_gene_exchange_fraction",
    # Generation and population
    "average_generation", "std_generation", "max_generation",
    "population_size", "population_end", "population_min", "alive_steps",
    "average_age", "birth_count", "death_count",
    # Resource environment
    "food_respawn_rate", "food_count", "food_respawn_count", "food_consumed_count",
    # Exchange realization, for supplementary comparisons with Section 6.3
    "gene_exchange_eligible_count", "gene_exchange_event_count",
    "gene_exchange_effective_count", "gene_exchange_selected_loci_count",
    "gene_exchange_changed_bit_count",
]
KEYS = ["group", "spatial", "season", "exchange", "seed"]
TRAIT_COLS = COLUMNS[5:9]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_condition(group, spatial, season, exchange):
    path = INPUT_DIR / group / "daily_by_seed" / spatial / season / exchange / "daily_by_seed.csv.gz"
    if not path.is_file():
        raise FileNotFoundError(f"Missing daily data: {path}")
    header = pd.read_csv(path, nrows=0).columns
    missing = sorted(set(COLUMNS) - set(header))
    require(not missing, f"Missing columns in {path}: {missing}")
    d = pd.read_csv(path, usecols=COLUMNS)[COLUMNS].copy()
    require(len(d) == len(SEEDS) * DAYS, f"Unexpected row count: {path}")
    require(set(d.seed) == SEEDS, f"Unexpected seeds: {path}")
    require(set(d.period) == set(range(DAYS)), f"Unexpected periods: {path}")
    require(not d.duplicated(["seed", "period"]).any(), f"Duplicate trial-days: {path}")
    require(d.groupby("seed").size().eq(DAYS).all(), f"Incomplete trials: {path}")
    require(d.start_step.eq(d.period * STEPS_PER_DAY).all(), f"Invalid start_step: {path}")
    require(d.end_step.eq(d.start_step + STEPS_PER_DAY - 1).all(), f"Invalid end_step: {path}")
    require(d.period_steps.eq(STEPS_PER_DAY).all(), f"Invalid period_steps: {path}")
    require(d.alive_steps.between(0, STEPS_PER_DAY).all(), f"Invalid alive_steps: {path}")
    # Preserve undefined state metrics on extinct days. Never replace NaN by zero.
    for col in TRAIT_COLS:
        v = d.loc[d.alive_steps > 0, col]
        upper = 0.5 if "fraction" in col else 1.0
        require(np.isfinite(v).all() and v.between(0, upper + 1e-9).all(),
                f"Invalid living-population trait values in {col}: {path}")
    b, c, x, y = (d[col] for col in ["birth_count", "gene_exchange_eligible_count",
                                    "gene_exchange_event_count", "gene_exchange_effective_count"])
    require(((0 <= y) & (y <= x) & (x <= c) & (c <= b)).all(),
            f"Invalid exchange counts: {path}")
    lsel, lchg = d.gene_exchange_selected_loci_count, d.gene_exchange_changed_bit_count
    require(((0 <= lchg) & (lchg <= lsel)).all(), f"Invalid locus counts: {path}")
    if exchange in ("none", ZERO_DISABLED):
        require((x.eq(0) & y.eq(0) & lsel.eq(0) & lchg.eq(0)).all(),
                f"Exchange recorded in disabled condition: {path}")
    d["group"] = group
    d["spatial"] = spatial
    d["season"] = season
    d["exchange"] = exchange
    d["year"] = d.period // 365 + 1
    d["day_of_year"] = d.period % 365 + 1
    d["day"] = d.period + 1
    print(f"Loaded: {group}/{spatial}/{season}/{exchange} ({len(d):,} rows)", flush=True)
    return d


def main():
    conditions = [(MAIN, s, t, e) for s, t, e in product(SPATIAL, SEASONS, EXCHANGES)]
    conditions += [(CONTROL, s, t, ZERO_DISABLED) for s, t in product(SPATIAL, SEASONS)]
    require(len(conditions) == EXPECTED_CONDITIONS, "Unexpected condition count")
    result = pd.concat([read_condition(*c) for c in conditions], ignore_index=True)
    require(len(result) == EXPECTED_ROWS, "Unexpected total row count")
    n_trials = len(result[KEYS].drop_duplicates())
    require(n_trials == EXPECTED_TRIALS, "Unexpected trial count")
    require(not result.duplicated(KEYS + ["period"]).any(), "Duplicate trial-day rows")
    require(result.groupby(KEYS).size().eq(DAYS).all(), "Incomplete trial data")
    require(result.groupby("group").size().to_dict() == {
        MAIN: 200 * DAYS, CONTROL: 40 * DAYS}, "Unexpected experiment group sizes")

    ordered = KEYS + ["year", "day_of_year", "day"] + [c for c in COLUMNS if c != "seed"]
    result = result.sort_values(KEYS + ["period"])[ordered].reset_index(drop=True)
    # Write the extracted file atomically; source logs are never overwritten.
    temporary = OUTPUT.with_name(OUTPUT.name + ".tmp")
    try:
        result.to_csv(temporary, index=False, compression={"method": "gzip", "compresslevel": 6})
        temporary.replace(OUTPUT)
    finally:
        if temporary.exists():
            temporary.unlink()

    print("\nValidation passed.")
    print(f"Conditions: {len(conditions)}")
    print(f"Trials: {n_trials}")
    print(f"Rows: {len(result):,}")
    print(f"Columns: {len(result.columns)}")
    print(f"Days with fewer than 10 living steps: {(result.alive_steps < STEPS_PER_DAY).sum():,}")
    print(f"Saved: {OUTPUT.resolve()}")
    print(f"Size: {OUTPUT.stat().st_size / 1024**2:.2f} MiB")
    print("Done.")


if __name__ == "__main__":
    main()
