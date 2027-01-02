"""Create the four thesis figures for Section 6.3 from existing daily logs.

Run from the repository root: python scripts/figures/plot_section6_3_exchange.py
No simulation is run and no input files are modified.
"""
from pathlib import Path
import argparse
from itertools import product

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
INPUT_CSV = DATA_ROOT / 'section6_3_daily_by_seed.csv.gz'
OUTPUT_DIR = ROOT / 'results' / 'thesis_figures'
DAYS = 365
YEARS = 5
SPATIAL = ('random', 'patch4')
SEASONS = ('constant', 'seasonal')
EXCHANGES = ('fixed_100_50', 'fixed_50_25', 'evolvable_zero', 'evolvable_random')
ALL_EXCHANGES = ('none', *EXCHANGES)
SEEDS = tuple(range(10))
KEYS = ['spatial', 'season', 'exchange', 'seed']
COUNTS = ['birth_count', 'gene_exchange_eligible_count',
          'gene_exchange_event_count', 'gene_exchange_effective_count',
          'gene_exchange_selected_loci_count', 'gene_exchange_changed_bit_count']
B, C, X, Y, L, M = COUNTS
COLORS = {'random': '#397DB8', 'patch4': '#40834E'}
BAR_COLORS = {'random': '#397DB8', 'patch4': '#B6D4B0'}
LABELS = {'random': 'Random', 'patch4': '4-patch'}
ENV = list(product(SPATIAL, SEASONS))
ENV_TICKS = ['R-C', 'R-S', 'P-C', 'P-S']
TITLES = dict(zip(EXCHANGES, ['Fixed (100%, 50%)', 'Fixed (50%, 25%)',
                              'Evolvable (zero)', 'Evolvable (random)']))
SHORT = dict(zip(EXCHANGES, ['Fixed\n(100%, 50%)', 'Fixed\n(50%, 25%)',
                             'Evolvable\n(zero)', 'Evolvable\n(random)']))
MARKERS = {'random': 'o', 'patch4': '^'}
LINES = {'constant': '--', 'seasonal': '-'}
METRICS = ['event_birth', 'effective_birth', 'changed_selected', 'changed_birth']


def add_metrics(frame):
    """Ratios of counts at the current aggregation level; undefined stays NaN."""
    out = frame.copy()
    for name, num, den, scale in [
        ('event_birth', X, B, 100), ('effective_birth', Y, B, 100),
        ('changed_selected', M, L, 100), ('changed_birth', M, B, 1),
    ]:
        out[name] = scale * out[num] / out[den].where(out[den] > 0)
    return out


def read_data():
    df = pd.read_csv(INPUT_CSV, usecols=KEYS + ['period'] + COUNTS)
    if df[KEYS + ['period']].isna().any().any():
        raise ValueError('Missing trial identifiers.')
    if not df['period'].isin(range(YEARS * DAYS)).all():
        raise ValueError('Unexpected period values.')
    if df.duplicated(KEYS + ['period']).any():
        raise ValueError('Duplicate trial/day rows.')
    sizes = df.groupby(KEYS).size()
    expected = set(product(SPATIAL, SEASONS, ALL_EXCHANGES, SEEDS))
    if set(sizes.index) != expected or not sizes.eq(YEARS * DAYS).all():
        raise ValueError('Expected 20 conditions x 10 seeds x 1825 days.')
    v = df[COUNTS].to_numpy(dtype=float)
    if not (np.isfinite(v).all() and (v >= 0).all() and (v == np.floor(v)).all()):
        raise ValueError('Invalid count values.')
    if not ((df[Y] <= df[X]) & (df[X] <= df[C]) & (df[C] <= df[B])
            & (df[M] <= df[L]) & (df[M] >= df[Y])).all():
        raise ValueError('Exchange count relationships violated.')
    if not df.loc[df.exchange == 'none', [X, Y, L, M]].eq(0).all().all():
        raise ValueError('Exchange-disabled condition has nonzero exchange counts.')
    df['year'] = df['period'] // DAYS + 1
    df['day_of_year'] = df['period'] % DAYS + 1
    print(f'Loaded: {INPUT_CSV} ({len(df):,} rows, {len(sizes)} trials)')
    # First sum within each trial and year, then calculate ratios.
    annual = add_metrics(df.groupby(KEYS + ['year'], as_index=False)[COUNTS].sum())
    annual = annual[annual.exchange.isin(EXCHANGES)]
    yearly = annual.groupby(['exchange', 'spatial', 'season', 'year'])[METRICS].agg(['mean', 'std', 'count'])
    if not yearly.xs('count', axis=1, level=1).eq(10).all().all():
        raise ValueError('Undefined annual metric or missing trial.')
    final = yearly.xs(YEARS, level='year')
    daily = add_metrics(df[(df.year == YEARS) & (df.season == 'seasonal')
                           & df.exchange.isin(EXCHANGES)])
    daily = daily.groupby(['exchange', 'spatial', 'day_of_year'])['changed_birth'].agg(['mean', 'std', 'count'])
    if not daily['count'].eq(10).all():
        print('Note: some daily means use fewer than 10 valid trials (zero births).')
    print('Validation passed.')
    return yearly, final, daily


