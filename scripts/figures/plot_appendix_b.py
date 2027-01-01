"""Appendix B: reproduce the five selected thesis figures from existing exports.

Run this script from the repository root. No simulation, raw lineage logs, or
additional dependencies beyond numpy, pandas, matplotlib are needed.

    python scripts/figures/plot_appendix_b.py
    python scripts/figures/plot_appendix_b.py --input-dir PATH --output-dir PATH

Inputs (under --input-dir, default: data/thesis_inputs or legacy repository root):
  section6_6_data.zip (member section6_6_lineage_founders_by_seed.csv)
    or the extracted member as a regular CSV;
  section6_5_offspring_by_seed.csv.gz;
  section6_5_offspring_trait_bins.csv.gz;
  main_experiment_20.zip (member main_experiment_20/last_year_by_seed.csv)
    or results/thesis_analysis/main_experiment_20/last_year_by_seed.csv,
    or main_experiment_20/last_year_by_seed.csv.
  --main-last-year may explicitly specify the final-year CSV (not a ZIP).

Output: PNG (300 dpi), vector PDF, CSV tables and a validation JSON, only in
results/thesis_figures/appendix_b by default. Only these named outputs are
overwritten on rerun; input data and other thesis figures are never modified.
"""
from __future__ import annotations

import argparse
from itertools import product
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator, FormatStrFormatter, FuncFormatter

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
ENV = list(product(("random", "patch4"), ("constant", "seasonal")))
EN = ["Random-C", "Random-S", "4P-C", "4P-S"]
SHORT = ["R-C", "R-S", "4P-C", "4P-S"]
COL = ["#397DB8", "#397DB8", "#40834E", "#40834E"]
MARK = ["o", "s", "o", "s"]
EX = ["none", "fixed_100_50", "fixed_50_25", "evolvable_zero", "evolvable_random"]
ENABLED = EX[1:]
ZERO = "zero_initial_exchange_disabled"
EX_LABELS = ["Fixed high", "Fixed mid", "Evol. 0", "Evol. R"]
REGIMES = [
    ("Random initial", "evolvable_random", "none"),
    ("Zero initial", "evolvable_zero", ZERO),
]
GROUP = ["no_exchange", "exchange_no_change", "effective_exchange"]
REFERENCES = [("no_exchange", "No exchange", "no_exchange"),
              ("exchange_no_change", "Non-effective exchange", "non_effective")]
BT = ["exploration_tendency", "site_fidelity", "risk_tolerance", "reproduction_timing"]
BTL = ["Exploration", "Site fidelity", "Risk tolerance", "Reproduction timing"]
XT = ["gene_exchange_probability", "gene_exchange_fraction"]
XTL = ["Exchange probability", "Exchange fraction"]
TRAITS = XT + BT
K = ["spatial", "season", "exchange", "seed"]
G = K[:-1]
BK = K + ["birth_exchange_group"]
CC = ["n_observed", "n_survived", "n_reproduced", "total_offspring"]
BIRTH_TRAITS = ["birth_" + t + "_mean" for t in TRAITS]
VM = ["population", "active_lineages", "largest_share", "mean_pp",
      "within_var_pp2", "between_var_pp2", "total_var_pp2", "total_sd_pp",
      "between_share_pct"]
METRICS = ["survival_pct", "offspring_per_birth", "reproduction_pct"]
MAIN_N = 30
MIN_SEEDS = 8
SENSITIVITY = (10, MAIN_N, 50, 100)
WITHIN_COLOR, BETWEEN_COLOR = "#7199B9", "#C5874E"


def require(ok, message):
    if not bool(ok):
        raise ValueError(message)


def expected(exchanges):
    return {(s, t, e, seed) for (s, t), e, seed in product(ENV, exchanges, range(10))}


def keyed(df, columns):
    return set(df[columns].itertuples(index=False, name=None))


def validate_counts(df, columns, label):
    a = df[columns].to_numpy(dtype=float)
    require(np.isfinite(a).all() and (a >= 0).all() and (a == np.floor(a)).all(),
            f"{label}: invalid integer counts")


