
from pathlib import Path
import argparse

import matplotlib
matplotlib.use("Agg")

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


# ============================================================
# settings
# ============================================================
ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT

INPUT_CSV = DATA_ROOT / "section6_2_daily_by_seed.csv.gz"
OUTPUT_DIR = ROOT / "results" / "thesis_figures"
parser = argparse.ArgumentParser(description='Create Section 6.2 figures.')
parser.add_argument('--input', type=Path, default=INPUT_CSV)
parser.add_argument('--output-dir', type=Path, default=OUTPUT_DIR)
args = parser.parse_args()
INPUT_CSV, OUTPUT_DIR = args.input, args.output_dir
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DAYS_PER_YEAR = 365
YEARS = 5
EXPECTED_TRIALS = 200
EXPECTED_TRIALS_PER_ENV = 50

# 6.1と色を統一
COLOR_RANDOM = "#397DB8"
COLOR_PATCH = "#40834E"

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 12,
    "axes.labelsize": 13,
    "axes.titlesize": 13,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
    "axes.linewidth": 0.8,
})


# ============================================================
# load data
# ============================================================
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

df = pd.read_csv(INPUT_CSV, usecols=required_columns)

# periodは0から始まる
df["year"] = (df["period"] // DAYS_PER_YEAR) + 1
df["day_of_year"] = (df["period"] % DAYS_PER_YEAR) + 1

trial_keys = ["spatial", "season", "exchange", "seed"]


# ============================================================
# validation
# ============================================================
expected_rows = EXPECTED_TRIALS * YEARS * DAYS_PER_YEAR

if len(df) != expected_rows:
    raise ValueError(
        f"Expected {expected_rows:,} rows, found {len(df):,}"
    )

if df.duplicated(trial_keys + ["period"]).any():
    raise ValueError("Duplicate trial-period rows detected.")

if set(df["period"]) != set(range(YEARS * DAYS_PER_YEAR)):
    raise ValueError("Unexpected period values.")

if df[trial_keys].drop_duplicates().shape[0] != EXPECTED_TRIALS:
    raise ValueError("Unexpected number of trials.")

if not df.groupby(trial_keys).size().eq(
    YEARS * DAYS_PER_YEAR
).all():
    raise ValueError("Incomplete trial data.")

if set(df["year"]) != set(range(1, YEARS + 1)):
    raise ValueError("Unexpected year values.")

if df["gene_exchange_eligible_per_birth"].isna().any():
    raise ValueError("Missing eligible birth ratios.")

if not df["gene_exchange_eligible_per_birth"].between(0, 1).all():
    raise ValueError("Eligible birth ratios must be between 0 and 1.")

if not df["gene_exchange_eligible_count"].between(
    0, df["birth_count"]
).all():
    raise ValueError("Invalid eligible birth counts.")

print(f"Loaded: {INPUT_CSV.resolve()}")
print(f"Rows: {len(df):,}")
print(f"Trials: {df[trial_keys].drop_duplicates().shape[0]}")
print("Validation passed.")


# ============================================================
# helper
# ============================================================
def season_label(season):
    return {
        "constant": "Constant supply",
        "seasonal": "Seasonal supply",
    }[season]


def spatial_label(spatial):
    return {
        "random": "Random",
        "patch4": "4-patch",
    }[spatial]


def spatial_color(spatial):
    return {
        "random": COLOR_RANDOM,
        "patch4": COLOR_PATCH,
    }[spatial]


def season_linestyle(season):
    return {
        "constant": "--",
        "seasonal": "-",
    }[season]


def season_marker(season):
    return {
        "constant": "o",
        "seasonal": "s",
    }[season]


def style_axis(ax):
    """6.1の図と共通するグラフの書式。"""
    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.3,
    )
    ax.set_axisbelow(True)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def save_figure(fig, filename):
    path = OUTPUT_DIR / filename

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)
    print(f"Saved: {path.resolve()}")


# ============================================================
# Figure 1:
# Yearly trajectory of eligible births ratio
# ============================================================
# 各試行・各年における提供候補存在割合は、
# 年間の提供候補が存在した出生数 / 年間出生数
# として算出する。
# 日別割合の単純平均は使用しない。

