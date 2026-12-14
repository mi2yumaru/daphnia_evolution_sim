"""Synthetic regression tests for the read-only thesis exporter."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import export_thesis_analysis as ex


def raw_log(n=20):
    d = pd.DataFrame(0.0, index=range(n), columns=ex.RAW)
    d["step"] = np.arange(n)
    d["simulation_year"] = d.step // ex.YEAR + 1
    d["population_size"] = 100
    d["food_count"] = 50
    d["average_energy"] = 10
    d["average_gene_exchange_probability"] = .4
    return d


def test_design_has_exactly_104_unique_conditions():
    expected = {ex.MAIN: 20, ex.CONTROL: 4, ex.PATCH: 10,
                ex.PLACEMENT: 30, ex.FOOD: 40}
    all_conditions = []
    for g, n in expected.items():
        conditions = ex.conditions(g)
        assert len(conditions) == n
        all_conditions.extend(conditions)
    assert len({c.id for c in all_conditions}) == 104
    assert len({c.key for c in all_conditions}) == 104
    assert len(ex.METRICS) == len(set(ex.METRICS))


def test_ratios_of_sums_not_mean_of_step_ratios():
    d = raw_log()
    for key, values in {
        "birth_count": [1, 9],
        "gene_exchange_eligible_count": [1, 9],
        "gene_exchange_event_count": [1, 0],
        "gene_exchange_effective_count": [1, 0],
        "gene_exchange_selected_loci_count": [4, 0],
        "gene_exchange_changed_bit_count": [2, 0],
    }.items():
        d.loc[:1, key] = values
    d = ex.prepare_log(d, 20)
    step = ex.period_summary(d, 1)
    day = ex.period_summary(d, 10)
    assert step.loc[0, "gene_exchange_event_per_birth"] == 1
    assert np.isnan(step.loc[2, "gene_exchange_event_per_birth"])
    assert day.loc[0, "birth_count"] == 10
    assert day.loc[0, "gene_exchange_event_per_birth"] == pytest.approx(.1)
    assert day.loc[0, "gene_exchange_effective_per_event"] == 1
    assert day.loc[0, "gene_exchange_changed_per_selected_locus"] == .5
    assert np.isnan(day.loc[1, "gene_exchange_effective_per_event"])
    assert day.period_steps.tolist() == [10, 10]


def test_share_and_extinction_semantics():
    d = raw_log(ex.YEAR)
    d.loc[0, ["shared_food_cell_count", "shared_food_consumer_count",
              "food_consumed_count", "eat_count", "mean_consumers_per_shared_food"]] = [1, 3, 2, 4, 3]
    d.loc[ex.YEAR-1, "population_size"] = 0
    d = ex.prepare_log(d, ex.YEAR)
    assert d.loc[0, "shared_food_cell_ratio"] == .5
    assert d.loc[0, "shared_food_consumer_ratio"] == .75
    assert d.loc[1, "mean_consumers_per_shared_food"] == 0
    assert np.isnan(d.loc[1, "mean_consumers_per_shared_food_when_shared"])
    assert np.isnan(d.loc[ex.YEAR-1, "average_energy"])
    y = ex.period_summary(d, ex.YEAR).iloc[0]
    assert y.population_end == 0
    assert y.alive_steps == ex.YEAR - 1
    assert np.isnan(y.average_energy)
    assert y.mean_consumers_per_shared_food_when_shared == 3
    assert y.mean_consumers_per_shared_food == pytest.approx(3/ex.YEAR)


def test_seed_statistics_sample_sd_and_missing():
    data = pd.DataFrame({"condition": ["a"]*3, "seed": [0, 1, 2],
                         "x": [1., 3., np.nan], "y": [np.nan, 2., np.nan]})
    r = ex.across(data, ("condition",), ("x", "y")).iloc[0]
    assert r.x_mean == 2
    assert r.x_std == pytest.approx(np.sqrt(2))
    assert r.x_n == 2
    assert r.y_n == 1
    assert np.isnan(r.y_std)


def test_paired_differences_match_seed_ids_not_row_order():
    a = next(c for c in ex.conditions(ex.MAIN)
             if c.key == ("patch4", "constant", "none", .02, "uniform"))
    b = next(c for c in ex.conditions(ex.MAIN)
             if c.key == ("random", "constant", "none", .02, "uniform"))
    rows = []
    for c, seed, x in [(a, 1, 8), (a, 0, 4), (b, 0, 1), (b, 1, 2)]:
        rows.append({**c.metadata(), "seed": seed, **dict.fromkeys(ex.METRICS, float(x))})
    d = ex.paired_differences(pd.DataFrame(rows)).set_index("seed")
    assert set(d.contrast) == {"patch4_minus_random"}
    assert d.loc[0, "population_size"] == 3
    assert d.loc[1, "population_size"] == 6


def test_reject_missing_steps_and_bad_event_counts():
    d = raw_log()
    with pytest.raises(ValueError, match="incomplete"):
        ex.prepare_log(d.iloc[:-1], 20)
    d.loc[0, "gene_exchange_event_count"] = 1
    with pytest.raises(ValueError, match="violated"):
        ex.prepare_log(d, 20)


def test_source_resolution_refuses_duplicate_group(tmp_path):
    a, b = tmp_path / "moved", tmp_path / "original"
    (a / ex.MAIN).mkdir(parents=True)
    assert ex.group_source(a, b, ex.MAIN) == (a / ex.MAIN).resolve()
    (b / ex.MAIN).mkdir(parents=True)
    with pytest.raises(ValueError, match="expected one"):
        ex.group_source(a, b, ex.MAIN)


def test_failed_export_does_not_publish_or_change_source(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    raw = source / "sentinel.csv"
    raw.write_text("original", encoding="utf-8")
    dest = tmp_path / "output" / ex.MAIN

    def broken(*args):
        raise ValueError("synthetic incomplete log")

    monkeypatch.setattr(ex, "read_run", broken)
    with pytest.raises(ValueError, match="synthetic incomplete log"):
        ex.export_group(source, dest, ex.MAIN)
    assert raw.read_text(encoding="utf-8") == "original"
    assert not dest.exists()
    assert list(dest.parent.iterdir()) == []


def test_existing_export_never_overwritten(tmp_path):
    dest = tmp_path / "already"
    dest.mkdir()
    marker = dest / "sentinel.csv"
    marker.write_text("keep", encoding="utf-8")
    with pytest.raises(ValueError, match="already exists"):
        ex.export_group(tmp_path / "source", dest, ex.MAIN)
    assert marker.read_text(encoding="utf-8") == "keep"