def same_counts(a, b, key, label):
    a, b = a.set_index(key).sort_index(), b.set_index(key).sort_index()
    require(a.index.is_unique and b.index.is_unique and a.index.equals(b.index),
            f"{label}: key mismatch")
    require(np.array_equal(a[CC].to_numpy(), b[CC].to_numpy()), f"{label}: count mismatch")


def stats(df, keys, metrics):
    d = df.groupby(keys, observed=True)[metrics].agg(["mean", "std", "count"])
    d.columns = ["_".join(x) for x in d.columns]
    return d.reset_index()


def delta_stats(df, keys):
    return (df.groupby(keys, observed=True, dropna=False).delta
            .agg(mean="mean", std="std", n="count",
                 positive=lambda s: (s > 1e-10).sum(),
                 negative=lambda s: (s < -1e-10).sum())
            .reset_index())


def read_csv(path):
    if not path.is_file():
        raise FileNotFoundError(f"Missing input: {path}")
    print(f"Reading: {path}", flush=True)
    return pd.read_csv(path)


def read_member(path, member):
    if not path.is_file():
        raise FileNotFoundError(f"Missing input: {path}")
    print(f"Reading: {path} / {member}", flush=True)
    with zipfile.ZipFile(path) as z, z.open(member) as f:
        return pd.read_csv(f)


def read_lineages(input_dir):
    member = "section6_6_lineage_founders_by_seed.csv"
    if (input_dir / "section6_6_data.zip").is_file():
        return read_member(input_dir / "section6_6_data.zip", member)
    return read_csv(input_dir / member)


def read_main(input_dir, explicit):
    if explicit is not None:
        result = read_csv(explicit)
    elif (input_dir / "main_experiment_20.zip").is_file():
        result = read_member(input_dir / "main_experiment_20.zip",
                             "main_experiment_20/last_year_by_seed.csv")
    else:
        paths = [
            input_dir / "results/thesis_analysis/main_experiment_20/last_year_by_seed.csv",
            input_dir / "main_experiment_20/last_year_by_seed.csv",
            ROOT / "results/thesis_analysis/main_experiment_20/last_year_by_seed.csv",
        ]
        path = next((p for p in paths if p.is_file()), None)
        if path is None:
            raise FileNotFoundError("Missing main-experiment last_year_by_seed.csv. "
                                    "Supply --main-last-year PATH or main_experiment_20.zip.")
        result = read_csv(path)
    if "season" not in result and "seasonal" in result:
        result = result.rename(columns={"seasonal": "season"})

    if "final_population" not in result and "population_end" in result:
        result = result.rename(columns={"population_end": "final_population"})

    return result