def setup_style():
    plt.rcParams.update({
        'font.family': 'serif',
        'font.serif': ['Times New Roman', 'Liberation Serif', 'DejaVu Serif'],
        'font.size': 11, 'axes.labelsize': 11, 'axes.titlesize': 11.5,
        'xtick.labelsize': 10, 'ytick.labelsize': 10, 'legend.fontsize': 10,
        'axes.linewidth': 0.8, 'hatch.linewidth': 0.7,
    })


def style_axis(ax):
    ax.grid(axis='y', linestyle='--', alpha=0.3)
    ax.set_axisbelow(True)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.set_ylim(bottom=0)


def panel_title(ax, letter, title):
    ax.set_title(f'({letter}) {title}', loc='left', pad=7)


def save(fig, name):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / (name + '.png')
    fig.savefig(path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved: {path}')


def draw_bar(ax, x, mean, sd, color, width, hollow=False):
    ax.bar(x, mean, width=width, yerr=sd,
           facecolor=color, edgecolor='#333333',
           hatch='///' if hollow else None, linewidth=0.9,
           error_kw={'ecolor': '#333333', 'elinewidth': 0.9,
                     'capsize': 2.5, 'capthick': 0.9})


def get(final, ex, spatial, season, metric):
    row = final.loc[(ex, spatial, season)]
    return float(row[metric, 'mean']), float(row[metric, 'std'])


def upper_limit(ax, high, step):
    top = max(step, np.ceil(high * 1.06 / step) * step)
    ax.set_ylim(0, top)
    ax.set_yticks(np.arange(0, top + step / 2, step))


def plot_event_effective(final):
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.1), sharey=True)
    for ax, ex, letter in zip(axes.flat, EXCHANGES, 'abcd'):
        for i, (spatial, season) in enumerate(ENV):
            for metric, offset, hollow in [('event_birth', -0.17, True),
                                             ('effective_birth', 0.17, False)]:
                m, sd = get(final, ex, spatial, season, metric)
                draw_bar(ax, i + offset, m, sd, BAR_COLORS[spatial], 0.32, hollow)
        panel_title(ax, letter, TITLES[ex])
        ax.set_xticks(range(4), ENV_TICKS)
        ax.set_xlim(-0.55, 3.55)
        style_axis(ax)
        ax.set_ylim(0, 100)
        ax.set_yticks(np.arange(0, 101, 25))
    for ax in axes[:, 0]:
        ax.set_ylabel('Births (%)')
    handles = [Patch(facecolor=BAR_COLORS[s], edgecolor="#333333", label=LABELS[s]) for s in SPATIAL]
    handles += [Patch(facecolor='white', edgecolor='#555555', hatch='///', label='Exchange births'),
                Patch(facecolor='#555555', label='Effective exchange births')]
    fig.legend(handles=handles, loc='lower center', ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.115, 1, 1))
    save(fig, 'exchange_event_effective_comparison')


def grouped_env_bars(ax, final, exchanges, metric):
    high = 0
    for i, ex in enumerate(exchanges):
        for j, (spatial, season) in enumerate(ENV):
            m, sd = get(final, ex, spatial, season, metric)
            draw_bar(ax, i + (j - 1.5) * 0.19, m, sd,
                     BAR_COLORS[spatial], 0.17, season == 'constant')
            high = max(high, m + sd)
    ax.set_xticks(range(len(exchanges)), [SHORT[e] for e in exchanges])
    ax.set_xlim(-0.55, len(exchanges) - 0.45)
    style_axis(ax)
    return high


def plot_genetic_change(final):
    fig = plt.figure(figsize=(8.0, 6.5))
    grid = fig.add_gridspec(2, 2)
    a = fig.add_subplot(grid[0, :])
    b = fig.add_subplot(grid[1, 0])
    c = fig.add_subplot(grid[1, 1])
    grouped_env_bars(a, final, EXCHANGES, 'changed_selected')
    panel_title(a, 'a', 'Changed fraction of selected loci')
    a.set_ylabel('Changed loci (%)')
    a.set_ylim(0, 40)
    a.set_yticks(np.arange(0, 41, 10))
    for ax, es, letter, title, step in [
        (b, EXCHANGES[:2], 'b', 'Changed loci per birth: fixed', 4),
        (c, EXCHANGES[2:], 'c', 'Changed loci per birth: evolvable', 0.5),
    ]:
        high = grouped_env_bars(ax, final, es, 'changed_birth')
        panel_title(ax, letter, title)
        ax.set_ylabel('Loci per birth')
        upper_limit(ax, high, step)
    handles = [Patch(facecolor=BAR_COLORS[s], edgecolor="#333333", label=LABELS[s]) for s in SPATIAL]
    handles += [Patch(facecolor='white', edgecolor='#555555', hatch='///', label='Constant supply'),
                Patch(facecolor='#555555', label='Seasonal supply')]
    fig.legend(handles=handles, loc='lower center', ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.115, 1, 1))
    save(fig, 'exchange_genetic_change_comparison')


