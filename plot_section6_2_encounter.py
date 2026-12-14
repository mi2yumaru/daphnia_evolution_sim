from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# settings
# ============================================================
INPUT_CSV = Path("section6_2_daily_by_seed.csv.gz")
OUTPUT_DIR = Path("results/thesis_figures")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.size"] = 11


# ============================================================
# load data
# ============================================================
df = pd.read_csv(INPUT_CSV)

required_columns = [
    "seed",
    "period",
    "population_size",
    "birth_count",
    "gene_exchange_eligible_count",
    "gene_exchange_eligible_per_birth",
    "spatial",
    "season",
    "exchange",
]
missing = [c for c in required_columns if c not in df.columns]
if missing:
    raise ValueError(f"Missing columns: {missing}")

# 1 year = 365 days
df["year"] = ((df["period"] - 1) // 365) + 1
df["day_of_year"] = ((df["period"] - 1) % 365) + 1

# trial id
df["trial_id"] = (
    df["spatial"].astype(str) + "_"
    + df["season"].astype(str) + "_"
    + df["exchange"].astype(str) + "_"
    + df["seed"].astype(str)
)

print(f"Loaded: {INPUT_CSV.resolve()}")
print(f"Rows: {len(df):,}")
print(f"Trials: {df['trial_id'].nunique()}")


# ============================================================
# helper
# ============================================================
def season_label(season_value: str) -> str:
    return "Constant" if season_value == "constant" else "Seasonal"


def spatial_label(spatial_value: str) -> str:
    return "Random" if spatial_value == "random" else "4-patch"


def condition_style(season_value: str):
    if season_value == "constant":
        return {"linestyle": "--"}
    return {"linestyle": "-"}


# colors (6.1と揃える)
COLOR_RANDOM = "#1f77b4"
COLOR_PATCH = "#2ca02c"


# ============================================================
# Figure 1:
# yearly trajectory of eligible-per-birth ratio
# ============================================================
# 年ごとの提供候補存在割合は、
# 各試行・各年について
#   eligible_count の合計 / birth_count の合計
# で計算する
yearly_trial = (
    df.groupby(["spatial", "season", "exchange", "seed", "year"], as_index=False)
      .agg(
          birth_count_sum=("birth_count", "sum"),
          eligible_count_sum=("gene_exchange_eligible_count", "sum"),
      )
)

yearly_trial["eligible_ratio"] = (
    yearly_trial["eligible_count_sum"] / yearly_trial["birth_count_sum"] * 100.0
)

yearly_summary = (
    yearly_trial.groupby(["spatial", "season", "year"], as_index=False)
    .agg(
        mean_ratio=("eligible_ratio", "mean"),
        std_ratio=("eligible_ratio", "std"),
    )
)

fig, axes = plt.subplots(
    2, 1, figsize=(8.0, 8.0), sharex=True, constrained_layout=True
)

for ax, spatial in zip(axes, ["random", "patch4"]):
    sub = yearly_summary[yearly_summary["spatial"] == spatial].copy()
    color = COLOR_RANDOM if spatial == "random" else COLOR_PATCH

    for season in ["constant", "seasonal"]:
        tmp = sub[sub["season"] == season].sort_values("year")
        ax.plot(
            tmp["year"],
            tmp["mean_ratio"],
            color=color,
            linewidth=2.0,
            label=season_label(season),
            **condition_style(season),
        )
        ax.fill_between(
            tmp["year"],
            tmp["mean_ratio"] - tmp["std_ratio"],
            tmp["mean_ratio"] + tmp["std_ratio"],
            color=color,
            alpha=0.18,
        )

    ax.set_ylabel("Eligible births (%)")
    ax.set_title(f"({ 'a' if spatial == 'random' else 'b' }) {spatial_label(spatial)}")
    ax.set_xticks([1, 2, 3, 4, 5])
    ax.set_ylim(70, 90)
    ax.grid(True, alpha=0.3)
    ax.legend(frameon=False, loc="best")

axes[-1].set_xlabel("Year")

fig1_path = OUTPUT_DIR / "encounter_opportunity_5years.png"
fig.savefig(fig1_path, dpi=300, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {fig1_path.resolve()}")


# ============================================================
# Figure 2:
# seasonal condition, final year:
# population size and eligible-per-birth ratio
# ============================================================
seasonal_final = df[(df["season"] == "seasonal") & (df["year"] == 5)].copy()

daily_summary = (
    seasonal_final.groupby(["spatial", "day_of_year"], as_index=False)
    .agg(
        population_mean=("population_size", "mean"),
        population_std=("population_size", "std"),
        eligible_mean=("gene_exchange_eligible_per_birth", "mean"),
        eligible_std=("gene_exchange_eligible_per_birth", "std"),
    )
)

fig, axes = plt.subplots(
    2, 1, figsize=(8.0, 8.0), sharex=True, constrained_layout=True
)

# (a) population size
ax = axes[0]
for spatial, color, label in [
    ("random", COLOR_RANDOM, "Random"),
    ("patch4", COLOR_PATCH, "4-patch"),
]:
    tmp = daily_summary[daily_summary["spatial"] == spatial].sort_values("day_of_year")
    ax.plot(
        tmp["day_of_year"],
        tmp["population_mean"],
        color=color,
        linewidth=2.0,
        label=label,
    )
    ax.fill_between(
        tmp["day_of_year"],
        tmp["population_mean"] - tmp["population_std"],
        tmp["population_mean"] + tmp["population_std"],
        color=color,
        alpha=0.18,
    )

ax.set_ylabel("Population size")
ax.set_title("(a) Population size")
ax.grid(True, alpha=0.3)
ax.legend(frameon=False, loc="best")

# (b) eligible births ratio
ax = axes[1]
for spatial, color, label in [
    ("random", COLOR_RANDOM, "Random"),
    ("patch4", COLOR_PATCH, "4-patch"),
]:
    tmp = daily_summary[daily_summary["spatial"] == spatial].sort_values("day_of_year")
    ax.plot(
        tmp["day_of_year"],
        tmp["eligible_mean"],
        color=color,
        linewidth=2.0,
        label=label,
    )
    ax.fill_between(
        tmp["day_of_year"],
        tmp["eligible_mean"] - tmp["eligible_std"],
        tmp["eligible_mean"] + tmp["eligible_std"],
        color=color,
        alpha=0.18,
    )

ax.set_xlabel("Day of final year")
ax.set_ylabel("Eligible births (%)")
ax.set_title("(b) Eligible births ratio")
ax.set_xlim(1, 365)
ax.set_ylim(0, 100)
ax.set_xticks([1, 60, 120, 180, 240, 300, 365])
ax.grid(True, alpha=0.3)
ax.legend(frameon=False, loc="best")

fig2_path = OUTPUT_DIR / "encounter_opportunity_seasonal_final_year.png"
fig.savefig(fig2_path, dpi=300, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {fig2_path.resolve()}")

print("\nDone.")