def b1_analysis(lin, main):
    """Each founder-lineage SD is a population SD (ddof=0; runner.py)."""
    require(keyed(lin, K) == expected(EX + [ZERO]), "Lineage trial coverage")
    require(len(lin) == 24000 and not lin.duplicated(K + ["founder_id"]).any()
            and lin.groupby(K).size().eq(100).all(), "Expected 100 founder rows per run")
    validate_counts(lin, ["final_alive_count"], "Lineages")
    require(lin.is_extinct.eq(lin.final_alive_count.eq(0)).all(), "Extinction inconsistency")
    totals = (lin.groupby(K)
              .agg(N=("final_alive_count", "sum"), share=("final_lineage_share", "sum"))
              .reset_index())
    require(totals.N.gt(0).all() and np.allclose(totals.share, 1), "Invalid lineage shares")
    require(keyed(main, K) == expected(EX) and not main.duplicated(K).any(), "Main trial coverage")
    merged = totals.merge(main[K + ["final_population"]], on=K, validate="one_to_one")
    require(len(merged) == 200 and merged.N.eq(merged.final_population).all(),
            "Final population does not match main experiment")
    live = lin[lin.final_alive_count.gt(0)].copy()
    require(np.allclose(live.final_lineage_share,
                        live.final_alive_count / live.groupby(K).final_alive_count.transform("sum")),
            "Lineage population shares mismatch")

    rows = []
    for keys, d in live.groupby(K, observed=True):
        n = d.final_alive_count.to_numpy()
        w = n / n.sum()
        for trait in TRAITS:
            # Multiply normalized trait values by 100: variances are in pp^2.
            mu = d["final_mean_" + trait].to_numpy() * 100
            sd = d["final_std_" + trait].to_numpy() * 100
            require(np.isfinite(mu).all() and np.isfinite(sd).all() and (sd >= 0).all(),
                    f"Invalid lineage statistics: {keys}/{trait}")
            overall = np.dot(w, mu)
            within = np.dot(w, sd**2)
            between = np.dot(w, (mu - overall)**2)
            total = within + between
            require(np.isclose(total, np.dot(w, sd**2 + mu**2) - overall**2,
                               rtol=1e-10, atol=1e-9), "Variance decomposition mismatch")
            rows.append(dict(zip(K, keys), trait=trait, population=n.sum(),
                             active_lineages=len(n), largest_share=w.max(), mean_pp=overall,
                             within_var_pp2=within, between_var_pp2=between,
                             total_var_pp2=total, total_sd_pp=total**.5,
                             between_share_pct=100*between/total if total > 1e-12 else np.nan))
    v = pd.DataFrame(rows)
    selected = v[v.trait.isin(XT) & v.exchange.isin([x for r in REGIMES for x in r[1:]])]
    require(len(selected) == 320 and selected.between_share_pct.notna().all(),
            "Missing variance or undefined share in selected B.1 comparisons")
    vs = stats(v, G + ["trait"], VM)
    pairs = []
    for label, col, levels in [
        ("4P_minus_R", "spatial", ("patch4", "random")),
        ("enabled_R_minus_disabled_R", "exchange", ("evolvable_random", "none")),
        ("enabled_0_minus_disabled_0", "exchange", ("evolvable_zero", ZERO)),
    ]:
        idx = [x for x in K + ["trait"] if x != col]
        a = v[v[col] == levels[0]].set_index(idx).sort_index()
        b = v[v[col] == levels[1]].set_index(idx).sort_index()
        require(a.index.is_unique and a.index.equals(b.index), f"Unmatched B.1 pair: {label}")
        for metric in VM:
            d = (a[metric] - b[metric]).rename("delta").reset_index()
            pairs.append(d.assign(contrast=label, metric=metric))
    p = pd.concat(pairs, ignore_index=True)
    ps = delta_stats(p, ["contrast", "spatial", "season", "exchange", "trait", "metric"])
    tables = {"b1_by_seed": v, "b1_by_condition": vs,
              "b1_paired_by_seed": p, "b1_paired_summary": ps}
    report = dict(lineage_runs=len(totals), main_final_population_matched=len(merged),
                  variance_identity_checked=len(v), percent_share_undefined=int(v.between_share_pct.isna().sum()))
    return tables, report


