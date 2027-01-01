
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import csv
import statistics as st

root = ROOT / "results/experiments/main_experiment_20"

for spatial in ("random", "patch4"):
    for season in ("constant", "seasonal"):
        probabilities = []
        fractions = []

        for seed in range(10):
            path = (
                root / spatial / season / "none"
                / f"seed_{seed}" / "summary.csv"
            )

            with path.open(encoding="utf-8-sig", newline="") as f:
                row = next(csv.DictReader(f))

            probabilities.append(
                float(row["mean_gene_exchange_probability_last_year"])
            )
            fractions.append(
                float(row["mean_gene_exchange_fraction_last_year"])
            )

        print(f"\n{spatial} / {season}")
        print(
            f"交換確率: {st.mean(probabilities):.4f}"
            f" ± {st.stdev(probabilities):.4f}"
        )
        print(
            f"交換割合: {st.mean(fractions):.4f}"
            f" ± {st.stdev(fractions):.4f}"
        )
