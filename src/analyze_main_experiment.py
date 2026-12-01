"""Read-only analysis of 20 conditions x 10 seeds from saved main-experiment CSVs.

No simulations are run or modified. Daily event rates are computed from daily
sums of counts, rather than averaging per-step percentages. Each seed is a
replicate for the condition-level means and sample standard deviations.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

try:
    from src.run_main_experiment import EXCHANGE, SEEDS, conditions, run_name, EXPECTED_STEPS
except ImportError:
    from run_main_experiment import EXCHANGE, SEEDS, conditions, run_name, EXPECTED_STEPS

ROOT = Path(__file__).resolve().parents[1]
INPUT_ROOT = ROOT / "results" / "experiments" / "main_experiment_20"
OUTPUT_ROOT = ROOT / "results" / "analysis" / "main_experiment_20"
SPATIAL = ("random", "patch4")

SUMMARY_METRICS = (
    "mean_population_last_year",
    "mean_food_count_last_year",
    "mean_move_rate_last_year",
    "mean_exploration_tendency_last_year",
    "mean_consumers_per_shared_food_last_year",
    "gene_exchange_eligible_per_birth_last_year",
    "gene_exchange_event_per_birth_last_year",
    "gene_exchange_effective_per_birth_last_year",
    "gene_exchange_effective_per_event_last_year",
    "mean_gene_exchange_probability_last_year",
    "mean_gene_exchange_fraction_last_year",
    "mean_genetic_diversity_all_last_year",
    "mean_genetic_diversity_exchange_last_year",
    "mean_active_lineage_count_last_year",
    "mean_largest_lineage_share_last_year",
)
EVOLVABLE_ONLY = frozenset({
    "mean_gene_exchange_probability_last_year",
    "mean_gene_exchange_fraction_last_year",
})
POPULATION_DEPENDENT = frozenset({
    "mean_exploration_tendency_last_year",
    "mean_genetic_diversity_all_last_year",
    "mean_genetic_diversity_exchange_last_year",
    "mean_largest_lineage_share_last_year",
}) | EVOLVABLE_ONLY

DAILY_SOURCE = {
    "population": "population_size_mean",
    "food_count": "food_count_mean",
    "exploration": "average_exploration_tendency_mean",
    "trait_probability": "average_gene_exchange_probability_mean",
    "trait_fraction": "average_gene_exchange_fraction_mean",
    "genetic_diversity_all": "genetic_diversity_all_mean",
    "birth_count": "birth_count_mean",
    "eligible_count": "gene_exchange_eligible_count_mean",
    "event_count": "gene_exchange_event_count_mean",
    "effective_count": "gene_exchange_effective_count_mean",
}
STATE_METRICS = (
    "population", "food_count", "exploration", "trait_probability",
    "trait_fraction", "genetic_diversity_all",
)
COUNT_METRICS = ("birth_count", "eligible_count", "event_count", "effective_count")
DAILY_RATIOS = {
    "eligible_per_birth": ("eligible_count", "birth_count"),
    "event_per_birth": ("event_count", "birth_count"),
    "effective_per_birth": ("effective_count", "birth_count"),
    "event_per_eligible": ("event_count", "eligible_count"),
    "effective_per_event": ("effective_count", "event_count"),
}
DAILY_METRICS = (*STATE_METRICS, *DAILY_RATIOS)
TIME_PLOTS = (
    "population", "eligible_per_birth", "event_per_birth",
    "effective_per_birth", "trait_probability", "trait_fraction",
    "genetic_diversity_all", "exploration",
)
SUMMARY_PLOTS = (
    "mean_population_last_year", "mean_exploration_tendency_last_year",
    "gene_exchange_eligible_per_birth_last_year",
    "gene_exchange_event_per_birth_last_year",
    "gene_exchange_effective_per_birth_last_year",
    "mean_genetic_diversity_all_last_year",
    "mean_gene_exchange_probability_last_year",
    "mean_gene_exchange_fraction_last_year",
)
LABELS = {
    "population": "Population",
    "eligible_per_birth": "Eligible births / births",
    "event_per_birth": "Exchange events / births",
    "effective_per_birth": "Effective exchanges / births",
    "trait_probability": "Encoded exchange probability",
    "trait_fraction": "Encoded exchange fraction",
    "genetic_diversity_all": "Genetic diversity (all loci)",
    "exploration": "Exploration tendency",
}
COLORS = {name: f"C{i}" for i, name in enumerate(EXCHANGE)}


def run_folder(root: Path, spatial: str, seasonal: bool, exchange: str, seed: int) -> Path:
    return root / run_name(spatial, seasonal, exchange) / f"seed_{seed}"


def check_run(folder: Path, spatial: str, seasonal: bool, exchange: str,
              seed: int, *, expected_steps: int = EXPECTED_STEPS) -> dict:
    """Check the saved condition, complete year, and time-series structure."""
    row = {"spatial": spatial, "seasonal": "seasonal" if seasonal else "constant",
           "exchange": exchange, "seed": seed, "status": "ok", "problem": ""}
    try:
        for name in ("config_used.yaml", "summary.csv", "aggregate.csv",
                     f"seed_{seed}/log.csv", f"seed_{seed}/lineage.csv"):
            if not (folder / name).is_file():
                raise ValueError(f"missing {name}")
        with (folder / "config_used.yaml").open(encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        if cfg["environment"]["mode"] != ("random" if spatial == "random" else "patch"):
            raise ValueError("spatial mode mismatch")
        if spatial == "patch4" and cfg["environment"].get("patch_count") != 4:
            raise ValueError("expected four patches")
        if bool(cfg["seasonal_food"]["enabled"]) != seasonal:
            raise ValueError("seasonal setting mismatch")
        if float(cfg["environment"]["food_respawn_rate"]) != 0.02:
            raise ValueError("unexpected resource level")
        if not cfg["organism"].get("paired_initialization"):
            raise ValueError("founder paired initialization must be enabled")
        expected_energy = {"living_cost": 0.15, "move_cost": 1.0,
                           "reproduction_threshold": 15, "reproduction_cost": 10}
        if any(float(cfg["organism"][key]) != val for key, val in expected_energy.items()):
            raise ValueError("No.10 energy baseline mismatch")
        ex = cfg["gene_exchange"]
        mode = "evolvable" if exchange.startswith("evolvable") else "fixed"
        if ex["mode"] != mode or bool(ex["enabled"]) != (exchange != "none"):
            raise ValueError("exchange mode mismatch")
        if exchange == "evolvable_zero" and ex.get("initial_trait_mode") != "zero":
            raise ValueError("exchange founder initialization mismatch")
        if exchange == "evolvable_random" and ex.get("initial_trait_mode", "random") != "random":
            raise ValueError("exchange founder initialization mismatch")
        if exchange in ("none", "fixed_100_50", "fixed_50_25"):
            pair = {"none": (0.0, 0.0), "fixed_100_50": (1.0, 0.5),
                    "fixed_50_25": (0.5, 0.25)}[exchange]
            if (float(ex["probability"]), float(ex["fraction"])) != pair:
                raise ValueError("fixed exchange parameters mismatch")
        sim = cfg["simulation"]
        if int(sim["random_seed"]) != seed:
            raise ValueError("random seed mismatch")
        if (sim["duration_mode"] != "years" or
                int(sim["duration_years"] * sim["days_per_year"] *
                    sim["steps_per_day"]) != expected_steps):
            raise ValueError("simulation duration mismatch")
        summary = pd.read_csv(folder / "summary.csv")
        if len(summary) != 1 or int(summary.iloc[0]["seed"]) != seed:
            raise ValueError("summary seed mismatch")
        if str(summary.iloc[0]["last_year_complete"]).lower() not in ("true", "1"):
            raise ValueError("final year incomplete")
        if not set(SUMMARY_METRICS).issubset(summary.columns):
            raise ValueError("summary missing required metrics")
        header = pd.read_csv(folder / "aggregate.csv", nrows=0).columns
        required = {"step", *DAILY_SOURCE.values()}
        if not required.issubset(header):
            raise ValueError(f"aggregate missing columns: {sorted(required - set(header))}")
        steps = pd.to_numeric(
            pd.read_csv(folder / "aggregate.csv", usecols=["step"])["step"],
            errors="coerce"
        ).to_numpy()
        if len(steps) != expected_steps or not np.array_equal(steps, np.arange(expected_steps)):
            raise ValueError("aggregate step range incomplete")
    except (OSError, ValueError, KeyError, TypeError, pd.errors.ParserError) as exc:
        row["status"], row["problem"] = "invalid", str(exc)
    return row


def read_summary(folder: Path, spatial: str, seasonal: bool, exchange: str, seed: int) -> dict:
    data = pd.read_csv(folder / "summary.csv").iloc[0]
    record = {"spatial": spatial, "seasonal": "seasonal" if seasonal else "constant",
              "exchange": exchange, "seed": seed,
              "final_population": float(data["final_population"])}
    for metric in SUMMARY_METRICS:
        value = pd.to_numeric(pd.Series([data[metric]]), errors="coerce").iloc[0]
        # Fixed controls use encoded genomic traits, not the operational fixed parameters.
        # After extinction, nonexistent population-level traits must not be interpreted as 0.
        if ((metric in EVOLVABLE_ONLY and not exchange.startswith("evolvable")) or
                (metric in POPULATION_DEPENDENT and record["final_population"] <= 0)):
            value = np.nan
        record[metric] = float(value) if pd.notna(value) else np.nan
    return record


def read_daily(folder: Path, spatial: str, seasonal: bool, exchange: str,
               seed: int, *, steps_per_day: int = 10) -> pd.DataFrame:
    frame = pd.read_csv(folder / "aggregate.csv", usecols=["step", *DAILY_SOURCE.values()])
    frame = frame.rename(columns={source: name for name, source in DAILY_SOURCE.items()})
    for key in ("trait_probability", "trait_fraction", "exploration", "genetic_diversity_all"):
        frame[key] = frame[key].where(frame["population"] > 0)
    frame["day"] = frame["step"] // steps_per_day
    group = frame.groupby("day", sort=True)
    daily = group[list(STATE_METRICS)].mean()
    for key in COUNT_METRICS:
        daily[key] = group[key].sum(min_count=1)
    for key, (numerator, denominator) in DAILY_RATIOS.items():
        daily[key] = daily[numerator] / daily[denominator].where(daily[denominator] > 0)
    if not exchange.startswith("evolvable"):
        daily[["trait_probability", "trait_fraction"]] = np.nan
    daily = daily.reset_index()
    daily["year"] = (daily["day"] + 0.5) / 365.0
    daily["spatial"], daily["seasonal"] = spatial, ("seasonal" if seasonal else "constant")
    daily["exchange"], daily["seed"] = exchange, seed
    return daily[["spatial", "seasonal", "exchange", "seed", "day", "year", *DAILY_METRICS]]


def summarize_seeds(seed_data: pd.DataFrame) -> pd.DataFrame:
    keys = ["spatial", "seasonal", "exchange"]
    tidy = seed_data.melt(id_vars=keys + ["seed"], value_vars=SUMMARY_METRICS,
                          var_name="metric", value_name="value")
    return (tidy.groupby(keys + ["metric"], sort=False)["value"]
            .agg(n_valid_seeds="count", mean="mean", std="std").reset_index())


def summarize_daily(daily: pd.DataFrame) -> pd.DataFrame:
    keys = ["spatial", "seasonal", "exchange", "day", "year"]
    result = daily.groupby(keys, sort=False)[list(DAILY_METRICS)].agg(["mean", "std", "count"])
    result.columns = [
        f"{metric}_{stat if stat != 'count' else 'n'}" for metric, stat in result.columns
    ]
    return result.reset_index()


def _paired_rows(a: pd.DataFrame, b: pd.DataFrame, name: str, exchange: str) -> list[dict]:
    delta = a.set_index("seed")[list(SUMMARY_METRICS)].subtract(
        b.set_index("seed")[list(SUMMARY_METRICS)])
    rows = []
    for metric in SUMMARY_METRICS:
        valid = delta[metric].dropna()
        rows.append({"contrast": name, "exchange": exchange, "metric": metric,
                     "n_pairs": len(valid), "mean_diff": valid.mean(),
                     "std_diff": valid.std(ddof=1) if len(valid) > 1 else np.nan})
    return rows


def paired_contrasts(seeds: pd.DataFrame) -> pd.DataFrame:
    """Within-seed paired differences, without inferential significance tests."""
    rows = []
    for exchange in EXCHANGE:
        for season in ("constant", "seasonal"):
            a = seeds.loc[(seeds.spatial == "patch4") & (seeds.seasonal == season) &
                          (seeds.exchange == exchange)]
            b = seeds.loc[(seeds.spatial == "random") & (seeds.seasonal == season) &
                          (seeds.exchange == exchange)]
            rows.extend(_paired_rows(a, b, f"patch4-minus-random/{season}", exchange))
        for spatial in SPATIAL:
            a = seeds.loc[(seeds.spatial == spatial) & (seeds.seasonal == "seasonal") &
                          (seeds.exchange == exchange)]
            b = seeds.loc[(seeds.spatial == spatial) & (seeds.seasonal == "constant") &
                          (seeds.exchange == exchange)]
            rows.extend(_paired_rows(a, b, f"seasonal-minus-constant/{spatial}", exchange))
    return pd.DataFrame.from_records(rows)


def plot_timelines(daily: pd.DataFrame, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    panels = (("random", "constant"), ("random", "seasonal"),
              ("patch4", "constant"), ("patch4", "seasonal"))
    for metric in TIME_PLOTS:
        fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharex=True, sharey=True)
        for ax, (spatial, season) in zip(axes.flat, panels):
            for exchange in EXCHANGE:
                if metric.startswith("trait_") and not exchange.startswith("evolvable"):
                    continue
                sub = daily.loc[(daily.spatial == spatial) & (daily.seasonal == season) &
                                (daily.exchange == exchange)].sort_values("day")
                if sub.empty:
                    continue
                x = sub["year"].to_numpy()
                y = sub[f"{metric}_mean"].to_numpy()
                sd = sub[f"{metric}_std"].to_numpy()
                ax.plot(x, y, color=COLORS[exchange], label=exchange, linewidth=1.3)
                ax.fill_between(x, y - np.nan_to_num(sd), y + np.nan_to_num(sd),
                                color=COLORS[exchange], alpha=0.09)
            ax.set_title(f"{spatial} / {season}")
            ax.set_xlabel("Simulation year")
            ax.set_ylabel(LABELS[metric])
            ax.grid(alpha=0.2)
        handles, labels = axes.flat[0].get_legend_handles_labels()
        if handles:
            fig.legend(handles, labels, loc="lower center", ncol=min(5, len(handles)), fontsize=8)
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        fig.savefig(output / f"timeline_{metric}.png", dpi=155)
        plt.close(fig)


def plot_summary_heatmaps(summary: pd.DataFrame, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    environments = [(sp, season) for sp in SPATIAL for season in ("constant", "seasonal")]
    for metric in SUMMARY_PLOTS:
        means = np.full((4, len(EXCHANGE)), np.nan)
        stds = np.full_like(means, np.nan)
        counts = np.zeros_like(means, dtype=int)
        for i, (spatial, season) in enumerate(environments):
            for j, exchange in enumerate(EXCHANGE):
                hit = summary.loc[(summary.spatial == spatial) &
                                  (summary.seasonal == season) &
                                  (summary.exchange == exchange) & (summary.metric == metric)]
                if len(hit):
                    means[i, j], stds[i, j] = hit.iloc[0]["mean"], hit.iloc[0]["std"]
                    counts[i, j] = int(hit.iloc[0]["n_valid_seeds"])
        fig, ax = plt.subplots(figsize=(11, 4.5))
        visual = ax.imshow(np.ma.masked_invalid(means), aspect="auto", cmap="viridis")
        ax.set_xticks(range(len(EXCHANGE)), EXCHANGE, rotation=20, ha="right")
        ax.set_yticks(range(4), [f"{spatial} / {season}" for spatial, season in environments])
        ax.set_title(f"Final-year seed mean ± SD: {metric}")
        for (i, j), val in np.ndenumerate(means):
            label = (f"{val:.3g} ± {stds[i, j]:.2g}\nn={counts[i,j]}"
                     if np.isfinite(val) and np.isfinite(stds[i, j]) else
                     f"{val:.3g}\nn={counts[i,j]}" if np.isfinite(val) else "N/A")
            ax.text(j, i, label, ha="center", va="center", fontsize=8,
                    color="white" if np.isfinite(val) else "black")
        fig.colorbar(visual, ax=ax, label="Mean across valid seeds")
        fig.tight_layout()
        fig.savefig(output / f"final_year_{metric}.png", dpi=155)
        plt.close(fig)


def analyze(input_root: Path = INPUT_ROOT, output_root: Path = OUTPUT_ROOT,
            *, allow_incomplete: bool = False, validate_only: bool = False,
            skip_plots: bool = False, expected_steps: int = EXPECTED_STEPS,
            steps_per_day: int = 10) -> dict:
    if input_root.resolve() == output_root.resolve() or input_root.resolve() in output_root.resolve().parents:
        raise ValueError("Output must be outside the input experiment directory")
    output_root.mkdir(parents=True, exist_ok=True)
    items = []
    for spatial, seasonal, exchange in conditions():
        for seed in SEEDS:
            folder = run_folder(input_root, spatial, seasonal, exchange, seed)
            items.append(check_run(folder, spatial, seasonal, exchange, seed,
                                   expected_steps=expected_steps))
    manifest = pd.DataFrame(items)
    manifest.to_csv(output_root / "validation.csv", index=False)
    invalid = manifest.loc[manifest.status != "ok"]
    if len(invalid) and not allow_incomplete:
        raise ValueError(f"{len(invalid)} of {len(manifest)} runs invalid; inspect {output_root / 'validation.csv'}; use --allow-incomplete for exploratory partial analysis")
    if validate_only:
        return {"valid": len(manifest) - len(invalid), "invalid": len(invalid)}
    summaries, histories = [], []
    for item in items:
        if item["status"] != "ok":
            continue
        spatial, seasonal, exchange, seed = (
            item["spatial"], item["seasonal"] == "seasonal", item["exchange"], item["seed"]
        )
        folder = run_folder(input_root, spatial, seasonal, exchange, seed)
        summaries.append(read_summary(folder, spatial, seasonal, exchange, seed))
        histories.append(read_daily(folder, spatial, seasonal, exchange, seed,
                                    steps_per_day=steps_per_day))
    if not summaries:
        raise ValueError("No valid runs to analyze")
    by_seed = pd.DataFrame.from_records(summaries)
    by_seed.to_csv(output_root / "last_year_by_seed.csv", index=False)
    by_condition = summarize_seeds(by_seed)
    by_condition.to_csv(output_root / "last_year_by_condition.csv", index=False)
    paired_contrasts(by_seed).to_csv(output_root / "paired_environment_contrasts.csv", index=False)
    daily = summarize_daily(pd.concat(histories, ignore_index=True))
    daily.to_csv(output_root / "daily_by_condition.csv", index=False)
    if not skip_plots:
        plot_timelines(daily, output_root / "figures")
        plot_summary_heatmaps(by_condition, output_root / "figures")
    return {"valid": len(summaries), "invalid": len(invalid),
            "figures": 0 if skip_plots else len(TIME_PLOTS) + len(SUMMARY_PLOTS)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze saved main-experiment results, without rerunning")
    parser.add_argument("--input-root", type=Path, default=INPUT_ROOT)
    parser.add_argument("--output-root", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--skip-plots", action="store_true")
    args = parser.parse_args()
    info = analyze(args.input_root, args.output_root,
                   allow_incomplete=args.allow_incomplete,
                   validate_only=args.validate_only, skip_plots=args.skip_plots)
    print(f"Analysis completed: {info}")
    print(f"Saved under: {args.output_root}")


if __name__ == "__main__":
    main()
