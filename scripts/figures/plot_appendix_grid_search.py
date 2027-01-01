"""Create thesis appendix figures from the 256-case grid search CSV.
Run from project root: python scripts/figures/plot_appendix_grid_search.py --input "data/grid_summary256.csv"
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

PARAMS = ['living_cost', 'move_cost', 'reproduction_threshold', 'reproduction_cost']
PARAM_LABELS = ['Living cost', 'Movement cost', 'Reproduction\nthreshold', 'Reproduction\ncost']
METRICS = ['final_population', 'total_births', 'energy_death_share', 'mean_energy', 'final_average_generation', 'mean_move_rate', 'mean_eat_rate']
METRIC_LABELS = ['Final population', 'Total births', 'Energy-related death share', 'Mean energy', 'Final mean generation', 'Movement rate', 'Feeding rate']


def save(fig, directory, stem):
    for ext in ('png', 'pdf'):
        fig.savefig(directory / f'{stem}.{ext}', dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_input = ROOT / 'data/grid_summary(2).csv'
    if not default_input.is_file():
        default_input = ROOT / 'data/grid_summary256.csv'
    parser.add_argument('--input', type=Path, default=default_input)
    parser.add_argument('--output', type=Path, default=ROOT / 'results/thesis_figures')
    args = parser.parse_args()
    d = pd.read_csv(args.input)
    if len(d) != 256 or len(d.drop_duplicates(PARAMS)) != 256 or not (d.status.eq('complete') & d.seed.eq(0) & d.steps_logged.eq(3650)).all():
        raise ValueError('Expected 256 distinct completed one-year cases, seed 0.')
    if any(d[k].nunique() != 4 for k in PARAMS):
        raise ValueError('Expected four levels for every parameter.')
    if d[METRICS].isna().any().any():
        raise ValueError('Missing metric values.')
    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'], 'font.size': 11, 'pdf.fonttype': 42})
    # Balanced factorial design: variance of marginal means / total variance.
    effects = np.array([[100*d.groupby(k)[m].mean().var(ddof=0)/d[m].var(ddof=0) for k in PARAMS] for m in METRICS])
    fig, ax = plt.subplots(figsize=(8.3, 4.5), layout='constrained')
    im = ax.imshow(effects, cmap='Blues', vmin=0, vmax=100, aspect='auto')
    ax.set_xticks(range(4), PARAM_LABELS)
    ax.set_yticks(range(len(METRICS)), METRIC_LABELS)
    ax.tick_params(length=0, pad=7)
    for i in range(effects.shape[0]):
        for j in range(4):
            ax.text(j, i, f'{effects[i,j]:.1f}', ha='center', va='center', color='white' if effects[i,j]>=55 else '#17283b')
    cb = fig.colorbar(im, ax=ax, shrink=.92, pad=.025)
    cb.set_label('Share of total variance (%)')
    save(fig, args.output, 'appendix_grid_main_effects')
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 4.1), layout='constrained')
    for ax, metric, scale, title, cmap in zip(axes, ['final_population', 'energy_death_share'], [1,100], ['(a) Final population', '(b) Energy-related death share (%)'], ['Blues','Oranges']):
        pivot = d.pivot_table(index='living_cost', columns='move_cost', values=metric, aggfunc='mean')*scale
        vals = pivot.to_numpy()
        im = ax.imshow(vals, cmap=cmap, aspect='equal', vmin=0, vmax=100 if scale==100 else np.ceil(vals.max()/100)*100)
        ax.set_xticks(range(4), [f'{x:.2f}' for x in pivot.columns]); ax.set_yticks(range(4), [f'{x:.2f}' for x in pivot.index])
        ax.set_xlabel('Movement cost'); ax.set_ylabel('Living cost'); ax.set_title(title, fontsize=11, pad=10)
        for i in range(4):
            for j in range(4):
                ax.text(j,i,f'{vals[i,j]:.1f}' if scale==100 else f'{vals[i,j]:.0f}',ha='center',va='center',color='white' if im.norm(vals[i,j])>.57 else '#17283b')
        fig.colorbar(im, ax=ax, shrink=.76, pad=.035)
    save(fig,args.output,'appendix_grid_cost_combinations')


if __name__ == '__main__':
    main()
