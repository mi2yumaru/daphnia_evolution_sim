"""Regression tests for the 40-run zero-initialized, no-exchange control."""
from copy import deepcopy
from pathlib import Path

import pandas as pd
import yaml

from src.run_main_experiment import SEEDS, SPATIAL, SEASONAL, build_config
from src.run_zero_exchange_control import (
    build_control_config, condition_path, complete_run
)
from src.simulation import Simulation

ROOT = Path(__file__).resolve().parents[1]


def load_base():
    with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_control_is_same_as_evolvable_zero_except_exchange_disabled():
    baseline = load_base()
    combinations = [(spatial, season, seed)
                    for spatial in SPATIAL for season in SEASONAL for seed in SEEDS]
    assert len(combinations) == 40
    for spatial, seasonal, seed in combinations:
        prior = build_config(baseline, spatial, seasonal, "evolvable_zero", seed)
        control = build_control_config(baseline, spatial, seasonal, seed)
        assert control["gene_exchange"]["enabled"] is False
        assert control["gene_exchange"]["mode"] == "evolvable"
        assert control["gene_exchange"]["initial_trait_mode"] == "zero"
        assert control["gene_exchange"]["probability"] == 0.0
        assert control["gene_exchange"]["fraction"] == 0.0
        for key in ("simulation", "environment", "seasonal_food", "organism",
                    "genetics", "behavior", "analysis"):
            assert control[key] == prior[key]
        expected = deepcopy(prior)
        expected["gene_exchange"].update(enabled=False, probability=0.0, fraction=0.0)
        assert control == expected
        assert "main_experiment_20" not in condition_path(spatial, seasonal)


def test_founder_genomes_and_coordinates_match_existing_evolvable_zero():
    base = load_base()
    original = build_config(base, "patch4", False, "evolvable_zero", 0)
    control = build_control_config(base, "patch4", False, 0)
    reference_sim = Simulation(original)
    control_sim = Simulation(control)
    assert len(reference_sim.organisms) == len(control_sim.organisms) == 100
    for old, new in zip(reference_sim.organisms, control_sim.organisms):
        assert (old.genome == new.genome).all()
        assert (new.genome[-40:] == 0).all()
        assert (old.x, old.y, old.lifespan) == (new.x, new.y, new.lifespan)


def test_complete_run_requires_five_years_and_last_year(tmp_path):
    folder = tmp_path / "seed_3"
    inner = folder / "seed_3"
    inner.mkdir(parents=True)
    (inner / "lineage.csv").write_text("individual_id\n", encoding="utf-8")
    (inner / "log.csv").write_text("step\n" + "\n".join(map(str, range(5))) + "\n", encoding="utf-8")
    (folder / "summary.csv").write_text("seed,last_year_complete\n3,True\n", encoding="utf-8")
    (folder / "summary_last_year_across_seeds.csv").write_text("metric,mean\n", encoding="utf-8")
    assert not complete_run(folder, 3)