yearly_trial = (
    df.groupby(
        trial_keys + ["year"],
        as_index=False,
    )
    .agg(
        birth_count_sum=("birth_count", "sum"),
        eligible_count_sum=(
            "gene_exchange_eligible_count", "sum"
        ),
        days=("period", "size"),
    )
)

if not yearly_trial["days"].eq(DAYS_PER_YEAR).all():
    raise ValueError("Incomplete yearly data.")

if not yearly_trial["birth_count_sum"].gt(0).all():
    raise ValueError("Zero annual birth count detected.")

yearly_trial["eligible_ratio"] = (
    yearly_trial["eligible_count_sum"]
    / yearly_trial["birth_count_sum"]
    * 100.0
)

# 各環境・各年について50試行を集計
yearly_summary = (
    yearly_trial.groupby(
        ["spatial", "season", "year"],
        as_index=False,
    )
    .agg(
        mean_ratio=("eligible_ratio", "mean"),
        std_ratio=("eligible_ratio", "std"),
        n=("eligible_ratio", "count"),
    )
)

if not yearly_summary["n"].eq(
    EXPECTED_TRIALS_PER_ENV
).all():
    raise ValueError("Unexpected yearly sample size.")

print("\nYearly eligible births ratio (%):")
print(yearly_summary.round(4).to_string(index=False))


# ============================================================
# Figure 1: plotting
# ============================================================
fig, axes = plt.subplots(
    2,
    1,
    figsize=(8.0, 6.0),
    sharex=True,
    sharey=True,
)

for ax, spatial, panel in zip(
    axes,
    ["random", "patch4"],
    ["a", "b"],
):
    color = spatial_color(spatial)

    for season in ["constant", "seasonal"]:
        tmp = yearly_summary[
            (yearly_summary["spatial"] == spatial)
            & (yearly_summary["season"] == season)
        ].sort_values("year")

        # 年間集計値は5点なので、
        # マーカーとエラーバーで表示する
        ax.errorbar(
            tmp["year"].to_numpy(),
            tmp["mean_ratio"].to_numpy(),
            yerr=tmp["std_ratio"].to_numpy(),
            color=color,
            linestyle=season_linestyle(season),
            marker=season_marker(season),
            linewidth=1.8,
            markersize=5,
            capsize=4,
            elinewidth=1.2,
            capthick=1.2,
        )

    ax.set_title(
        f"({panel}) {spatial_label(spatial)} environment",
        loc="left",
        pad=8,
    )

    ax.set_ylabel("Eligible births (%)")
    ax.set_xlim(0.8, 5.2)
    ax.set_ylim(70, 90)

    ax.set_xticks(np.arange(1, 6))
    ax.set_yticks(np.arange(70, 91, 5))

    style_axis(ax)

axes[-1].set_xlabel("Year")

# 上下のグラフで共通の凡例
season_handles = [
    Line2D(
        [0], [0],
        color="#333333",
        linestyle="--",
        marker="o",
        linewidth=1.8,
        markersize=5,
        label="Constant supply",
    ),
    Line2D(
        [0], [0],
        color="#333333",
        linestyle="-",
        marker="s",
        linewidth=1.8,
        markersize=5,
        label="Seasonal supply",
    ),
]

fig.legend(
    handles=season_handles,
    loc="lower center",
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.5, 0.01),
)

fig.tight_layout(rect=(0, 0.08, 1, 1))

save_figure(
    fig,
    "encounter_opportunity_5years.png",
)


# ============================================================
# Figure 2:
# Seasonal condition, final year
# ============================================================
# 季節変動条件の最終年のみを抽出する。
# period = 1460 ... 1824

seasonal_final = df[
    (df["season"] == "seasonal")
    & (df["year"] == YEARS)
].copy()

expected_final_rows = (
    2 * EXPECTED_TRIALS_PER_ENV * DAYS_PER_YEAR
)

if len(seasonal_final) != expected_final_rows:
    raise ValueError("Unexpected final-year row count.")

# 提供候補存在割合を0〜1から0〜100へ変換
seasonal_final["eligible_percent"] = (
    seasonal_final["gene_exchange_eligible_per_birth"]
    * 100.0
)

