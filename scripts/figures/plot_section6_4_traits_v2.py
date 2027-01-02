"""Section 6.4: five candidate thesis figures, using existing daily exports.
Run: python plot_section6_4_traits.py
The script does not run simulations or modify input data.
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
from matplotlib.ticker import MultipleLocator

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
INPUT_CSV = DATA_ROOT / 'section6_4_daily_by_seed.csv.gz'
OUTPUT_DIR = ROOT / 'results' / 'thesis_figures'
SPATIAL = ('random', 'patch4')
SEASONS = ('constant', 'seasonal')
ENV = list(product(SPATIAL, SEASONS))
EXCHANGES = ('none', 'fixed_100_50', 'fixed_50_25', 'evolvable_random',
             'evolvable_zero', 'zero_initial_exchange_disabled')
PAIRS = [('evolvable_zero', 'zero_initial_exchange_disabled'),
         ('evolvable_random', 'none')]
INIT_LABELS = ['Zero initial traits', 'Random initial traits']
KEYS = ['spatial', 'season', 'exchange', 'seed']
MEANS = ['average_gene_exchange_probability', 'average_gene_exchange_fraction']
SDS = ['std_gene_exchange_probability', 'std_gene_exchange_fraction']
TRAITS = ['Exchange probability', 'Exchange fraction']
COLORS = {'random': '#397DB8', 'patch4': '#40834E'}
SP_NAMES = {'random': 'Random', 'patch4': '4-patch'}
SE_NAMES = {'constant': 'Constant', 'seasonal': 'Seasonal'}
LINES = {'constant': '--', 'seasonal': '-'}
MARKERS = {'random': 'o', 'patch4': '^'}
GEN_GRID = np.arange(5, 101, 5)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_data():
    cols = ['group', *KEYS, 'period', 'start_step', 'end_step', 'alive_steps',
            'average_generation', *MEANS, *SDS]
    d = pd.read_csv(INPUT_CSV, usecols=cols)
    expected = set(product(SPATIAL, SEASONS, EXCHANGES, range(10)))
    sizes = d.groupby(KEYS).size()
    require(len(d) == 438000 and set(sizes.index) == expected and sizes.eq(1825).all(),
            'Expected 24 conditions x 10 seeds x 1825 days.')
    require(not d.duplicated(KEYS + ['period']).any(), 'Duplicate trial/day.')
    require(d.period.isin(range(1825)).all() and d.start_step.eq(d.period*10).all()
            and d.end_step.eq(d.start_step+9).all(), 'Unexpected period/step values.')
    require(d.loc[d.exchange == EXCHANGES[-1], 'group'].eq('control_zero_no_exchange_40').all()
            and d.loc[d.exchange != EXCHANGES[-1], 'group'].eq('main_experiment_20').all(),
            'Unexpected experiment group.')
    # All days in the supplied experiment have ten living steps. Do not silently
    # change the annual weighting or replace undefined states in other datasets.
    require(d.alive_steps.eq(10).all(), 'A day has fewer than 10 living steps.')
    require(np.isfinite(d[MEANS+SDS+['average_generation']].to_numpy()).all(),
            'Missing or nonfinite state data.')
    for col in MEANS+SDS:
        upper = 0.5 if 'fraction' in col else 1.0
        require(d[col].between(0, upper+1e-9).all(), f'Out-of-range values: {col}')
    d[MEANS+SDS] *= 100  # percent and percentage points
    d['day'] = d.period + 1
    d['year'] = d.period // 365 + 1
    d = d.sort_values(KEYS+['day'])
    annual = d.groupby(KEYS+['year'], as_index=False)[MEANS+SDS].mean()
    print(f'Validation passed: {len(d):,} rows, {len(sizes)} trials.')
    return d, annual


def setup_style():
    plt.rcParams.update({'font.family':'serif',
        'font.serif':['Times New Roman','Liberation Serif','DejaVu Serif'],
        'font.size':11, 'axes.labelsize':11, 'axes.titlesize':11.5,
        'xtick.labelsize':10,'ytick.labelsize':10,'legend.fontsize':10,
        'axes.linewidth':0.8})


def axis(ax, title, ylabel, signed=False):
    ax.set_title(title, loc='left', pad=7)
    ax.set_ylabel(ylabel)
    ax.grid(axis='y', linestyle='--', alpha=.3)
    ax.set_axisbelow(True)
    ax.spines[['top','right']].set_visible(False)
    if signed:
        ax.axhline(0, color='#444444', lw=.9, zorder=1)


def save(fig, name, handles, ncol=4, bottom=.10):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.legend(handles=handles, loc='lower center', bbox_to_anchor=(.5,.015),
               ncol=ncol, frameon=False, columnspacing=1.3, handlelength=2.4)
    fig.subplots_adjust(left=.105, right=.98, top=.96, bottom=bottom, hspace=.42, wspace=.32)
    path = OUTPUT_DIR / (name+'.png')
    fig.savefig(path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved: {path}')


def select(d, s, t, e):
    return d[(d.spatial==s)&(d.season==t)&(d.exchange==e)]


def summary(d, col, x):
    z = d.groupby(x)[col].agg(['mean','std','count'])
    require(z['count'].eq(10).all(), f'Expected 10 trials for {col} by {x}.')
    return z


def annual_line(ax, data, col, color, ls, marker, offset=0, markerfacecolor=None):
    z = summary(data, col, 'year')
    ax.errorbar(z.index.to_numpy()+offset, z['mean'], yerr=z['std'], color=color,
                linestyle=ls, marker=marker, ms=4, lw=1.5, elinewidth=.85,
                markerfacecolor=color if markerfacecolor is None else markerfacecolor,
                capsize=2, alpha=.94)


def env_handles():
    return [Line2D([0],[0],color=COLORS[s],ls=LINES[t],marker=MARKERS[s],ms=4,
                   markerfacecolor="white" if t=="constant" else COLORS[s],
                   label=f'{SP_NAMES[s]} / {SE_NAMES[t]}') for s,t in ENV]


def year_axis(ax):
    ax.set_xticks(range(1,6)); ax.set_xlim(.72,5.28); ax.set_xlabel('Year')


def fig1(annual):
    fig, axs=plt.subplots(2,2,figsize=(8.5,6.6))
    # Rows: spatial distribution; columns: trait. Color denotes enabled/control,
    # line type denotes temporal environment. Both rows share the trait scale.
    for i,s in enumerate(SPATIAL):
        for j,col in enumerate(MEANS):
            ax=axs[i,j]; axis(ax,f'({chr(97+2*i+j)}) {SP_NAMES[s]}: {TRAITS[j]}',f'{TRAITS[j]} (%)')
            for k,t in enumerate(SEASONS):
                for l,e in enumerate(PAIRS[0]):
                    annual_line(ax,select(annual,s,t,e),col,COLORS[s] if l==0 else '#777777',
                                LINES[t],MARKERS[s] if l==0 else "D",offset=(-.09+.12*k+.06*l),
                                markerfacecolor="white" if t=="constant" else (COLORS[s] if l==0 else "#777777"))
            year_axis(ax)
    for j in range(2):
        hi=max(a.get_ylim()[1] for a in axs[:,j]); [a.set_ylim(0,hi) for a in axs[:,j]]
    h=[Line2D([0],[0],color=COLORS[s],lw=2,marker=MARKERS[s],label=f'Enabled / {SP_NAMES[s]}') for s in SPATIAL]
    h+=[Line2D([0],[0],color='#777777',lw=2,marker='D',label='Disabled (zero initial)')]
    h+=[Line2D([0],[0],color='#333333',ls=LINES[t],marker='o',markerfacecolor='white' if t=='constant' else '#333333',label=SE_NAMES[t]) for t in SEASONS]
    save(fig,'exchange_traits_zero_initial_5years',h,ncol=3,bottom=.15)


def fig2(annual):
    fig,axs=plt.subplots(4,2,figsize=(8.5,10.3))
    other=[('evolvable_random',None,'-','o','Evolvable'),
           ('none','#777777','--','s','Disabled'),
           ('fixed_100_50','#A66D32','-.','^','Fixed (100%, 50%)'),
           ('fixed_50_25','#805D9F',':','D','Fixed (50%, 25%)')]
    for i,(s,t) in enumerate(ENV):
        for j,col in enumerate(MEANS):
            ax=axs[i,j];axis(ax,f'({chr(97+2*i+j)}) {SP_NAMES[s]} / {SE_NAMES[t]}',f'{TRAITS[j]} (%)')
            ax.axhline([50,25][j],color='#aaaaaa',lw=.8,ls='--',zorder=1)
            for k,(e,c,ls,m,_) in enumerate(other):
                annual_line(ax,select(annual,s,t,e),col,c or COLORS[s],ls,m,offset=(k-1.5)*.075)
            year_axis(ax)
    for j in range(2):
        hi=max(a.get_ylim()[1] for a in axs[:,j]); [a.set_ylim(0,hi) for a in axs[:,j]]
    h=[Line2D([0],[0],color=COLORS[s],marker='o',label=f'Evolvable / {SP_NAMES[s]}') for s in SPATIAL]
    h += [Line2D([0],[0],color=c,ls=ls,marker=m,label=lab) for _,c,ls,m,lab in other[1:]]
    h += [Line2D([0],[0],color='#aaaaaa',ls='--',label='Initial expectation')]
    save(fig,'exchange_traits_random_initial_5years',h,ncol=3,bottom=.10)


def paired(d, a, b, x):
    keys=['spatial','season','seed',x]
    u=d[d.exchange==a].set_index(keys)[MEANS].sort_index()
    v=d[d.exchange==b].set_index(keys)[MEANS].sort_index()
    require(u.index.equals(v.index),'Unmatched paired observations.')
    return (u-v).reset_index()


def diff_plot(d, x, name, xlabel, daily=False):
    fig,axs=plt.subplots(2,2,figsize=(8.5,6.7))
    for i,(a,b) in enumerate(PAIRS):
        p=paired(d,a,b,x)
        for j,col in enumerate(MEANS):
            ax=axs[i,j]
            axis(ax,f'({chr(97+2*i+j)}) {INIT_LABELS[i]}',f'{TRAITS[j]} diff. (pp)',signed=True)
            for s,t in ENV:
                z=summary(p[(p.spatial==s)&(p.season==t)],col,x)
                xx=z.index.to_numpy(float); y=z['mean'].to_numpy(float); sd=z['std'].to_numpy(float)
                ax.plot(xx,y,color=COLORS[s],ls=LINES[t],lw=1.35,
                        marker=MARKERS[s],ms=3,
                        markerfacecolor='white' if t=='constant' else COLORS[s],
                        markevery=(ENV.index((s,t))*30, 180) if daily else None)
                if daily:
                    # Unsmoothed daily mean; display the paired SD at selected
                    # actual days to avoid four overlapping full-length bands.
                    ix=np.array([364,729,1094,1459,1824])
                    ax.errorbar(xx[ix],y[ix],yerr=sd[ix],fmt=MARKERS[s],ms=3,
                                markerfacecolor='white' if t=='constant' else COLORS[s],
                                color=COLORS[s],elinewidth=.8,capsize=2,alpha=.8)
                else:
                    ax.fill_between(xx,y-sd,y+sd,color=COLORS[s],alpha=.075,linewidth=0)
            if daily:
                ax.set_xticks([365,730,1095,1460,1825]);ax.set_xlim(1,1860)
            else:
                ax.set_xticks([5,25,50,75,100]);ax.set_xlim(3,102)
            ax.set_xlabel(xlabel)
    save(fig,name,env_handles(),ncol=4,bottom=.13)


def fig4(annual):
    fig,axs=plt.subplots(2,2,figsize=(8.5,6.7))
    for i,(e,_) in enumerate(PAIRS):
        for j,col in enumerate(SDS):
            ax=axs[i,j];axis(ax,f'({chr(97+2*i+j)}) {INIT_LABELS[i]}',f'Within-population SD (pp)')
            ax.set_title(f'({chr(97+2*i+j)}) {INIT_LABELS[i]}: '+['probability','fraction'][j],loc='left',pad=7)
            for s,t in ENV:
                k=ENV.index((s,t))
                annual_line(ax,select(annual,s,t,e),col,COLORS[s],LINES[t],MARKERS[s],offset=(k-1.5)*.06,
                            markerfacecolor='white' if t=='constant' else COLORS[s])
            year_axis(ax)
    for j in range(2):
        hi=max(a.get_ylim()[1] for a in axs[:,j]); [a.set_ylim(0,hi) for a in axs[:,j]]
    save(fig,'exchange_traits_within_population_sd_5years',env_handles(),ncol=4,bottom=.13)


def at_generation(d):
    """First crossing per seed, not interpolation of an across-seed mean.
    Interpolate trait values and day between adjacent daily observations.
    Mean generation is not guaranteed to increase monotonically.
    """
    out=[]
    for key,g in d.groupby(KEYS,sort=False):
        g=g.sort_values('day'); gen=g.average_generation.to_numpy(float)
        vals=g[MEANS].to_numpy(float); day=g.day.to_numpy(float)
        for target in GEN_GRID:
            hits=np.flatnonzero(gen>=target)
            require(len(hits)>0 and hits[0]>0,f'No bracket for generation {target}: {key}')
            k=hits[0]; w=(target-gen[k-1])/(gen[k]-gen[k-1])
            value=vals[k-1]+w*(vals[k]-vals[k-1]); when=day[k-1]+w*(day[k]-day[k-1])
            out.append((*key,target,when,*value))
    return pd.DataFrame(out,columns=KEYS+['generation','crossing_day']+MEANS)


def main():
    global OUTPUT_DIR, INPUT_CSV
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=OUTPUT_DIR)
    parser.add_argument('--input', type=Path, default=INPUT_CSV)
    args = parser.parse_args()
    OUTPUT_DIR = args.output_dir
    INPUT_CSV = args.input
    setup_style();d,annual=read_data();g=at_generation(d)
    fig1(annual);fig2(annual)
    diff_plot(d,'day','exchange_traits_paired_difference_daily','Simulation day',daily=True)
    fig4(annual)
    diff_plot(g,'generation','exchange_traits_paired_difference_generation','Mean generation (first crossing)')
    print('\nPaired differences at mean generation 100 (pp; mean, SD):')
    for a,b in PAIRS:
        p=paired(g,a,b,'generation');p=p[p.generation==100]
        print(a,'minus',b);print(p.groupby(['spatial','season'])[MEANS].agg(['mean','std']).round(3).to_string())
    print('Done: 5 figures. Input logs unchanged.')


if __name__=='__main__':
    main()