def b2_analysis(birth, bins):
    full = birth[(birth.horizon_steps == 200) & (birth.cohort == "full_horizon")
                 & (birth.stratum == "all")].copy()
    expected_groups = {k + (g,) for k, g in product(expected(EX), GROUP)}
    require(not full.duplicated(BK).any() and keyed(full, BK) == expected_groups,
            "Full H200 cohort coverage")
    validate_counts(full, CC, "Full H200")
    validate_counts(bins, CC, "Trait bins")
    for d in (full, bins):
        require(d.n_survived.le(d.n_observed).all() and d.n_reproduced.le(d.n_observed).all()
                and d.total_offspring.ge(d.n_reproduced).all(), "Invalid outcome count order")
    require(bins.n_observed.gt(0).all() and bins.horizon_steps.eq(200).all()
            and not bins.duplicated(BK + ["trait", "trait_value", "horizon_steps"]).any()
            and set(bins.trait) == set(TRAITS), "Invalid H200 trait bins")
    require(bins.trait_value.between(0, 1).all()
            and bins.loc[bins.trait.eq(XT[1]), "trait_value"].le(.5).all(),
            "Trait values out of range")

    # Cross-check all six exact trait exports, including exchange-disabled runs.
    observed = full[full.n_observed.gt(0)]
    agg = bins.groupby(BK + ["trait"])[CC].sum().reset_index()
    ref = observed[BK + CC].merge(pd.DataFrame({"trait": TRAITS}), how="cross")
    same_counts(agg, ref, BK + ["trait"], "H200 exact trait bins vs all")
    mean_errors = []
    for t in TRAITS:
        x = bins[bins.trait == t].assign(weighted=lambda d: d.n_observed*d.trait_value)
        z = x.groupby(BK).agg(weighted=("weighted", "sum"), n=("n_observed", "sum"))
        f = observed.set_index(BK)["birth_"+t+"_mean"].sort_index()
        calc = (z.weighted / z.n).sort_index()
        require(calc.index.equals(f.index) and np.allclose(calc, f, rtol=0, atol=1e-8),
                f"Exact bins do not reconstruct birth trait mean: {t}")
        mean_errors.append(float((calc-f).abs().max()))

    full = full[full.exchange.isin(ENABLED)].copy()
    require(len(full) == 480 and full.n_observed.gt(0).all(), "Missing active birth groups")
    yr = birth[(birth.horizon_steps == 200) & (birth.cohort == "full_horizon")
               & (birth.stratum == "year_phase") & birth.exchange.isin(ENABLED)].copy()
    sk = K + ["birth_year", "supply_phase"]
    target_strata = {
        key + (y, ph, g)
        for key in expected(ENABLED)
        for y in range(1, 6)
        for ph in (("constant",) if key[1] == "constant" else ("low", "middle", "high"))
        for g in GROUP
    }
    require(not yr.duplicated(sk+["birth_exchange_group"]).any()
            and keyed(yr, sk+["birth_exchange_group"]) == target_strata
            and yr.n_observed.gt(0).all(), "Missing birth year/phase stratum")
    validate_counts(yr, CC, "H200 strata")
    same_counts(yr.groupby(BK)[CC].sum().reset_index(), full, BK, "H200 year/phase vs all")
    bc = ["birth_"+t+"_mean" for t in BT]
    require(np.isfinite(yr[bc].to_numpy()).all(), "Missing birth trait means")
    # Common weights are pooled across birth groups WITHIN each trial only.
    yr["w"] = yr.groupby(sk).n_observed.transform("sum")
    den = yr.drop_duplicates(sk).groupby(K).w.sum().rename("den")
    yr = yr.merge(den, on=K, validate="many_to_one")
    yr["w"] /= yr.den
    require(np.allclose(yr.groupby(BK).w.sum(), 1), "Invalid standardization weights")
    for c in bc:
        yr[c] *= yr.w
    a = yr.groupby(BK)[bc].sum().reset_index().assign(method="year_phase_standardized")
    b = full[BK+bc].assign(method="unadjusted")
    bg = pd.concat([b, a], ignore_index=True).melt(
        id_vars=BK+["method"], value_vars=bc, var_name="trait", value_name="mean_trait")
    bg["trait"] = bg.trait.str.removeprefix("birth_").str.removesuffix("_mean")
    bgs = stats(bg, G+["trait", "method", "birth_exchange_group"], ["mean_trait"])
    p = bg.pivot(index=K+["trait", "method"], columns="birth_exchange_group",
                 values="mean_trait").reset_index()
    diffs = []
    for ref_group, _, _ in REFERENCES:
        d = p[K+["trait", "method"]].copy()
        d["delta"] = p.effective_exchange - p[ref_group]
        diffs.append(d.assign(contrast="effective_minus_"+ref_group))
    bp = pd.concat(diffs, ignore_index=True)
    bps = delta_stats(bp, G+["trait", "method", "contrast"])
    require(bps.n.eq(10).all(), "B.2 trait differences: expected ten seeds per condition")

    # Exact discrete trait values. Compare all three groups in the SAME trials.
    # A threshold is applied separately to each of the three birth groups.
    bins = bins[bins.exchange.isin(ENABLED) & bins.trait.isin(BT)].copy()
    bins["survival_pct"] = 100*bins.n_survived / bins.n_observed
    bins["offspring_per_birth"] = bins.total_offspring / bins.n_observed
    bins["reproduction_pct"] = 100*bins.n_reproduced / bins.n_observed
    ix = K+["trait", "trait_value"]
    env_trait = ["spatial", "season", "trait", "trait_value"]
    counts = bins.pivot(index=ix, columns="birth_exchange_group", values="n_observed").reset_index()
    support, conds, pooled, contrasts = [], [], [], []
    primary = None
    for threshold in SENSITIVITY:
        valid = counts.loc[counts[GROUP].ge(threshold).all(axis=1), ix]
        q = bins.merge(valid, on=ix, validate="many_to_one")
        # Include an environment/trait/value only when each of the four active
        # exchange conditions has at least 8 eligible seeds. This rule is fixed.
        n = q.groupby(env_trait+["exchange"]).seed.nunique().rename("n_seed").reset_index()
        eligible = n[n.n_seed.ge(MIN_SEEDS)].groupby(env_trait).exchange.nunique()
        keys = eligible[eligible.eq(len(ENABLED))].reset_index()[env_trait]
        pool = q.merge(keys, on=env_trait, validate="many_to_one")
        if threshold == MAIN_N:
            primary = pool.copy()
        conds.append(stats(q, G+["trait", "trait_value", "birth_exchange_group"],
                           METRICS+["n_observed"]).assign(min_births=threshold))
        pooled.append(stats(pool, env_trait+["birth_exchange_group"],
                            METRICS+["n_observed"]).assign(min_births=threshold))
        sup = (pool[ix].drop_duplicates().groupby(env_trait).size().rename("n_trials")
               .reset_index())
        support.append(sup.assign(min_births=threshold))
        p = pool.pivot(index=ix, columns="birth_exchange_group", values=METRICS)
        for ref_group, _, _ in REFERENCES:
            for metric in METRICS:
                d = (p[(metric, "effective_exchange")] - p[(metric, ref_group)]).rename("delta").reset_index()
                contrasts.append(d.assign(metric=metric, contrast="effective_minus_"+ref_group,
                                          min_births=threshold))
    require(primary is not None and len(primary) > 0, "No eligible primary H200 trait values")
    cs, bs, sup, cont = [pd.concat(x, ignore_index=True) for x in (conds, pooled, support, contrasts)]
    conts = delta_stats(cont, ["min_births"]+env_trait+["metric", "contrast"])
    require(sup.n_trials.between(MIN_SEEDS*len(ENABLED), 10*len(ENABLED)).all(),
            "Trait values: eligible trial count error")
    # Summaries for all four traits, including both traits not printed in figures.
    # These are counts of environment/trait/value summaries, NOT independent trials.
    signs = (conts.groupby(["min_births", "spatial", "season", "trait", "metric", "contrast"])
             .agg(n_values=("mean", "size"),
                  positive_values=("mean", lambda x: (x > 1e-10).sum()),
                  negative_values=("mean", lambda x: (x < -1e-10).sum()))
             .reset_index())
    signs["zero_values"] = signs.n_values - signs.positive_values - signs.negative_values
    tables = {"b2_birth_traits_by_seed": bg, "b2_birth_traits_by_condition": bgs,
              "b2_birth_trait_differences_by_seed": bp, "b2_birth_trait_differences_by_condition": bps,
              "b2_trait_value_condition_summary": cs, "b2_trait_value_pooled_summary": bs,
              "b2_trait_value_support": sup, "b2_trait_value_paired_by_seed": cont,
              "b2_trait_value_paired_summary": conts, "b2_trait_value_eligible_by_seed_n30": primary,
              "b2_trait_value_sign_counts": signs}
    report = dict(main_offspring_runs=len(full)//3, all_trait_count_combinations_checked=len(agg),
                  max_trait_mean_error=max(mean_errors), year_phase_strata_count=yr.groupby(sk).ngroups,
                  bin_min_observed_primary=MAIN_N, minimum_seeds_per_exchange_condition=MIN_SEEDS,
                  primary_environment_trait_value_combinations=int(sup.min_births.eq(MAIN_N).sum()),
                  horizon_steps=200)
    return tables, report


