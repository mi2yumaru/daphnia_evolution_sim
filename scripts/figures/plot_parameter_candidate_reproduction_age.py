from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / 'data' / 'summary_across_seeds.csv'
OUTPUT_DIR = ROOT / 'results' / 'thesis_figures'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Match the case names to the candidate numbers in the thesis table.
cases = [
    'L0p30_M0p50_T20_C10',  # No.1
    'L0p30_M0p75_T20_C10',
    'L0p30_M1p00_T20_C10',
    'L0p45_M0p50_T20_C10',
    'L0p45_M0p75_T20_C10',
    'L0p45_M1p00_T20_C10',
    'L0p60_M0p75_T20_C10',
    'L0p60_M1p00_T20_C10',
    'L0p15_M1p00_T20_C10',
    'L0p15_M1p00_T15_C10',  # No.10
    'L0p30_M1p00_T15_C10',
    'L0p30_M1p00_T25_C10',  # No.12
]
cols = [
    'first_reproduction_p10_days_mean',
    'first_reproduction_median_days_mean',
    'first_reproduction_p90_days_mean',
]
df = pd.read_csv(INPUT_FILE)
assert len(df) == 24
assert not df.duplicated(['case', 'environment']).any()
assert set(df['case']) == set(cases)
assert set(df['environment']) == {'patch', 'random'}
assert df['completed_seeds'].eq(10).all()
assert np.isfinite(df[cols].to_numpy()).all()
assert (df[cols[0]] <= df[cols[1]]).all()
assert (df[cols[1]] <= df[cols[2]]).all()

df['no'] = df['case'].map({c: i for i, c in enumerate(cases, 1)})
print(df.sort_values(['no', 'environment'])[
    ['no', 'environment'] + cols
].to_string(index=False))

plt.rcParams.update({
    'font.family': 'serif',
    'font.size': 12,
    'axes.labelsize': 13,
    'xtick.labelsize': 11,
    'ytick.labelsize': 12,
    'legend.fontsize': 10,
})
fig, ax = plt.subplots(figsize=(8, 7.5))

# Highlight the chosen candidate and the literature reference range.
ax.axhspan(9.5, 10.5, color='#E9EBED', zorder=0)
reference = ax.axvspan(7, 11, color='#81AD83', alpha=0.23,
                       label='Literature reference (9 ± 2 days)', zorder=1)

styles = {
    'patch': ('4-patch', '#40834E', 'o', -0.18),
    'random': ('Random', '#397DB8', 's', 0.18),
}
handles = []
for env, (label, color, marker, offset) in styles.items():
    sub = df[df['environment'] == env].sort_values('no')
    p10, median, p90 = sub[cols].to_numpy().T
    y = sub['no'].to_numpy() + offset
    handle = ax.errorbar(
        median, y,
        xerr=np.vstack([median - p10, p90 - median]),
        fmt=marker, linestyle='none', color=color,
        markersize=5, elinewidth=1.6, capsize=3,
        label=label, zorder=3,
    )
    handles.append(handle)

ax.set_yticks(np.arange(1, 13))
ax.set_yticklabels([f'No.{i}' for i in range(1, 13)])
ax.get_yticklabels()[9].set_fontweight('bold')
ax.set_ylim(12.55, 0.45)
ax.set_xlim(0, max(30, 5 * np.ceil(df[cols[2]].max() / 5)))
ax.set_xticks(np.arange(0, ax.get_xlim()[1] + 1, 5))
ax.set_xlabel('Age at first reproduction (days)')
ax.grid(axis='x', linestyle='--', alpha=0.3)
ax.set_axisbelow(True)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.tick_params(axis='y', length=0, pad=8)

fig.legend(handles=[*handles, reference], loc='lower center',
           ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.025))
fig.tight_layout(rect=(0, 0.08, 1, 1))

for ext in ('png', 'pdf'):
    path = OUTPUT_DIR / f'parameter_candidate_reproduction_age.{ext}'
    fig.savefig(path, dpi=300, bbox_inches='tight', facecolor='white')
    print(f'Saved: {path}')

plt.show()