def plot_yearly(yearly):
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.1), sharex=True, sharey='row')
    for i, ex in enumerate(EXCHANGES[2:]):
        high = 0
        for j, (metric, title) in enumerate([('event_birth', 'Exchange births'),
                                              ('effective_birth', 'Effective exchange births')]):
            ax = axes[i, j]
            for spatial, season in ENV:
                a = yearly.loc[(ex, spatial, season)].sort_index()
                m = a[metric, 'mean'].to_numpy()
                sd = a[metric, 'std'].to_numpy()
                ax.errorbar(a.index.to_numpy(), m, yerr=sd, color=COLORS[spatial],
                            linestyle=LINES[season], marker=MARKERS[spatial],
                            markerfacecolor="white" if season == "constant" else COLORS[spatial],
                            linewidth=1.4, markersize=3.5, capsize=2.5, elinewidth=0.9)
                high = max(high, float(np.max(m + sd)))
            panel_title(ax, 'abcd'[i*2+j], f'{"Zero" if i == 0 else "Random"} init.: {title.lower()}')
            ax.set_xlim(0.8, 5.2)
            ax.set_xticks(range(1, 6))
            style_axis(ax)
        # Common scale within each initial-setting row, not across rows.
        upper_limit(axes[i, 0], max(high, 18 if i == 0 else 54), 5 if i == 0 else 15)
        axes[i, 0].set_ylabel('Births (%)')
    for ax in axes[-1, :]:
        ax.set_xlabel('Year')
    handles = [Line2D([0], [0], color=COLORS[s], linestyle=LINES[t], marker=MARKERS[s],
                      markerfacecolor='white' if t == 'constant' else COLORS[s], markersize=4,
                      label=f'{LABELS[s]} / {t.capitalize()}') for s, t in ENV]
    fig.legend(handles=handles, loc='lower center', ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    save(fig, 'exchange_realization_5years')


def plot_seasonal(daily):
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.1), sharex=True)
    for ax, ex, letter, step in zip(axes.flat, EXCHANGES, 'abcd', [5, 1, 0.1, 1]):
        high = 0
        for spatial in SPATIAL:
            a = daily.loc[(ex, spatial)].sort_index()
            x = a.index.to_numpy(dtype=float)
            m = a['mean'].to_numpy(dtype=float)
            sd = a['std'].to_numpy(dtype=float)
            ax.fill_between(x, np.maximum(0, m - sd), m + sd,
                            color=COLORS[spatial], alpha=0.17, linewidth=0)
            ax.plot(x, m, color=COLORS[spatial], linewidth=1.25, marker=MARKERS[spatial],
                    markevery=(0 if spatial == "random" else 22, 45), markersize=4)
            high = max(high, float(np.nanmax(m + sd)))
        panel_title(ax, letter, TITLES[ex])
        style_axis(ax)
        upper_limit(ax, high, step)
        ax.set_xlim(1, DAYS)
        ax.set_xticks([1, 90, 180, 270, 365])
    for ax in axes[:, 0]:
        ax.set_ylabel('Changed loci per birth')
    for ax in axes[-1, :]:
        ax.set_xlabel('Day of the final year')
    handles = [Line2D([0], [0], color=COLORS[s], linewidth=1.5, marker=MARKERS[s], markersize=4, label=LABELS[s]) for s in SPATIAL]
    fig.legend(handles=handles, loc='lower center', ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.075, 1, 1))
    save(fig, 'exchange_genetic_change_seasonal')


def main():
    global OUTPUT_DIR, INPUT_CSV
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=OUTPUT_DIR)
    parser.add_argument('--input', type=Path, default=INPUT_CSV)
    args = parser.parse_args()
    OUTPUT_DIR = args.output_dir
    INPUT_CSV = args.input
    setup_style()
    yearly, final, daily = read_data()
    plot_event_effective(final)
    plot_genetic_change(final)
    plot_yearly(yearly)
    plot_seasonal(daily)
    print('\nFinal-year means (percent for the first three metrics):')
    print(final.xs('mean', axis=1, level=1).round(4).to_string())
    print('\nSeasonal final-year days with patch4 > random (changed loci per birth):')
    for ex in EXCHANGES:
        a = daily.loc[ex]['mean'].unstack('spatial')
        print(f'{ex}: {(a.patch4 > a.random).sum()}/{DAYS}')
    print('\nDone.')


if __name__ == '__main__':
    main()
