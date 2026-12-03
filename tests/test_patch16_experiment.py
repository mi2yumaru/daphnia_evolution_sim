"""Configuration regression tests for the 16-patch 100-run experiment."""
from copy import deepcopy

import pytest

from src.run_main_experiment import EXCHANGE, SEASONAL, SEEDS, build_config
from src.run_patch16_experiment import (
    EXPERIMENT, GEOMETRY_FIELDS, build_patch16_config, cases,
    condition_name, load_bases, validate_bases,
)
from src.simulation import Simulation


def test_100_unique_trials_and_condition_names():
    assert len(EXCHANGE) == 5
    assert len(SEASONAL) == 2
    assert len(SEEDS) == 10
    all_cases = cases()
    assert len(all_cases) == 100
    assert len(set(all_cases)) == 100
    assert len({condition_name(season, exchange)
                for season in SEASONAL for exchange in EXCHANGE}) == 10
    assert EXPERIMENT == "patch16_experiment_100"


def test_all_100_conditions_match_four_patch_except_geometry():
    default_base, patch16_base = load_bases()
    assert patch16_base["simulation"]["duration_mode"] == "years"
    assert patch16_base["simulation"]["duration_years"] == 5
    assert patch16_base["environment"]["patch_count"] == 16
    assert patch16_base["environment"]["patch_radius"] == 3.2
    for seasonal, exchange, seed in cases():
        expected = build_config(default_base, "patch4", seasonal, exchange, seed)
        actual = build_patch16_config(
            default_base, patch16_base, seasonal, exchange, seed,
        )
        assert actual["environment"]["patch_count"] == 16
        assert len(actual["environment"]["patch_centers"]) == 16
        assert actual["simulation"]["duration_years"] == 5
        assert actual["simulation"]["random_seed"] == seed
        assert actual["organism"]["paired_initialization"] is True
        assert actual["organism"]["initial_placement_mode"] == "uniform"
        assert actual["analysis"]["offspring_outcomes"]["enabled"] is True
        assert actual["analysis"]["gene_flow"]["enabled"] is True
        assert actual["gene_exchange"] == expected["gene_exchange"]
        for key in GEOMETRY_FIELDS:
            expected["environment"][key] = deepcopy(
                patch16_base["environment"][key]
            )
        assert actual == expected


def test_reject_unintended_environment_and_other_config_changes():
    default_base, patch16_base = load_bases()
    wrong = deepcopy(patch16_base)
    wrong["organism"]["move_cost"] = 2.0
    with pytest.raises(ValueError, match="organism"):
        validate_bases(default_base, wrong)
    wrong = deepcopy(patch16_base)
    wrong["environment"]["food_respawn_rate"] = 0.03
    with pytest.raises(ValueError, match="food_respawn_rate"):
        validate_bases(default_base, wrong)
    wrong = deepcopy(patch16_base)
    wrong["environment"]["patch_count"] = 15
    with pytest.raises(ValueError, match="geometry"):
        validate_bases(default_base, wrong)


def test_founder_genomes_and_positions_paired_with_four_patch():
    default_base, patch16_base = load_bases()
    original = build_config(default_base, "patch4", False, "evolvable_zero", 0)
    sixteen = build_patch16_config(
        default_base, patch16_base, False, "evolvable_zero", 0
    )
    reference_sim = Simulation(original)
    sixteen_sim = Simulation(sixteen)
    assert len(reference_sim.organisms) == len(sixteen_sim.organisms) == 100
    for four, sixteen in zip(reference_sim.organisms, sixteen_sim.organisms):
        assert (four.genome == sixteen.genome).all()
        assert (four.genome[-40:] == 0).all()
        assert (four.x, four.y, four.lifespan) == (
            sixteen.x, sixteen.y, sixteen.lifespan
        )
