
from pathlib import Path
from itertools import product

import pandas as pd


# ============================================================
# settings
# ============================================================
ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT

INPUT_DIR = (
    ROOT
    / "results"
    / "thesis_analysis"
    / "main_experiment_20"
    / "daily_by_seed"
)

OUTPUT = DATA_ROOT / "section6_3_daily_by_seed.csv.gz"

SPATIAL = ["random", "patch4"]
SEASONS = ["constant", "seasonal"]

EXCHANGES = [
    "none",
    "fixed_100_50",
    "fixed_50_25",
    "evolvable_zero",
    "evolvable_random",
]

EXPECTED_FILES = 20
EXPECTED_TRIALS = 200
EXPECTED_DAYS = 1825
EXPECTED_ROWS = EXPECTED_TRIALS * EXPECTED_DAYS


# ============================================================
# columns
# ============================================================
columns = [
    # 基本情報
    "seed",
    "period",
    "start_step",
    "end_step",

    # 個体群動態
    "population_size",
    "birth_count",

    # 遺伝子交換の実現機会
    "gene_exchange_eligible_count",
    "gene_exchange_eligible_per_birth",

    # 遺伝子交換イベント
    "gene_exchange_event_count",
    "gene_exchange_event_per_eligible",
    "gene_exchange_event_per_birth",

    # 実効交換
    "gene_exchange_effective_count",
    "gene_exchange_effective_per_event",
    "gene_exchange_effective_per_birth",

    # 選択・変化遺伝子座数
    "gene_exchange_selected_loci_count",
    "gene_exchange_changed_bit_count",
    "gene_exchange_changed_per_selected_locus",

    # 遺伝子交換形質
    "average_gene_exchange_probability",
    "std_gene_exchange_probability",
    "average_gene_exchange_fraction",
    "std_gene_exchange_fraction",

    # 資源環境
    "food_respawn_rate",
    "food_count",
    "food_consumed_count",

    # 餌の共有状況
    "shared_food_cell_ratio",
    "shared_food_consumer_ratio",
    "mean_consumers_per_shared_food_when_shared",
]


# ============================================================
# load data
# ============================================================
if not INPUT_DIR.is_dir():
    raise FileNotFoundError(
        f"Input directory not found: {INPUT_DIR}"
    )

files = sorted(INPUT_DIR.rglob("daily_by_seed.csv.gz"))

if len(files) != EXPECTED_FILES:
    raise ValueError(
        f"Expected {EXPECTED_FILES} files, "
        f"found {len(files)}"
    )

frames = []

for spatial, season, exchange in product(
    SPATIAL, SEASONS, EXCHANGES
):
    path = (
        INPUT_DIR
        / spatial
        / season
        / exchange
        / "daily_by_seed.csv.gz"
    )

    if not path.is_file():
        raise FileNotFoundError(path)

    # 必要な列が存在するか確認
    header = pd.read_csv(path, nrows=0).columns

    missing = [
        col for col in columns
        if col not in header
    ]

    if missing:
        raise ValueError(
            f"Missing columns in {path}: {missing}"
        )

    df = pd.read_csv(path, usecols=columns)

    df["spatial"] = spatial
    df["season"] = season
    df["exchange"] = exchange

    frames.append(df)

    print(
        f"Loaded: {spatial}/{season}/{exchange}"
        f" ({len(df):,} rows)"
    )


# ============================================================
# combine
# ============================================================
result = pd.concat(frames, ignore_index=True)

trial_keys = [
    "spatial",
    "season",
    "exchange",
    "seed",
]


# ============================================================
# validation
# ============================================================
if len(result) != EXPECTED_ROWS:
    raise ValueError(
        f"Expected {EXPECTED_ROWS:,} rows, "
        f"found {len(result):,}"
    )

n_trials = result[trial_keys].drop_duplicates().shape[0]

if n_trials != EXPECTED_TRIALS:
    raise ValueError(
        f"Expected {EXPECTED_TRIALS} trials, "
        f"found {n_trials}"
    )

if result.duplicated(trial_keys + ["period"]).any():
    raise ValueError("Duplicate trial-period rows.")

if set(result["seed"]) != set(range(10)):
    raise ValueError("Unexpected seed values.")

if set(result["period"]) != set(range(EXPECTED_DAYS)):
    raise ValueError("Unexpected period values.")

if not result.groupby(trial_keys).size().eq(
    EXPECTED_DAYS
).all():
    raise ValueError("Incomplete trial data.")

if not result["start_step"].eq(
    result["period"] * 10
).all():
    raise ValueError("Invalid start_step.")

if not result["end_step"].eq(
    result["start_step"] + 9
).all():
    raise ValueError("Invalid end_step.")


# ============================================================
# validation: exchange counts
# ============================================================
B = result["birth_count"]
C = result["gene_exchange_eligible_count"]
X = result["gene_exchange_event_count"]
Y = result["gene_exchange_effective_count"]

# 0 <= Y <= X <= C <= B
valid_counts = (
    (Y >= 0)
    & (Y <= X)
    & (X <= C)
    & (C <= B)
)

if not valid_counts.all():
    raise ValueError(
        "Invalid exchange counts: "
        "0 <= Y <= X <= C <= B violated."
    )

selected = result[
    "gene_exchange_selected_loci_count"
]

changed = result[
    "gene_exchange_changed_bit_count"
]

if not (
    (changed >= 0)
    & (changed <= selected)
).all():
    raise ValueError(
        "Invalid selected/changed loci counts."
    )


# ============================================================
# additional metrics
# ============================================================
# 出生1回あたりの平均変化遺伝子座数
result["changed_loci_per_birth"] = (
    changed / B.where(B > 0)
)

# 交換イベント1回あたりの平均選択遺伝子座数
result["selected_loci_per_event"] = (
    selected / X.where(X > 0)
)

# 交換イベント1回あたりの平均変化遺伝子座数
result["changed_loci_per_event"] = (
    changed / X.where(X > 0)
)

# 実効交換1回あたりの平均変化遺伝子座数
result["changed_loci_per_effective"] = (
    changed / Y.where(Y > 0)
)

# 年・日番号
# periodは0から始まる
result["year"] = result["period"] // 365 + 1
result["day_of_year"] = result["period"] % 365 + 1


# ============================================================
# save
# ============================================================
result = result.sort_values(
    trial_keys + ["period"]
).reset_index(drop=True)

result.to_csv(
    OUTPUT,
    index=False,
    compression="gzip",
)

print()
print("Validation passed.")
print(f"Files: {len(files)}")
print(f"Trials: {n_trials}")
print(f"Rows: {len(result):,}")
print(f"Columns: {len(result.columns)}")
print(f"Saved: {OUTPUT.resolve()}")
print(
    f"Size: {OUTPUT.stat().st_size / 1024**2:.2f} MB"
)
print("Done.")