def setup_plot():
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
        "font.size": 11, "axes.titlesize": 13, "axes.labelsize": 12,
        "xtick.labelsize": 10.5, "ytick.labelsize": 10.5, "legend.fontsize": 11,
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "pdf.fonttype": 42, "savefig.dpi": 300,
    })


def style(ax, zero=False):
    ax.grid(axis="y", ls="--", alpha=.32)
    if zero:
        ax.axhline(0, color="#222222", lw=.9, zorder=1)


def save_fig(fig, output, name):
    for ext in ("png", "pdf"):
        path = output / f"{name}.{ext}"
        fig.savefig(path, bbox_inches="tight", facecolor="white", dpi=300)
        print(f"Saved: {path}", flush=True)
    plt.close(fig)


def env_handles():
    return [Line2D([], [], color=COL[j], ls="--" if j % 2 == 0 else "-",
                   marker=MARK[j], markerfacecolor="white" if j % 2 == 0 else COL[j],
                   label=EN[j], lw=1.5, ms=6) for j in range(4)]


def variance_figure(summary, share, output):
    """Identical condition layout for absolute variance and between share."""
    fig, axs = plt.subplots(2, 2, figsize=(11.5, 7.8), sharey="row")
    positions = np.array([0, 1, 2, 3, 5, 6, 7, 8])
    for i, (t, tl) in enumerate(zip(XT, XTL)):
        for j, (initial, e1, e2) in enumerate(REGIMES):
            ax = axs[i, j]
            indexes = [(s, se, e) for e in (e1, e2) for s, se in ENV]
            q = summary[summary.trait.eq(t)].set_index(G).loc[indexes]
            require(q.total_var_pp2_count.eq(10).all(), "Expected ten B.1 seeds per bar")
            if share:
                y, sd = q.between_share_pct_mean, q.between_share_pct_std
                ax.bar(positions, y, color=BETWEEN_COLOR, edgecolor="white", width=.78, zorder=2)
            else:
                y, sd = q.total_var_pp2_mean, q.total_var_pp2_std
                ax.bar(positions, q.within_var_pp2_mean, color=WITHIN_COLOR, width=.78,
                       edgecolor="white", zorder=2)
                ax.bar(positions, q.between_var_pp2_mean, bottom=q.within_var_pp2_mean,
                       color=BETWEEN_COLOR, width=.78, edgecolor="white", zorder=2)
            ax.errorbar(positions, y, yerr=sd, fmt="none", ecolor="#333333",
                        capsize=3, lw=1.05, zorder=3)
            ax.set_xticks(positions, SHORT*2)
            ax.set_xlim(-.7, 8.7)
            ax.axvline(4, color=".72", lw=.85)
            ax.set_title(f"({chr(97+2*i+j)}) {tl} – {initial}", loc="left")
            # Wide group labels below ticks make initial state and exchange treatment unambiguous.
            ax.text(1.5, -.20, "Evolvable", transform=ax.get_xaxis_transform(),
                    ha="center", va="top", fontsize=11)
            ax.text(6.5, -.20, "Exchange disabled", transform=ax.get_xaxis_transform(),
                    ha="center", va="top", fontsize=11)
            if j == 0:
                ax.set_ylabel("Between-lineage share (%)" if share else "Variance (pp²)")
            related = summary[summary.trait.eq(t) & summary.exchange.isin(
                [e for r in REGIMES for e in r[1:]])]
            val = related.between_share_pct_mean if share else related.total_var_pp2_mean
            err = related.between_share_pct_std if share else related.total_var_pp2_std
            # SD is descriptive (not a CI), and may extend outside physical bounds.
            ax.set_ylim(min(0, float((val-err).min()) - 2),
                        max(105 if share else 0, float((val+err).max()) * 1.10))
            style(ax, zero=share)
    handles = ([Patch(facecolor=BETWEEN_COLOR, label="Between-lineage share")] if share
               else [Patch(facecolor=WITHIN_COLOR, label="Within lineages"),
                     Patch(facecolor=BETWEEN_COLOR, label="Between lineages")])
    handles.append(Line2D([], [], marker="|", markersize=12, ls="none", color="#333333",
                          label="SD across seeds" if share else "SD of total variance"))
    fig.legend(handles=handles, loc="lower center", ncol=len(handles), frameon=False,
               bbox_to_anchor=(.5, .014))
    fig.subplots_adjust(left=.10, right=.98, top=.95, bottom=.17, wspace=.16, hspace=.60)
    save_fig(fig, output, "appendix_b1_between_lineage_share" if share else "appendix_b1_variance_components")


