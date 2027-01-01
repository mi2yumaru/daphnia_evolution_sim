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
    "seed", "period", "start_step", "end_step",
    "population_size", "population_min", "population_end",
    "food_count", "food_respawn_rate",
    "food_respawn_count", "food_consumed_count",
    "birth_count", "death_count",
    "birth_rate", "death_rate",
    "age_death_count", "energy_death_count",
    "average_energy", "std_energy",
    "average_age"
]

frames = []
files = sorted(root.rglob("daily_by_seed.csv.gz"))

if len(files) != 20:
    raise ValueError(f"Expected 20 files, found {len(files)}")

for path in files:
    spatial, season, exchange = path.relative_to(root).parts[:3]

    df = pd.read_csv(path, usecols=columns)

    df["spatial"] = spatial
    df["season"] = season
    df["exchange"] = exchange

    frames.append(df)

result = pd.concat(frames, ignore_index=True)

output = DATA_ROOT / "section6_1_daily_by_seed.csv.gz"
result.to_csv(output, index=False)

print(f"Files: {len(files)}")
print(f"Rows: {len(result)}")
print(f"Saved: {output.resolve()}")
print(f"Size: {output.stat().st_size / 1024**2:.2f} MB")