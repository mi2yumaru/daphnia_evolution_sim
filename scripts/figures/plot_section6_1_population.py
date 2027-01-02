"""Create the two population/resource figures for thesis Section 6.1."""
from pathlib import Path
import argparse
from itertools import product

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
DAYS_PER_YEAR = 365
YEARS = 5
N_DAYS = DAYS_PER_YEAR * YEARS
SPATIAL = ('random', 'patch4')
SEASONS = ('constant', 'seasonal')
EXCHANGES = ('none', 'fixed_100_50', 'fixed_50_25',
             'evolvable_zero', 'evolvable_random')
SEEDS = tuple(range(10))
KEYS = ['spatial', 'season', 'exchange', 'seed', 'period']
METRICS = ['population_size', 'food_count', 'food_respawn_rate']
SPATIAL_STYLE = {
    'random': {'label': 'Random', 'color': '#397DB8'},
    'patch4': {'label': '4-patch', 'color': '#40834E'},
}
SEASON_STYLE = {
    'constant': {'label': 'Constant supply', 'linestyle': '--'},
    'seasonal': {'label': 'Seasonal supply', 'linestyle': '-'},
}


def read_data(path):
    df = pd.read_csv(path, usecols=KEYS + METRICS)
    if df[KEYS + METRICS].isna().any().any():
        raise ValueError('Missing values in required columns.')
    if not np.isfinite(df[METRICS].to_numpy(dtype=float)).all():
        raise ValueError('Non-finite metric values.')
    if df.duplicated(KEYS).any():
        raise ValueError('Duplicate trial/day rows.')
    expected = set(product(SPATIAL, SEASONS, EXCHANGES, SEEDS))
    trials = df.groupby(KEYS[:-1])['period'].agg(['size', 'min', 'max'])
    if set(trials.index) != expected:
        raise ValueError('Expected 20 conditions x 10 seeds.')
    if not (trials['size'].eq(N_DAYS) & trials['min'].eq(0)
            & trials['max'].eq(N_DAYS - 1)).all():
        raise ValueError('Each trial must have all 1825 days.')
    if not df['period'].isin(range(N_DAYS)).all():
        raise ValueError('Invalid daily period index.')
    # Each environment must have exactly 50 observations per day.
    grouped = df.groupby(['spatial', 'season', 'period'], sort=True)
    stats = grouped[METRICS].agg(['mean', 'std', 'count'])
    if not stats.xs('count', axis=1, level=1).eq(50).all().all():
        raise ValueError('Expected 50 trials per environment/day.')
    # The seasonal supply rate is an input, shared by both spatial settings.
    if not df.groupby(['season', 'period'])['food_respawn_rate'].nunique().eq(1).all():
        raise ValueError('Food respawn rates differ within a season/day.')
    print(f'Loaded: {path} ({len(df):,} rows, {len(trials)} trials)')
    return stats


def setup_style():
    plt.rcParams.update({
        'font.family': 'serif',
        'font.serif': ['Times New Roman', 'Liberation Serif', 'DejaVu Serif'],
        'font.size': 11, 'axes.labelsize': 12, 'axes.titlesize': 12,
        'xtick.labelsize': 10, 'ytick.labelsize': 10,
        'legend.fontsize': 10,
    })


def style_axis(ax):
    ax.grid(axis='y', linestyle='--', alpha=0.3)
    ax.set_axisbelow(True)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.set_ylim(bottom=0)


def series(stats, spatial, season, metric, last_year=False):
    data = stats.loc[(spatial, season)].sort_index()
    if last_year:
        data = data.loc[N_DAYS - DAYS_PER_YEAR:]
        x = data.index.to_numpy(dtype=float) - (N_DAYS - DAYS_PER_YEAR) + 1
    else:
        # End of the daily interval, not an instantaneous step-0 value.
        x = (data.index.to_numpy(dtype=float) + 1) / DAYS_PER_YEAR
    return x, data[(metric, 'mean')].to_numpy(), data[(metric, 'std')].to_numpy()


