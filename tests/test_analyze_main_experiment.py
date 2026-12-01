"""Synthetic CSV tests for the 20-condition analysis; no actual experiment needed."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from src.analyze_main_experiment import (
    SUMMARY_METRICS, DAILY_SOURCE, analyze, read_daily, read_summary,
    check_run, run_folder,
)


def create_run(root: Path, *, exchange="evolvable_zero", seed=0,
               final_population=3) -> Path:
    folder = run_folder(root, "random", False, exchange, seed)
    folder.mkdir(parents=True)
    fixed = {"none": (0.0, 0.0), "fixed_100_50": (1.0, 0.5),
             "fixed_50_25": (0.5, 0.25)}
    probability, fraction = fixed.get(exchange, (1.0, 0.5))
    cfg = {
        "environment": {"mode": "random", "food_respawn_rate": 0.02},
        "seasonal_food": {"enabled": False},
        "organism": {"paired_initialization": True, "living_cost": 0.15,
                     "move_cost": 1.0, "reproduction_threshold": 15,
                     "reproduction_cost": 10},
        "gene_exchange": {
            "mode": "evolvable" if exchange.startswith("evolvable") else "fixed",
            "enabled": exchange != "none", "probability": probability,
            "fraction": fraction,
            "initial_trait_mode": "zero" if exchange == "evolvable_zero" else "random",
        },
        "simulation": {"duration_mode": "years", "duration_years": 1,
                       "days_per_year": 2, "steps_per_day": 2,
                       "random_seed": seed},
    }
    (folder / "config_used.yaml").write_text(
        yaml.safe_dump(cfg), encoding="utf-8"
    )
    summary = {metric: 0.25 for metric in SUMMARY_METRICS}
    summary.update(seed=seed, last_year_complete=True,
                   final_population=final_population)
    pd.DataFrame([summary]).to_csv(folder / "summary.csv", index=False)
    aggregates = {"step": list(range(4))}
    for raw_column in DAILY_SOURCE.values():
        aggregates[raw_column] = [0.3] * 4
    aggregates["population_size_mean"] = [2, 2, final_population, final_population]
    aggregates["birth_count_mean"] = [1, 3, 0, 0]
    aggregates["gene_exchange_eligible_count_mean"] = [1, 1, 0, 0]
    aggregates["gene_exchange_event_count_mean"] = [1, 0, 0, 0]
    aggregates["gene_exchange_effective_count_mean"] = [1, 0, 0, 0]
    pd.DataFrame(aggregates).to_csv(folder / "aggregate.csv", index=False)
    (folder / f"seed_{seed}").mkdir()
    (folder / f"seed_{seed}" / "log.csv").write_text("step\n", encoding="utf-8")
    (folder / f"seed_{seed}" / "lineage.csv").write_text("id\n", encoding="utf-8")
    return folder


def test_daily_rates_use_sums_and_undefined_denominators(tmp_path):
    folder = create_run(tmp_path)
    result = check_run(folder, "random", False, "evolvable_zero", 0, expected_steps=4)
    assert result["status"] == "ok"
    daily = read_daily(folder, "random", False, "evolvable_zero",
                       0, steps_per_day=2)
    assert daily.iloc[0]["eligible_per_birth"] == pytest.approx(0.5)
    assert daily.iloc[0]["event_per_birth"] == pytest.approx(0.25)
    assert np.isnan(daily.iloc[1]["event_per_birth"])
    assert np.isnan(daily.iloc[1]["effective_per_event"])


def test_fixed_and_extinct_runs_do_not_misreport_traits(tmp_path):
    fixed = create_run(tmp_path, exchange="fixed_100_50")
    extinct = create_run(tmp_path, exchange="evolvable_zero", final_population=0)
    assert np.isnan(read_summary(fixed, "random", False, "fixed_100_50",
                                 0)["mean_gene_exchange_probability_last_year"])
    assert np.isnan(read_summary(extinct, "random", False, "evolvable_zero",
                                 0)["mean_gene_exchange_fraction_last_year"])
    daily = read_daily(extinct, "random", False, "evolvable_zero", 0,
                       steps_per_day=2)
    assert np.isnan(daily.iloc[1]["trait_probability"])


def test_strict_integrity_and_partial_analysis_do_not_change_sources(tmp_path):
    source, output = tmp_path / "input", tmp_path / "output"
    folder = create_run(source)
    before = (folder / "summary.csv").read_bytes()
    with pytest.raises(ValueError, match="invalid"):
        analyze(source, output, expected_steps=4, steps_per_day=2,
                skip_plots=True)
    assert (output / "validation.csv").is_file()
    report = analyze(source, output, allow_incomplete=True,
                     expected_steps=4, steps_per_day=2, skip_plots=True)
    assert report == {"valid": 1, "invalid": 199, "figures": 0}
    assert (output / "last_year_by_condition.csv").is_file()
    assert (output / "paired_environment_contrasts.csv").is_file()
    assert (folder / "summary.csv").read_bytes() == before


def test_plot_generation_with_synthetic_partial_data(tmp_path):
    source, output = tmp_path / "input", tmp_path / "analysis"
    create_run(source)
    report = analyze(source, output, allow_incomplete=True,
                     expected_steps=4, steps_per_day=2, skip_plots=False)
    assert report["figures"] == 16
    assert len(list((output / "figures").glob("*.png"))) == 16


def test_invalid_saved_configuration_detected(tmp_path):
    folder = create_run(tmp_path)
    cfgpath = folder / "config_used.yaml"
    cfg = yaml.safe_load(cfgpath.read_text(encoding="utf-8"))
    cfg["organism"]["move_cost"] = 2.0
    cfgpath.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    check = check_run(folder, "random", False, "evolvable_zero", 0, expected_steps=4)
    assert check["status"] == "invalid"
    assert "No.10" in check["problem"]
