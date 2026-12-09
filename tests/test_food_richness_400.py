"""Tests for the 400-run resource-regeneration sensitivity experiment."""
from copy import deepcopy

import numpy as np
import pytest
import yaml

from src.run_main_experiment import EXCHANGE, ROOT, SEASONAL, SEEDS, SPATIAL, build_config
from src.run_food_richness_400 import (
    EXPERIMENT,
    LEVELS,
    MEAN_RATES,
    SCALE_FACTORS,
    SEASONAL_PATHS,
    build_richness_config,
    cases,
    condition_name,
    seasonal_rows,
    validate_seasonal_curves,
)
from src.simulation import Simulation


@pytest.fixture(scope="module")
def base_config():
    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_count_400_unique_conditions():
    assert len(LEVELS) == 2
    assert len(SPATIAL) == 2
    assert len(SEASONAL) == 2
    assert len(EXCHANGE) == 5
    assert len(SEEDS) == 10
    selected = cases()
    assert len(selected) == len(set(selected)) == 400
    assert len({
        condition_name(level, spatial, season, exchange)
        for level, spatial, season, exchange, _ in selected
    }) == 40
    assert EXPERIMENT not in ("main_experiment_20", "patch16_experiment_100",
                              "initial_placement_300", "control_zero_no_exchange_40")
    assert cases(levels=["low"], spatial_modes=["patch4"], seasons=["constant", "seasonal"],
                 exchanges=["none"], seeds=[0]) == [
                     ("low", "patch4", False, "none", 0),
                     ("low", "patch4", True, "none", 0),
                 ]


def test_generated_curves_are_scaled_deterministically():
    validate_seasonal_curves()
    base = seasonal_rows(SEASONAL_PATHS["base"])
    assert len(base) == 365
    for level in LEVELS:
        rows = seasonal_rows(SEASONAL_PATHS[level])
        assert len(rows) == 365
        assert [int(row["day_of_year"]) for row in rows] == list(range(1, 366))
        assert [row["estimated_pzd"] for row in rows] == [
            row["estimated_pzd"] for row in base
        ]
        rates = [float(row["food_respawn_rate"]) for row in rows]
        assert sum(rates) / 365 == pytest.approx(MEAN_RATES[level], abs=1e-10)
        for before, after in zip(base, rows):
            assert float(after["food_respawn_rate"]) == pytest.approx(
                float(before["food_respawn_rate"]) * SCALE_FACTORS[level],
                abs=1e-12,
            )


def test_all_400_configs_match_baseline_except_food_regeneration(base_config):
    for level, spatial, seasonal, exchange, seed in cases():
        current = build_richness_config(
            base_config, level, spatial, seasonal, exchange, seed,
        )
        expected = build_config(base_config, spatial, seasonal, exchange, seed)
        expected["environment"]["food_respawn_rate"] = MEAN_RATES[level]
        if seasonal:
            expected["seasonal_food"]["csv_path"] = SEASONAL_PATHS[level]
        assert current == expected
        assert current["simulation"]["duration_years"] == 5
        assert current["organism"]["initial_placement_mode"] == "uniform"
        assert current["organism"]["paired_initialization"] is True


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("seasonal", [False, True])
@pytest.mark.parametrize("spatial", ["random", "patch4"])
def test_initial_food_and_founders_are_paired_with_main(
    base_config, level, seasonal, spatial,
):
    baseline = build_config(base_config, spatial, seasonal, "evolvable_zero", 0)
    richness = build_richness_config(
        base_config, level, spatial, seasonal, "evolvable_zero", 0,
    )
    sim_original = Simulation(deepcopy(baseline))
    sim_variant = Simulation(deepcopy(richness))
    assert sim_original.environment.food == sim_variant.environment.food
    assert len(sim_original.organisms) == len(sim_variant.organisms) == 100
    for original, variant in zip(sim_original.organisms, sim_variant.organisms):
        assert original.organism_id == variant.organism_id
        assert original.founder_id == variant.founder_id
        assert original.x == variant.x and original.y == variant.y
        assert original.lifespan == variant.lifespan
        assert np.array_equal(original.genome, variant.genome)
    if seasonal:
        assert sim_variant._get_food_respawn_rate(1) == pytest.approx(
            sim_original._get_food_respawn_rate(1) * SCALE_FACTORS[level],
            abs=1e-12,
        )
    else:
        assert sim_variant._get_food_respawn_rate(1) == MEAN_RATES[level]


def test_reject_accidental_base_config_changes(base_config):
    wrong = deepcopy(base_config)
    wrong["environment"]["food_energy"] = 10
    with pytest.raises(ValueError, match="Base config"):
        build_richness_config(wrong, "low", "patch4", False, "none", 0)
    with pytest.raises(ValueError, match="Unknown"):
        build_richness_config(base_config, "middle", "patch4", False, "none", 0)
