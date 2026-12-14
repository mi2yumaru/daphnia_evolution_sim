"""Read-only thesis export, one complete experiment group at a time.

Raw logs stay local. Output is separate and existing group outputs are never
overwritten. No inferential tests are performed here.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import shutil
import tempfile

import numpy as np
import pandas as pd
import yaml

try:
    from src.last_year_summary import MEAN_METRICS, TOTAL_METRICS, RATIO_METRICS
except ImportError:
    from last_year_summary import MEAN_METRICS, TOTAL_METRICS, RATIO_METRICS

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "results" / "experiments" / "本実験"
FALLBACK = ROOT / "results" / "experiments"
OUTPUT = ROOT / "results" / "thesis_analysis"
MAIN = "main_experiment_20"
CONTROL = "control_zero_no_exchange_40"
PATCH = "patch16_experiment_100"
PLACEMENT = "initial_placement_300"
FOOD = "food_richness_400"
DEFAULT_GROUPS = (MAIN, CONTROL, PATCH, PLACEMENT)
GROUPS = (*DEFAULT_GROUPS, FOOD)
SPATIAL = ("random", "patch4")
SEASONS = ("constant", "seasonal")
EXCHANGES = ("none", "fixed_100_50", "fixed_50_25", "evolvable_zero", "evolvable_random")
ZERO_DISABLED = "zero_initial_exchange_disabled"
SEEDS = tuple(range(10))
DAY, YEAR, STEPS = 10, 3650, 18250


@dataclass(frozen=True)
class Condition:
    group: str
    path: str
    spatial: str
    season: str
    exchange: str
    resource_rate: float = 0.02
    placement: str = "uniform"

    @property
    def key(self):
        return (self.spatial, self.season, self.exchange, self.resource_rate, self.placement)

    @property
    def id(self):
        return self.group + "/" + self.path

    def metadata(self):
        return dict(group=self.group, condition=self.id, spatial=self.spatial,
                    season=self.season, exchange=self.exchange,
                    resource_rate=self.resource_rate, placement=self.placement)


def conditions(group):
    if group == MAIN:
        return [Condition(group, f"{s}/{t}/{e}", s, t, e)
                for s, t, e in product(SPATIAL, SEASONS, EXCHANGES)]
    if group == CONTROL:
        return [Condition(group, f"{s}/{t}/{ZERO_DISABLED}", s, t, ZERO_DISABLED)
                for s, t in product(SPATIAL, SEASONS)]
    if group == PATCH:
        return [Condition(group, f"patch16/{t}/{e}", "patch16", t, e)
                for t, e in product(SEASONS, EXCHANGES)]
    if group == PLACEMENT:
        return [Condition(group, f"patch4/{p}/{t}/{e}", "patch4", t, e, placement=p)
                for p, t, e in product(("inside", "near", "far"), SEASONS, EXCHANGES)]
    if group == FOOD:
        return [Condition(group, f"{level}/{s}/{t}/{e}", s, t, e, rate)
                for (level, rate), s, t, e in product(
                    (("low", .01), ("high", .03)), SPATIAL, SEASONS, EXCHANGES)]
    raise ValueError(f"Unknown experiment group: {group}")


META = tuple(conditions(MAIN)[0].metadata())
TRAITS = ("exploration_tendency", "site_fidelity", "risk_tolerance",
          "reproduction_timing", "gene_exchange_probability", "gene_exchange_fraction")
POP_DEPENDENT = (
    "average_energy", "std_energy", "average_age", "std_age",
    "average_generation", "std_generation", "max_generation", "largest_lineage_share",
    "genetic_diversity_all", "genetic_diversity_behavior", "genetic_diversity_exchange",
    "genotype_diversity", "unique_genotype_ratio",
    *(f"{prefix}_{trait}" for trait in TRAITS for prefix in ("average", "std")),
)
COUNTS = tuple(dict.fromkeys((*TOTAL_METRICS, "age_death_count", "energy_death_count",
    "move_count", "non_move_count", "eat_count", "eat_after_move_count",
    "eat_without_move_count", "shared_food_cell_count", "shared_food_consumer_count")))
RATIOS = {key.removesuffix("_last_year"): pair for key, pair in RATIO_METRICS.items()}
DERIVED = ("shared_food_cell_ratio", "shared_food_consumer_ratio",
           "mean_consumers_per_shared_food_when_shared")
STATES = tuple(dict.fromkeys((
    *(key for key in MEAN_METRICS if key not in COUNTS),
    *POP_DEPENDENT, *DERIVED,
)))
RAW = tuple(dict.fromkeys(("step", "simulation_year", *COUNTS,
                            *(key for key in STATES if key not in DERIVED))))
METRICS = (*STATES, *COUNTS, *RATIOS, "alive_steps", "population_end", "population_min")
AUXILIARY = {
    "offspring": "offspring_outcomes_by_seed.csv",
    "gene_flow": "gene_flow_metrics_by_seed.csv",
    "lineage_founders": "lineage_strategy_all_seeds.csv",
    "gene_flow_windows": "gene_flow_by_window.csv",
    "gene_flow_edges": "gene_flow_founder_edges.csv",
    "gene_flow_founders": "gene_flow_founders.csv",
}
NESTED = {"gene_flow_windows", "gene_flow_edges", "gene_flow_founders"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ratio(n, d):
    return n / d.where(d > 0)


def check_config(cfg, c, seed):
    sim, env, org, ex = (cfg[k] for k in ("simulation", "environment", "organism", "gene_exchange"))
    require((sim["duration_mode"], sim["duration_years"], sim["days_per_year"],
             sim["steps_per_day"], sim["random_seed"]) == ("years", 5, 365, 10, seed),
            "duration/seed mismatch")
    require(env["mode"] == ("random" if c.spatial == "random" else "patch"), "spatial mismatch")
    if c.spatial != "random":
        require(env["patch_count"] == int(c.spatial[5:]), "patch count mismatch")
        require(np.isclose(env["patch_radius"], 3.2 if c.spatial == "patch16" else 7.0),
                "patch radius mismatch")
        positions = (12, 37, 62, 87) if c.spatial == "patch16" else (25, 75)
        require(sorted(map(tuple, env["patch_centers"])) == sorted(product(positions, repeat=2))
                and env["patch_radius_mode"] == "exact" and env["patch_density"] == .8
                and env["outside_respawn_fraction"] == .05, "patch geometry mismatch")
    require(np.isclose(env["food_respawn_rate"], c.resource_rate), "resource rate mismatch")
    require(cfg["seasonal_food"]["enabled"] == (c.season == "seasonal"), "season mismatch")
    if c.season == "seasonal":
        suffix = {0.01: "001", 0.02: "002", 0.03: "003"}[c.resource_rate]
        require(Path(cfg["seasonal_food"]["csv_path"]).name ==
                f"kasumigaura_sta9_food_respawn_365_mean{suffix}.csv", "seasonal curve mismatch")
    require(org["initial_placement_mode"] == c.placement and org["paired_initialization"] is True,
            "initial placement/pairing mismatch")
    for section, expected in (
        (env, dict(width=100, height=100, periodic_boundary=True, initial_food_count=500, food_energy=5)),
        (org, dict(initial_population=100, initial_energy=10, living_cost=.15, move_cost=1.,
                   reproduction_threshold=15, reproduction_cost=10, offspring_energy=5)),
        (cfg["genetics"], dict(genome_length=120, mutation_rate=.002)),
        (cfg["behavior"], dict(site_memory_steps=20, site_memory_weight=.2)),
    ):
        require(all(section[k] == v for k, v in expected.items()), "common parameter mismatch")
    evolvable = c.exchange.startswith("evolvable") or c.exchange == ZERO_DISABLED
    enabled = c.exchange not in ("none", ZERO_DISABLED)
    zero = c.exchange in ("evolvable_zero", ZERO_DISABLED)
    require(ex["mode"] == ("evolvable" if evolvable else "fixed") and ex["enabled"] == enabled
            and ex["initial_trait_mode"] == ("zero" if zero else "random"),
            "exchange setting mismatch")
    fixed = {"none": (0., 0.), ZERO_DISABLED: (0., 0.),
             "fixed_100_50": (1., .5), "fixed_50_25": (.5, .25)}
    if c.exchange in fixed:
        require((ex["probability"], ex["fraction"]) == fixed[c.exchange], "fixed exchange mismatch")
    require(cfg["analysis"]["offspring_outcomes"]["horizon_steps"] == 200 and
            cfg["analysis"]["gene_flow"]["window_steps"] == 100, "analysis horizon mismatch")


def prepare_log(raw, expected_steps=STEPS):
    require(set(RAW).issubset(raw.columns), f"missing log columns: {sorted(set(RAW)-set(raw.columns))}")
    d = raw.loc[:, list(RAW)].apply(pd.to_numeric, errors="raise").replace([np.inf, -np.inf], np.nan)
    require(np.array_equal(d.step.to_numpy(), np.arange(expected_steps)), "incomplete or unordered steps")
    require(np.array_equal(d.simulation_year.to_numpy(), d.step.to_numpy() // YEAR + 1),
            "simulation year mismatch")
    essential = ["population_size", "birth_count", "death_count", "food_count",
                 "gene_exchange_eligible_count", "gene_exchange_event_count",
                 "gene_exchange_effective_count", "gene_exchange_selected_loci_count",
                 "gene_exchange_changed_bit_count"]
    for name in essential:
        v = d[name].to_numpy()
        require(np.isfinite(v).all() and (v >= 0).all() and (v == np.floor(v)).all(),
                f"invalid count: {name}")
    b, c, x, y = (d[k] for k in ("birth_count", "gene_exchange_eligible_count",
                                  "gene_exchange_event_count", "gene_exchange_effective_count"))
    require(((y <= x) & (x <= c) & (c <= b)).all(), "Y <= X <= C <= B violated")
    require((d.gene_exchange_changed_bit_count <= d.gene_exchange_selected_loci_count).all(),
            "changed loci exceed selected loci")
    require(not (d.population_size.eq(0).cummax() & d.population_size.gt(0)).any(),
            "population recovered after extinction")
    d["shared_food_cell_ratio"] = ratio(d.shared_food_cell_count, d.food_consumed_count)
    d["shared_food_consumer_ratio"] = ratio(d.shared_food_consumer_count, d.eat_count)
    d["mean_consumers_per_shared_food_when_shared"] = d.mean_consumers_per_shared_food.where(
        d.shared_food_cell_count > 0)
    # Keep encoded traits in every exchange condition, including fixed and disabled.
    # Population-dependent metrics are undefined at extinct steps.
    d.loc[d.population_size.eq(0), list(POP_DEPENDENT)] = np.nan
    return d


def period_summary(d, width):
    """Aggregate within a seed FIRST; period counts are sums, ratios of sums."""
    require(width > 0 and len(d) % width == 0, "period does not divide run")
    g = d.groupby(d.step // width, sort=True)
    a = g[list(STATES)].mean()
    a = a.join(g[list(COUNTS)].sum(min_count=1))
    for k, (n, den) in RATIOS.items():
        a[k] = ratio(a[n], a[den])
    a["alive_steps"] = d.population_size.gt(0).groupby(d.step // width).sum()
    a["population_end"] = g.population_size.last()
    a["population_min"] = g.population_size.min()
    # For annual comparisons, exclude population-dependent states if the full
    # period was not alive. Population/flow metrics and extinction remain visible.
    if width == YEAR:
        a.loc[a.alive_steps < width, list(POP_DEPENDENT)] = np.nan
    a.index.name = "period"
    a = a.reset_index()
    a["start_step"] = a.period * width
    a["end_step"] = a.start_step + width - 1
    a["period_steps"] = width
    return a


def add_meta(df, c, seed=None):
    out = df.copy()
    for k, v in reversed(list(c.metadata().items())):
        out.insert(0, k, v)
    if seed is not None:
        require("seed" not in out or out.seed.eq(seed).all(), "auxiliary seed mismatch")
        if "seed" not in out:
            out.insert(len(META), "seed", seed)
    return out


def across(frame, keys, metrics):
    """Equal weight per seed, sample SD; NaN is missing, not zero."""
    out = frame.groupby(list(keys), dropna=False, sort=False)[list(metrics)].agg(["mean", "std", "count"])
    out.columns = [f"{k}_{'n' if stat == 'count' else stat}" for k, stat in out.columns]
    return out.reset_index()


def write_csv(frame, path, *, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, float_format="%.10g" if compact else None)


def read_run(folder, c, seed):
    config_path = folder / "config_used.yaml"
    with config_path.open(encoding="utf-8") as f:
        check_config(yaml.safe_load(f), c, seed)
    summary = pd.read_csv(folder / "summary.csv")
    require(len(summary) == 1 and int(summary.seed.iloc[0]) == seed, "summary seed mismatch")
    row = summary.iloc[0]
    require(str(row.last_year_complete).lower() in ("true", "1") and
            int(row.last_year_steps_observed) == YEAR and
            int(row.last_year_start_step) == STEPS-YEAR and
            int(row.last_year_end_step) == STEPS-1, "summary final year incomplete")
    log = folder / f"seed_{seed}" / "log.csv"
    before = log.stat()
    d = prepare_log(pd.read_csv(log, usecols=lambda key: key in RAW))
    after = log.stat()
    rates = d.food_respawn_rate.to_numpy().reshape(5, 365, 10)
    require(np.isfinite(rates).all() and np.allclose(rates, rates[:, :, :1], rtol=0, atol=1e-12)
            and np.allclose(rates, rates[:1], rtol=0, atol=1e-12)
            and np.allclose(rates.mean(axis=(1, 2)), c.resource_rate, rtol=0, atol=1e-9),
            "daily/annual resource rate mismatch")
    if c.season == "constant":
        require(np.allclose(rates, c.resource_rate, rtol=0, atol=1e-12), "constant resource rate changed")
    require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
            "log changed while being read")
    require(int(row.final_population) == int(d.population_size.iloc[-1]), "final population mismatch")
    annual = period_summary(d, YEAR)
    final = annual.iloc[-1]
    for col, value in (("mean_population_last_year", final.population_size),
                       ("total_birth_count_last_year", final.birth_count),
                       ("total_gene_exchange_event_count_last_year", final.gene_exchange_event_count),
                       ("total_gene_exchange_effective_count_last_year", final.gene_exchange_effective_count)):
        require(np.isclose(float(row[col]), value, rtol=1e-9, atol=1e-8), f"summary mismatch: {col}")
    aux = {}
    for key, filename in AUXILIARY.items():
        source = folder / f"seed_{seed}" / filename if key in NESTED else folder / filename
        table = pd.read_csv(source)
        aux[key] = add_meta(table, c, seed)
    require(len(aux["gene_flow"]) == 1, "invalid gene flow summary")
    require(len(aux["offspring"]) == 3 and aux["offspring"].birth_exchange_group.nunique() == 3
            and aux["offspring"].horizon_steps.eq(200).all(), "invalid offspring outcomes")
    require(len(aux["lineage_founders"]) == 100 and
            aux["lineage_founders"].founder_id.nunique() == 100, "invalid founder table")
    windows = aux["gene_flow_windows"]
    require(np.array_equal(windows.window_start.to_numpy(), np.arange(0, STEPS, 100)) and
            np.array_equal(windows.window_end.to_numpy(),
                           np.minimum(windows.window_start.to_numpy()+99, STEPS-1)),
            "invalid gene flow windows")
    for aux_col, window_col, raw_col in (
        ("total_births", "births", "birth_count"),
        ("exchange_events", "exchange_events", "gene_exchange_event_count"),
        ("effective_exchanges", "effective_exchanges", "gene_exchange_effective_count"),
        ("selected_loci_total", "selected_loci_total", "gene_exchange_selected_loci_count"),
        ("changed_bits_total", "changed_bits_total", "gene_exchange_changed_bit_count"),
    ):
        total = int(d[raw_col].sum())
        require(int(aux["gene_flow"][aux_col].iloc[0]) == total and
                int(windows[window_col].sum()) == total, f"gene flow total mismatch: {aux_col}")
    for col in ("survival_rate", "reproduction_rate", "mean_offspring"):
        aux["offspring"].loc[aux["offspring"].n_observed.eq(0), col] = np.nan
    validation = {**c.metadata(), "seed": seed, "status": "ok", "steps": len(d),
                  "source_folder": c.id + f"/seed_{seed}", "log_bytes": before.st_size,
                  "extinct": bool(d.population_size.iloc[-1] == 0),
                  "first_extinct_step": int(d.loc[d.population_size.eq(0), "step"].min())
                      if d.population_size.eq(0).any() else np.nan}
    return d, annual, aux, validation


def export_group(source, dest, group):
    """Build in a temporary sibling; publish only after all expected seeds pass."""
    require(not dest.exists(), f"output already exists: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{group}-", dir=dest.parent))
    yearly, validation = [], []
    aux_all = {key: [] for key in AUXILIARY}
    try:
        for c in conditions(group):
            step_frames, daily_frames = [], []
            for seed in SEEDS:
                folder = source / c.path / f"seed_{seed}"
                try:
                    d, annual, aux, valid = read_run(folder, c, seed)
                except Exception as exc:
                    raise ValueError(f"{folder}: {exc}") from exc
                validation.append(valid)
                yearly.append(add_meta(annual, c, seed))
                step_frames.append(period_summary(d, 1).assign(seed=seed))
                daily_frames.append(period_summary(d, DAY).assign(seed=seed))
                for key, frame in aux.items():
                    aux_all[key].append(frame)
                snapshot = stage / "configs" / c.path / f"seed_{seed}.yaml"
                snapshot.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / "config_used.yaml", snapshot)
            step = pd.concat(step_frames, ignore_index=True)
            daily = pd.concat(daily_frames, ignore_index=True)
            keys = ("period", "start_step", "end_step", "period_steps")
            # Local high-resolution file; no second copy of each raw seed log.
            write_csv(across(step, keys, METRICS), stage / "step" / c.path / "step_by_condition.csv.gz")
            write_csv(daily, stage / "daily_by_seed" / c.path / "daily_by_seed.csv.gz")
            # Split wide daily tables into small, independently readable metric chunks.
            stats = across(daily, keys, METRICS)
            for i in range(0, len(METRICS), 8):
                cols = [f"{m}_{stat}" for m in METRICS[i:i+8] for stat in ("mean", "std", "n")]
                write_csv(stats[[*keys, *cols]], stage / "daily_by_condition" / c.path /
                          f"metrics_{i//8+1:02d}.csv", compact=True)
            print(f"Aggregated {c.id} (10 seeds)", flush=True)
        year = pd.concat(yearly, ignore_index=True)
        write_csv(year, stage / "yearly_by_seed.csv")
        write_csv(across(year, (*META, "period", "start_step", "end_step", "period_steps"), METRICS),
                  stage / "yearly_by_condition.csv")
        last = year.loc[year.period.eq(4)].copy()
        write_csv(last, stage / "last_year_by_seed.csv")
        write_csv(across(last, META, METRICS), stage / "last_year_by_condition.csv")
        for key, frames in aux_all.items():
            table = pd.concat(frames, ignore_index=True)
            write_csv(table, stage / "auxiliary" / f"{key}_by_seed.csv")
            if key in ("offspring", "gene_flow", "gene_flow_windows"):
                extra = {"offspring": ("birth_exchange_group", "horizon_steps"),
                         "gene_flow": (), "gene_flow_windows": ("window_start", "window_end")}[key]
                metrics = [k for k in table.select_dtypes(include="number").columns
                           if k not in (*META, "seed", *extra)]
                write_csv(across(table, (*META, *extra), metrics),
                          stage / "auxiliary" / f"{key}_by_condition.csv")
        write_csv(pd.DataFrame(validation), stage / "validation.csv")
        metric_index = [{"metric": m, "daily_file": f"metrics_{i//8+1:02d}.csv",
                         "within_seed_aggregation": "sum" if m in COUNTS else
                         "ratio_of_sums" if m in RATIOS else "mean_or_state"}
                        for i, m in enumerate(METRICS)]
        write_csv(pd.DataFrame(metric_index), stage / "metric_index.csv")
        require(not dest.exists(), f"output already exists: {dest}")
        stage.rename(dest)
    finally:
        if stage.exists():
            shutil.rmtree(stage)  # only our newly-created temporary output


def paired_differences(last):
    """Match identical seed IDs and all factors except the declared contrast."""
    lookup = {c.key: c for g in GROUPS for c in conditions(g)}
    available = set(last.condition)
    by_condition = {cid: f.set_index("seed") for cid, f in last.groupby("condition")}
    pairs = []
    for key, a in lookup.items():
        if a.id not in available:
            continue
        spatial, season, exchange, rate, placement = key
        targets = []
        if spatial == "patch4":
            targets.append(("patch4_minus_random", ("random", season, exchange, rate, placement)))
        if season == "seasonal":
            targets.append(("seasonal_minus_constant", (spatial, "constant", exchange, rate, placement)))
        if exchange == "evolvable_zero":
            targets.extend((("zero_minus_random_initial", (spatial, season, "evolvable_random", rate, placement)),
                            ("evolvable_zero_minus_disabled_zero", (spatial, season, ZERO_DISABLED, rate, placement))))
        if rate != .02:
            targets.append(("low_minus_base" if rate == .01 else "high_minus_base",
                            (spatial, season, exchange, .02, placement)))
        if spatial == "patch16":
            targets.append(("patch16_minus_patch4", ("patch4", season, exchange, rate, placement)))
        if placement != "uniform":
            targets.append((placement+"_minus_uniform", (spatial, season, exchange, rate, "uniform")))
        for label, bkey in targets:
            b = lookup.get(bkey)
            if b is None or b.id not in available:
                continue
            aa, bb = by_condition[a.id], by_condition[b.id]
            require(aa.index.is_unique and bb.index.is_unique, "duplicate paired seeds")
            common = aa.index.intersection(bb.index)
            diff = aa.loc[common, list(METRICS)].subtract(bb.loc[common, list(METRICS)])
            diff = diff.reset_index().assign(contrast=label, condition_a=a.id, condition_b=b.id)
            pairs.append(diff)
    return pd.concat(pairs, ignore_index=True) if pairs else pd.DataFrame(
        columns=["contrast", "condition_a", "condition_b", "seed", *METRICS])


def refresh_combined(output):
    frames = [pd.read_csv(output / g / "last_year_by_seed.csv") for g in GROUPS
              if (output / g / "last_year_by_seed.csv").is_file()]
    if not frames:
        return
    last = pd.concat(frames, ignore_index=True)
    require(not last.duplicated(["condition", "seed"]).any(), "duplicate combined runs")
    delta = paired_differences(last)
    tables = {"last_year_by_seed.csv": last,
              "last_year_by_condition.csv": across(last, META, METRICS),
              "paired_differences_by_seed.csv": delta,
              "paired_differences_summary.csv": across(delta, ("contrast", "condition_a", "condition_b"), METRICS)
              if not delta.empty else delta}
    combined = output / "combined"
    combined.mkdir(exist_ok=True)
    for name, table in tables.items():
        temp = combined / (name + ".tmp")
        write_csv(table, temp)
        temp.replace(combined / name)


def group_source(input_root, fallback_root, group):
    paths = list(dict.fromkeys(p.resolve() for p in (input_root / group, fallback_root / group)
                               if p.is_dir()))
    require(len(paths) == 1, f"expected one source directory for {group}; found {paths}")
    return paths[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", type=Path, default=INPUT)
    p.add_argument("--fallback-root", type=Path, default=FALLBACK)
    p.add_argument("--output-root", type=Path, default=OUTPUT)
    p.add_argument("--groups", nargs="+", choices=GROUPS, default=list(DEFAULT_GROUPS))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="show planned groups without reading logs")
    mode.add_argument("--check-first", action="store_true",
                      help="check the first run of each group; write nothing")
    args = p.parse_args()
    require(len(set(args.groups)) == len(args.groups), "duplicate groups")
    out = args.output_root.resolve()
    for source in (args.input_root.resolve(), args.fallback_root.resolve()):
        require(out != source and source not in out.parents and out not in source.parents,
                "output must be separate from experiment roots")
    for group in args.groups:
        dest = out / group
        if dest.exists() and not (args.list or args.check_first):
            print(f"Skip existing export: {dest} (use a new output root to rebuild)", flush=True)
            continue
        source = group_source(args.input_root, args.fallback_root, group)
        print(f"{group}: {len(conditions(group))*len(SEEDS)} runs from {source}", flush=True)
        require(out != source and source not in out.parents and out not in source.parents,
                "output overlaps actual source directory")
        if args.check_first:
            c = conditions(group)[0]
            _, _, _, info = read_run(source / c.path / "seed_0", c, 0)
            print(f"CHECK OK: {info}", flush=True)
        elif not args.list:
            export_group(source, dest, group)
    if not (args.list or args.check_first):
        refresh_combined(out)
        sizes, detail = [], []
        for g in (*GROUPS, "combined"):
            files = [f for f in (out / g).rglob("*") if f.is_file()]
            if files:
                sizes.append({"group": g, "files": len(files), "bytes": sum(f.stat().st_size for f in files)})
                categories = {}
                for f in files:
                    parts = f.relative_to(out / g).parts
                    category = "/".join(parts[:2]) if parts[0] == "auxiliary" else parts[0]
                    row = categories.setdefault(category, {"group": g, "category": category, "files": 0, "bytes": 0})
                    row["files"] += 1
                    row["bytes"] += f.stat().st_size
                detail.extend(categories.values())
        write_csv(pd.DataFrame(sizes), out / "output_sizes.csv")
        write_csv(pd.DataFrame(detail), out / "output_sizes_by_type.csv")
        print(f"Export completed: {out}", flush=True)


if __name__ == "__main__":
    main()