# 各日・各環境について50試行の平均と標準偏差
daily_summary = (
    seasonal_final.groupby(
        ["spatial", "day_of_year"],
        as_index=False,
    )
    .agg(
        population_mean=("population_size", "mean"),
        population_std=("population_size", "std"),
        eligible_mean=("eligible_percent", "mean"),
        eligible_std=("eligible_percent", "std"),
        n=("eligible_percent", "count"),
    )
)

if not daily_summary["n"].eq(
    EXPECTED_TRIALS_PER_ENV
).all():
    raise ValueError("Unexpected daily sample size.")


# ============================================================
# Figure 2: plotting
# ============================================================
fig, axes = plt.subplots(
    2,
    1,
    figsize=(8.0, 6.0),
    sharex=True,
)

# ============================================================
# (a) Population size
# ============================================================
ax = axes[0]

for spatial in ["random", "patch4"]:
    tmp = daily_summary[
        daily_summary["spatial"] == spatial
    ].sort_values("day_of_year")

    color = spatial_color(spatial)

    x = tmp["day_of_year"].to_numpy()
    mean = tmp["population_mean"].to_numpy()
    std = tmp["population_std"].to_numpy()

    ax.plot(
        x,
        mean,
        color=color,
        linewidth=1.8,
        marker="o" if spatial == "random" else "^",
        markevery=(0 if spatial == "random" else 22, 45),
        markersize=4, markeredgewidth=.8,
        label=spatial_label(spatial),
    )

    ax.fill_between(
        x,
        mean - std,
        mean + std,
        color=color,
        alpha=0.18,
        linewidth=0,
    )

ax.set_title(
    "(a) Population size",
    loc="left",
    pad=8,
)

ax.set_ylabel("Population size")
ax.set_ylim(0, 8000)
ax.set_yticks(np.arange(0, 8001, 2000))

style_axis(ax)


# ============================================================
# (b) Eligible births ratio
# ============================================================
ax = axes[1]

for spatial in ["random", "patch4"]:
    tmp = daily_summary[
        daily_summary["spatial"] == spatial
    ].sort_values("day_of_year")

    color = spatial_color(spatial)

    x = tmp["day_of_year"].to_numpy()
    mean = tmp["eligible_mean"].to_numpy()
    std = tmp["eligible_std"].to_numpy()

    ax.plot(
        x,
        mean,
        color=color,
        linewidth=1.8,
        marker="o" if spatial == "random" else "^",
        markevery=(0 if spatial == "random" else 22, 45),
        markersize=4, markeredgewidth=.8,
        label=spatial_label(spatial),
    )

    ax.fill_between(
        x,
        mean - std,
        mean + std,
        color=color,
        alpha=0.18,
        linewidth=0,
    )

ax.set_title(
    "(b) Eligible births ratio",
    loc="left",
    pad=8,
)

ax.set_xlabel("Day of the final year")
ax.set_ylabel("Eligible births (%)")

ax.set_xlim(1, 365)
ax.set_ylim(0, 100)

ax.set_xticks([1, 90, 180, 270, 365])
ax.set_yticks(np.arange(0, 101, 20))

style_axis(ax)


# ============================================================
# Figure 2: common legend
# ============================================================
spatial_handles = [
    Line2D(
        [0], [0],
        color=COLOR_RANDOM,
        linewidth=1.8, marker="o", markersize=4,
        label="Random",
    ),
    Line2D(
        [0], [0],
        color=COLOR_PATCH,
        linewidth=1.8, marker="^", markersize=4,
        label="4-patch",
    ),
]

fig.legend(
    handles=spatial_handles,
    loc="lower center",
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.5, 0.01),
)

fig.tight_layout(rect=(0, 0.08, 1, 1))

save_figure(
    fig,
    "encounter_opportunity_seasonal_final_year.png",
)


# ============================================================
# verification
# ============================================================
print("\nFinal-year daily eligible births ratio (%):")

for spatial in ["random", "patch4"]:
    tmp = daily_summary[
        daily_summary["spatial"] == spatial
    ]

    print(
        f"{spatial_label(spatial)}: "
        f"min={tmp['eligible_mean'].min():.2f}, "
        f"max={tmp['eligible_mean'].max():.2f}"
    )

print("\nDone.")
