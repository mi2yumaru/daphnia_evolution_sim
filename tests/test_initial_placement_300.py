"""Tests for the 300-trial four-patch founder-position experiment."""
from copy import deepcopy

import numpy as np
import pytest
import yaml

from src.run_main_experiment import ROOT, EXCHANGE, SEASONAL, SEEDS, build_config
from src.run_initial_placement_300 import (
    EXPERIMENT, PLACEMENTS, build_placement_config, cases, condition_path,
)
from src.initial_placement import initial_placement_candidates, resolve_initial_placement_distances
from src.simulation import Simulation


@pytest.fixture(scope="module")
def default_config():
    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_300_distinct_trials():
    assert PLACEMENTS == ("inside", "near", "far")
    assert len(EXCHANGE) == 5
    assert len(SEASONAL) == 2
    assert len(SEEDS) == 10
    assert len(cases()) == 300
    assert len(set(cases())) == 300
    assert len({condition_path(p, s, e) for p in PLACEMENTS
                for s in SEASONAL for e in EXCHANGE}) == 30
    assert EXPERIMENT != "main_experiment_20"


@pytest.mark.parametrize("placement", PLACEMENTS)
def test_conditions_only_differ_from_uniform_in_placement(default_config, placement):
    for seasonal in SEASONAL:
        for exchange in EXCHANGE:
            for seed in SEEDS:
                uniform = build_config(default_config, "patch4", seasonal, exchange, seed)
                controlled = build_placement_config(default_config, placement, seasonal, exchange, seed)
                expected = deepcopy(uniform)
                expected["organism"]["initial_placement_mode"] = placement
                assert expected == controlled
                assert controlled["simulation"]["duration_years"] == 5


@pytest.mark.parametrize("placement", PLACEMENTS)
@pytest.mark.parametrize("exchange", ("evolvable_zero", "evolvable_random", "none"))
def test_paired_initialization_matches_genomes_lifespans_food_and_global_rng(
    default_config, placement, exchange
):
    base = build_config(default_config, "patch4", False, exchange, seed=0)
    changed = build_placement_config(default_config, placement, False, exchange, seed=0)

    uniform = Simulation(base)
    uniform_global_rng = np.random.get_state()
    controlled = Simulation(changed)
    controlled_global_rng = np.random.get_state()

    # Positions, and only positions, are deliberately changed at initialization.
    assert len(uniform.organisms) == len(controlled.organisms) == 100
    assert len(uniform.environment.food) == len(controlled.environment.food) == 500
    assert uniform.environment.food == controlled.environment.food
    for left, right in zip(uniform.organisms, controlled.organisms):
        assert left.organism_id == right.organism_id
        assert left.founder_id == right.founder_id
        assert left.age == right.age
        assert left.lifespan == right.lifespan
        assert left.energy == right.energy
        assert np.array_equal(left.genome, right.genome)
        if exchange == "evolvable_zero":
            assert np.count_nonzero(left.genome[-40:]) == 0

    assert uniform_global_rng[0] == controlled_global_rng[0]
    assert np.array_equal(uniform_global_rng[1], controlled_global_rng[1])
    assert uniform_global_rng[2:] == controlled_global_rng[2:]

    env = controlled.environment
    near, far = resolve_initial_placement_distances(
        changed["organism"], env.patch_centers, env.width, env.height, env.periodic_boundary,
    )
    candidate_cells = set(initial_placement_candidates(
        env.width, env.height, set(env._get_patch_cells()),
        placement, near, far, env.periodic_boundary
    ))
    assert candidate_cells
    assert all((o.x, o.y) in candidate_cells for o in controlled.organisms)


def test_legacy_unpaired_initialization_not_changed(default_config):
    cfg = build_config(default_config, "patch4", False, "none", 0)
    cfg["organism"]["paired_initialization"] = False
    controlled = deepcopy(cfg)
    controlled["organism"]["initial_placement_mode"] = "inside"
    sim = Simulation(controlled)
    assert len(sim.organisms) == 100


def test_unknown_placement_is_rejected(default_config):
    with pytest.raises(ValueError, match="Unsupported"):
        build_placement_config(default_config, "uniform", False, "none", 0)
