from pathlib import Path
import argparse

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--input', type=Path, default=ROOT / 'data' / 'summary_across_seeds.csv')
args = parser.parse_args()
OUTPUT_DIR = ROOT / 'results' / 'thesis_figures'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# No.10: living cost 0.15, movement cost 1.0,
# base reproduction threshold 15, reproduction cost 10.
CASE = 'L0p15_M1p00_T15_C10'
df = pd.read_csv(args.input)
df = df.loc[df['case'].eq(CASE)].copy()
assert len(df) == 2, 'Expected two rows for No.10'
assert set(df['environment']) == {'patch', 'random'}
assert df['completed_seeds'].eq(10).all()
assert df['survived_seeds'].eq(10).all()
assert df['extinct_seeds'].eq(0).all()
df = df.set_index('environment')

years = np.arange(1, 6)
metrics = [
    ('mean_population', '(a) Annual mean population'),
    ('min_population', '(b) Annual minimum population'),
]
styles = {
    'patch': dict(label='4-patch', color='#40834E', marker='o', linestyle='-'),
    'random': dict(label='Random', color='#397DB8', marker='s', linestyle='--'),
}

plt.rcParams.update({
    'font.family': 'serif', 'font.size': 12,
    'axes.labelsize': 13, 'axes.titlesize': 13,
    'xtick.labelsize': 11, 'ytick.labelsize': 11,
    'legend.fontsize': 11,
})
fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)

for ax, (metric, title) in zip(axes, metrics):
    for env, style in styles.items():
        # Mean and SD across 10 seeds, not across steps.
        mean = df.loc[env, [f'year_{y}_{metric}_mean' for y in years]].to_numpy(dtype=float)
        std = df.loc[env, [f'year_{y}_{metric}_std' for y in years]].to_numpy(dtype=float)
        assert np.isfinite(mean).all() and np.isfinite(std).all()
        assert (mean > 0).all() and (std >= 0).all()
        print(f'\n{env}: {metric}')
        print(pd.DataFrame({'year': years, 'mean': mean, 'std': std}).round(3).to_string(index=False))
        ax.errorbar(years, mean, yerr=std, **style,
                    linewidth=1.8, markersize=6, capsize=4,
                    elinewidth=1.2, capthick=1.2)

    ax.set_title(title, pad=10)
    ax.set_xlabel('Year')
    ax.set_ylabel('Population size')
    ax.set_xticks(years)
    ax.set_xlim(0.8, 5.2)
    ax.set_ylim(0, 4000)
    ax.set_yticks(np.arange(0, 4001, 1000))
    ax.tick_params(labelleft=True)
    ax.grid(axis='y', linestyle='--', alpha=0.3)
    ax.set_axisbelow(True)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc='lower center', ncol=2,
           frameon=False, bbox_to_anchor=(0.5, 0.01))
fig.tight_layout(rect=(0, 0.09, 1, 1))

for ext in ('png', 'pdf'):
    path = OUTPUT_DIR / f'baseline_population_dynamics.{ext}'
    fig.savefig(path, dpi=300, bbox_inches='tight', facecolor='white')
    print(f'Saved: {path}')
plt.close(fig)