def birth_traits_figure(summary, output):
    """All four behavioral traits, all four exchange-enabled conditions."""
    fig, axs = plt.subplots(4, 2, figsize=(11.2, 10.2), sharex=True, sharey="row")
    d = summary[summary.method.eq("year_phase_standardized")]
    # All four traits have the same normalized scale; use identical y limits.
    magnitude = np.max(np.abs(np.r_[d["mean"]-d["std"], d["mean"]+d["std"]]))
    bound = max(.05, np.ceil(magnitude/.05)*.05)
    for i, (t, tl) in enumerate(zip(BT, BTL)):
        for c, (ref, label, _) in enumerate(REFERENCES):
            ax = axs[i, c]
            selected = d[d.trait.eq(t) & d.contrast.eq("effective_minus_"+ref)]
            for j, (sp, se) in enumerate(ENV):
                q = selected[selected.spatial.eq(sp) & selected.season.eq(se)].set_index("exchange").loc[ENABLED]
                x = np.arange(4)+(j-1.5)*.15
                ax.errorbar(x, q["mean"], yerr=q["std"], ls="none", marker=MARK[j],
                            color=COL[j], markerfacecolor="white" if j % 2 == 0 else COL[j],
                            capsize=2.6, ms=5, lw=1.25)
            ax.set_title(f"({chr(97+2*i+c)}) {tl}", loc="left")
            ax.set_xlim(-.45, 3.45)
            ax.set_xticks(range(4), EX_LABELS)
            ax.set_ylim(-bound, bound)
            ax.set_yticks(np.linspace(-bound, bound, 7))
            ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))
            if c == 0:
                ax.set_ylabel("Trait difference")
            if i == 3:
                ax.set_xlabel("Exchange condition")
            style(ax, True)
    # Column labels avoid repeating long contrast descriptors in every panel.
    fig.text(.29, .982, "Effective − no exchange", ha="center", va="top", fontsize=13)
    fig.text(.75, .982, "Effective − non-effective", ha="center", va="top", fontsize=13)
    handles = env_handles()
    for handle in handles:
        handle.set_linestyle("none")
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(.5, .013))
    fig.subplots_adjust(left=.105, right=.985, top=.93, bottom=.10, wspace=.15, hspace=.42)
    save_fig(fig, output, "appendix_b2_birth_trait_differences")


