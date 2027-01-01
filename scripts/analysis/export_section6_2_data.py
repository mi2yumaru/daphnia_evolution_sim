from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
import pandas as pd

root = ROOT / "results/thesis_analysis/main_experiment_20/daily_by_seed"

columns = [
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

    # 餌の共有状況
    "shared_food_cell_ratio",
    "shared_food_consumer_ratio",
    "mean_consumers_per_shared_food_when_shared",
    "shared_food_cell_count",
    "shared_food_consumer_count",
    "std_consumers_per_shared_food",
    "eat_count",

    # 資源環境
    "food_respawn_rate",
    "food_count",
    "food_consumed_count",

    # 個体行動
    "move_rate",
    "total_eat_rate",

    # パッチ内外の餌利用
    "food_consumed_in",
    "food_consumed_out",
    "food_consumed_in_fraction"
]

frames = []
files = sorted(root.rglob("daily_by_seed.csv.gz"))

if len(files) != 20:
    raise ValueError(
        f"Expected 20 files, found {len(files)}"
    )

for path in files:
    spatial, season, exchange = (
        path.relative_to(root).parts[:3]
    )

    df = pd.read_csv(path, usecols=columns)

    df["spatial"] = spatial
    df["season"] = season
    df["exchange"] = exchange

    frames.append(df)

    print(f"Loaded: {spatial}/{season}/{exchange}")

result = pd.concat(frames, ignore_index=True)

if len(result) != 365000:
    raise ValueError(
        f"Expected 365000 rows, found {len(result)}"
    )

output = DATA_ROOT / "section6_2_daily_by_seed.csv.gz"
result.to_csv(output, index=False)

print()
print(f"Files: {len(files)}")
print(f"Rows: {len(result):,}")
print(f"Columns: {len(result.columns)}")
print(f"Saved: {output.resolve()}")
print(f"Size: {output.stat().st_size / 1024**2:.2f} MB")