def draw_band(ax, x, mean, sd, color, label, linestyle='-', marker=None, markevery=None):
    ax.fill_between(x, np.maximum(0, mean - sd), mean + sd,
                    color=color, alpha=0.17, linewidth=0)
    ax.plot(x, mean, color=color, label=label,
            linestyle=linestyle, linewidth=1.5, marker=marker,
            markevery=markevery, markersize=4, markeredgewidth=.8)


def save(fig, output_dir, name):
    path = output_dir / f'{name}.png'
    fig.savefig(path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved: {path}')


def plot_population(stats, output_dir):
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.7), sharex=True, sharey=True)
    for ax, spatial, panel in zip(axes, SPATIAL, ('(a)', '(b)')):
        style = SPATIAL_STYLE[spatial]
        for season in SEASONS:
            x, mean, sd = series(stats, spatial, season, 'population_size')
            draw_band(ax, x, mean, sd, style['color'], **SEASON_STYLE[season])
        ax.set_title(f"{panel} {style['label']} environment", loc='left')
        ax.set_ylabel('Population size')
        ax.set_xlim(0, YEARS)
        ax.set_xticks(np.arange(YEARS + 1))
        style_axis(ax)
    # Shared y-axis limits allow direct comparison of population sizes.
    upper = (stats[('population_size', 'mean')] + stats[('population_size', 'std')]).max()
    ymax = max(2000, np.ceil(upper / 2000) * 2000)
    axes[0].set_ylim(0, ymax)
    axes[0].set_yticks(np.arange(0, ymax + 1, 2000))
    axes[-1].set_xlabel('Elapsed time (years)')
    # Neutral legend lines: color denotes spatial setting; line style denotes season.
    handles = [plt.Line2D([0], [0], color='#333333', linewidth=1.5,
                          **SEASON_STYLE[s]) for s in SEASONS]
    fig.legend(handles=handles, loc='lower center', ncol=2,
               frameon=False, bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.065, 1, 1))
    save(fig, output_dir, 'population_dynamics_5years')


def plot_resources(stats, output_dir):
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 7.0), sharex=True)
    x, rate, _ = series(stats, 'random', 'seasonal', 'food_respawn_rate', True)
    axes[0].plot(x, rate, color='#555555', linewidth=1.5)
    axes[0].set_title('(a) Food respawn rate', loc='left')
    axes[0].set_ylabel('Respawn rate')
    for ax, metric, panel, ylabel in [
        (axes[1], 'population_size', '(b) Population size', 'Population size'),
        (axes[2], 'food_count', '(c) Remaining food', 'Food count'),
    ]:
        for spatial in SPATIAL:
            x, mean, sd = series(stats, spatial, 'seasonal', metric, True)
            draw_band(ax, x, mean, sd, **SPATIAL_STYLE[spatial],
                      marker='o' if spatial == 'random' else '^',
                      markevery=(0 if spatial == 'random' else 22, 45))
        ax.set_title(panel, loc='left')
        ax.set_ylabel(ylabel)
    for ax in axes:
        style_axis(ax)
        ax.set_xlim(1, DAYS_PER_YEAR)
        ax.set_xticks([1, 90, 180, 270, 365])
    axes[-1].set_xlabel('Day of the final year')
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=2,
               frameon=False, bbox_to_anchor=(0.5, 0.005))
    fig.tight_layout(rect=(0, 0.055, 1, 1))
    save(fig, output_dir, 'population_resource_dynamics')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path,
                        default=DATA_ROOT / 'section6_1_daily_by_seed.csv.gz')
    parser.add_argument('--output-dir', type=Path,
                        default=ROOT / 'results' / 'thesis_figures')
    args = parser.parse_args()
    stats = read_data(args.input)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    setup_style()
    plot_population(stats, args.output_dir)
    plot_resources(stats, args.output_dir)


if __name__ == '__main__':
    main()