def outcomes_figure(summary, ref, label, suffix, output):
    """Show paired differences by exact birth trait value; no unsupported interpolation."""
    both = summary[summary.min_births.eq(MAIN_N) &
                   summary.trait.isin([BT[0], BT[3]])]
    selected = both[both.contrast.eq("effective_minus_"+ref)]
    fig, axs = plt.subplots(2, 2, figsize=(11.2, 7.1), sharex="col", sharey="row")
    for i, (metric, ylabel, title) in enumerate([
        ("survival_pct", "Difference (pp)", "Survival at H200"),
        ("offspring_per_birth", "Difference (offspring)", "Offspring by H200"),
    ]):
        for c, trait in enumerate((BT[0], BT[3])):
            ax = axs[i, c]
            q = selected[selected.trait.eq(trait) & selected.metric.eq(metric)]
            require(len(q) > 0, f"No eligible trait values: {trait}/{metric}")
            # Full discrete grid keeps missing intervening trait values as gaps,
            # rather than joining points across unobserved levels.
            lo, hi = q.trait_value.min(), q.trait_value.max()
            levels = np.round(np.arange(lo, hi+.00001, .05), 6)
            require(q.trait_value.isin(levels).all(), f"Unexpected trait-value grid: {trait}")
            for j, (sp, se) in enumerate(ENV):
                v = q[q.spatial.eq(sp) & q.season.eq(se)].set_index("trait_value").reindex(levels)
                # Small horizontal offsets for readability; data values are unchanged.
                x = levels+(j-1.5)*.004
                ax.errorbar(x, v["mean"], yerr=v["std"], color=COL[j], marker=MARK[j],
                            markerfacecolor="white" if j % 2 == 0 else COL[j],
                            ls="--" if j % 2 == 0 else "-", capsize=2.5, ms=5,
                            lw=1.2)
            ax.set_title(f"({chr(97+2*i+c)}) {BTL[BT.index(trait)]} – {title}", loc="left")
            ax.set_xlim(lo-.025, hi+.025)
            spacing = .05 if hi-lo <= .3 else .1
            ax.set_xticks(np.round(np.arange(np.ceil(lo/spacing-1e-8)*spacing, hi+1e-8, spacing), 3))
            ax.xaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{0.0 if abs(x)<1e-10 else x:.2f}"))
            same_metric = both[both.metric.eq(metric)]
            low = min(0, float((same_metric["mean"]-same_metric["std"]).min()))
            high = max(0, float((same_metric["mean"]+same_metric["std"]).max()))
            padding = (high-low)*.05
            ax.set_ylim(low-padding, high+padding)
            ax.yaxis.set_major_locator(MaxNLocator(5))
            if c == 0:
                ax.set_ylabel(ylabel)
            if i == 1:
                ax.set_xlabel(BTL[BT.index(trait)])
            style(ax, True)
    fig.suptitle("Effective − "+label.lower(), fontsize=15, y=.99)
    fig.legend(handles=env_handles(), loc="lower center", ncol=4, frameon=False,
               bbox_to_anchor=(.5, .013))
    fig.subplots_adjust(left=.1, right=.98, top=.90, bottom=.13, wspace=.15, hspace=.32)
    save_fig(fig, output, "appendix_b2_outcomes_"+suffix)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-dir", type=Path, default=DATA_ROOT)
    p.add_argument("--output-dir", type=Path, default=ROOT/"results"/"thesis_figures"/"appendix_b")
    p.add_argument("--main-last-year", type=Path, default=None)
    args = p.parse_args()
    input_dir, out = args.input_dir.resolve(), args.output_dir.resolve()
    data = out/"tables"
    # Complete validation BEFORE writing candidate figures or summary tables.
    b1, v1 = b1_analysis(read_lineages(input_dir), read_main(input_dir, args.main_last_year))
    b2, v2 = b2_analysis(read_csv(input_dir/"section6_5_offspring_by_seed.csv.gz"),
                         read_csv(input_dir/"section6_5_offspring_trait_bins.csv.gz"))
    report = {**v1, **v2}
    print(json.dumps(report, indent=2), flush=True)
    data.mkdir(parents=True, exist_ok=True)
    for name, df in {**b1, **b2}.items():
        df.to_csv(data/(name+".csv"), index=False)
    (out/"validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    setup_plot()
    variance_figure(b1["b1_by_condition"], False, out)
    variance_figure(b1["b1_by_condition"], True, out)
    birth_traits_figure(b2["b2_birth_trait_differences_by_condition"], out)
    for ref, label, suffix in REFERENCES:
        outcomes_figure(b2["b2_trait_value_paired_summary"], ref, label, suffix, out)
    print(f"Done: {out} (five figures, PNG/PDF; CSV tables; validation.json)", flush=True)


if __name__ == "__main__":
    main()
