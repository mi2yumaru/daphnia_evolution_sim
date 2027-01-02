"""Section 6.5: five candidate thesis figures from exported CSVs.
Run at repository root: python scripts/figures/plot_section6_5_behavior_offspring.py
Inputs are read-only; no simulations are run. Error bars/bands are sample SD
across trials (not individuals or confidence intervals).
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
OUT = ROOT / 'results' / 'thesis_figures'
SP = ('random','patch4'); SE = ('constant','seasonal')
ENV = list(product(SP, SE))
EX = ('none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random')
EX_NAMES = ('Fixed (100%, 50%)','Fixed (50%, 25%)','Evolvable (zero)','Evolvable (random)')
GROUP = ('no_exchange','exchange_no_change','effective_exchange')
GROUP_NAMES = ('No exchange','Exchange without change','Effective exchange')
GC = ('#D9D9DE','#D2A05B','#40834E')
COL = {'random':'#397DB8','patch4':'#40834E'}
LS = {'constant':'--','seasonal':'-'}; MK = {'random':'o','patch4':'^'}
SP_NAME = {'random':'Random','patch4':'4-patch'}
EL = ['R-C','R-S','P-C','P-S']
K = ['spatial','season','exchange','seed']
TRAITS = ['average_'+t for t in ('exploration_tendency','site_fidelity','risk_tolerance','reproduction_timing')]
BEHAV = ['move_rate','total_eat_rate','average_energy','energy_death_rate']
COUNTS = ['n_observed','n_survived','n_reproduced','total_offspring']
MET = ['survival_rate','reproduction_rate','mean_offspring','mean_offspring_among_reproduced']
PHASES = ['low','middle','high']

def require(ok,msg):
    if not ok: raise ValueError(msg)

def load():
    d = pd.read_csv(DATA_ROOT/'section6_5_daily_by_seed.csv.gz',usecols=K+['period','year','day_of_year','alive_steps','food_respawn_rate']+TRAITS+BEHAV)
    expected = set(product(SP, SE, EX, range(10)))
    sizes=d.groupby(K).size()
    require(set(sizes.index)==expected and sizes.eq(1825).all() and len(d)==365000,'Expected 200 complete trials.')
    require(not d.duplicated(K+['period']).any() and d.period.between(0,1824).all(),'Invalid day index.')
    require(d.year.eq(d.period//365+1).all() and d.day_of_year.eq(d.period%365+1).all() and d.alive_steps.eq(10).all(),'Invalid year/day or missing living steps.')
    require(np.isfinite(d[TRAITS+BEHAV+['food_respawn_rate']]).all().all(),'Invalid daily values.')
    require(d[TRAITS].ge(0).all().all() and d[TRAITS].le(1).all().all(),'Invalid trait range.')
    for c in ['move_rate','total_eat_rate','energy_death_rate']:
        require(d[c].between(0,1).all(),f'Invalid rate: {c}')
        d[c]*=100
    o=pd.read_csv(DATA_ROOT/'section6_5_offspring_by_seed.csv.gz')
    require(set(o.groupby(K).size().index)==expected,'Offspring trial mismatch.')
    require(not o.duplicated(K+['cohort','stratum','horizon_steps','birth_exchange_group','birth_year','supply_phase']).any(),'Duplicate offspring rows.')
    require(o[COUNTS].notna().all().all() and o[COUNTS].ge(0).all().all() and np.equal(o[COUNTS],np.floor(o[COUNTS])).all().all(),'Invalid offspring counts.')
    require((o.n_survived<=o.n_observed).all() and (o.n_reproduced<=o.n_observed).all() and (o.total_offspring>=o.n_reproduced).all(),'Inconsistent offspring counts.')
    for c,num,den in zip(MET,['n_survived','n_reproduced','total_offspring','total_offspring'],['n_observed','n_observed','n_observed','n_reproduced']):
        v=o[num]/o[den].where(o[den]>0)
        require(np.allclose(v,o[c],rtol=1e-9,atol=1e-10,equal_nan=True),f'Inconsistent {c}')
        o[c]=v*(100 if c.endswith('_rate') else 1)
    full=o[(o.cohort=='full_horizon')&(o.stratum=='all')&(o.horizon_steps==200)].copy()
    common=o[(o.cohort=='common_400')&(o.stratum=='all')].copy()
    require(len(full)==600 and len(common)==1800,'Missing full/common cohort rows.')
    cnt=common.pivot(index=K+['birth_exchange_group'],columns='horizon_steps',values='n_observed')
    require(list(cnt.columns)==[100,200,400] and cnt[100].eq(cnt[200]).all() and cnt[200].eq(cnt[400]).all(),'Common cohort mismatch.')
    require(common.loc[common.horizon_steps==400,'n_survived'].eq(0).all(),'Survivors at 400 steps; revisit lifetime interpretation.')
    for z in [full,common]:
        require(z.loc[z.exchange.ne('none'),'n_observed'].gt(0).all(),'Missing birth group in exchange-enabled trial.')
    phase=o[(o.cohort=='full_horizon')&(o.stratum=='supply_phase')&(o.horizon_steps==200)&(o.season=='seasonal')&(o.exchange!='none')].copy()
    require(len(phase)==2*4*10*3*3 and phase.n_observed.gt(0).all(),'Missing supply-phase group.')
    base=full[(full.season=='seasonal')&(full.exchange!='none')].set_index(K+['birth_exchange_group'])[COUNTS].sort_index()
    check=phase.groupby(K+['birth_exchange_group'])[COUNTS].sum().sort_index()
    require(base.equals(check),'Supply-phase sums do not match full cohort.')
    print(f'Validation passed: {len(d):,} daily rows, {len(full):,} full-cohort rows, {len(common):,} common-cohort rows.')
    print('Observed H=200:',full.n_observed.sum(),'; common H=400:',cnt[400].sum())
    return d,full,common,phase

def style():
    plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','Liberation Serif','DejaVu Serif'],'font.size':11,'axes.labelsize':11,'axes.titlesize':11.5,'xtick.labelsize':10,'ytick.labelsize':10,'legend.fontsize':10,'axes.linewidth':.8})

def axstyle(ax,title,ylabel,zero=False):
    ax.set_title(title,loc='left',pad=7); ax.set_ylabel(ylabel)
    ax.grid(axis='y',ls='--',alpha=.28); ax.set_axisbelow(True)
    ax.spines[['top','right']].set_visible(False)
    if zero: ax.axhline(0,color='#444444',lw=.9)

def save(fig,name,handles,ncol=4,bottom=.12,top=.96,hspace=.40,wspace=.35,left=.105,right=.98):
    OUT.mkdir(parents=True,exist_ok=True)
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.015),ncol=ncol,frameon=False,columnspacing=1.3,handlelength=2.4)
    fig.subplots_adjust(left=left,right=right,top=top,bottom=bottom,hspace=hspace,wspace=wspace)
    p=OUT/(name+'.png'); fig.savefig(p,dpi=300,bbox_inches='tight',facecolor='white'); plt.close(fig); print('Saved:',p)

def env_handles(seasonal_only=False):
    return [Line2D([0],[0],color=COL[s],ls=LS[t],marker=MK[s],markerfacecolor='white' if t=='constant' else COL[s],lw=1.7,ms=4,label=SP_NAME[s] if seasonal_only else SP_NAME[s]+' / '+t.capitalize()) for s,t in ENV if not seasonal_only or t=='seasonal']

def group_handles():
    return [Patch(facecolor=c,edgecolor='#444444',linewidth=.5,label=n) for c,n in zip(GC,GROUP_NAMES)]

def stats(d,metric,x,n):
    z=d.groupby(x)[metric].agg(['mean','std','count']).sort_index()
    require(z['count'].eq(n).all(),f'Unexpected sample size for {metric} by {x}: {z["count"].tolist()}')
    return z

def subset(d,s,t): return d[(d.spatial==s)&(d.season==t)]

def fig1(d):
    annual=d.groupby(K+['year'],as_index=False)[TRAITS].mean()
    fig,axs=plt.subplots(2,2,figsize=(8.6,6.5))
    for i,(ax,c,n) in enumerate(zip(axs.flat,TRAITS,['Exploration tendency','Site fidelity','Risk tolerance','Reproduction timing'])):
        axstyle(ax,f'({chr(97+i)}) {n}','Trait value')
        for j,(s,t) in enumerate(ENV):
            z=stats(subset(annual,s,t),c,'year',50)
            ax.errorbar(z.index+(j-1.5)*.055,z['mean'],yerr=z['std'],color=COL[s],ls=LS[t],marker=MK[s],markerfacecolor='white' if t=='constant' else COL[s],ms=4,lw=1.5,capsize=2,elinewidth=.85)
        ax.set_xticks(range(1,6));ax.set_xlim(.7,5.3);ax.set_xlabel('Year');ax.set_ylim(0,max(ax.get_ylim()[1],.05));ax.yaxis.set_major_locator(MaxNLocator(5))
    save(fig,'behavior_traits_5years',env_handles(),ncol=2,bottom=.15)

def fig2(d):
    z=d[(d.year==5)&(d.season=='seasonal')]
    fig,axs=plt.subplots(2,2,figsize=(8.6,6.5))
    names=['Movement rate','Total feeding rate','Mean energy','Energy-depletion death rate'];units=['Rate (%)','Rate (%)','Energy','Rate (%)']
    for i,(ax,c,n,u) in enumerate(zip(axs.flat,BEHAV,names,units)):
        axstyle(ax,f'({chr(97+i)}) {n}',u)
        for s in SP:
            a=stats(subset(z,s,'seasonal'),c,'day_of_year',50);x=a.index.to_numpy();m=a['mean'].to_numpy();sd=a['std'].to_numpy()
            ax.plot(x,m,color=COL[s],lw=1.4,marker=MK[s],markevery=(0 if s=='random' else 22,45),ms=4);ax.fill_between(x,np.maximum(0,m-sd),m+sd,color=COL[s],alpha=.15,lw=0)
        ax.set_xlim(1,365);ax.set_xticks([1,90,180,270,365]);ax.set_xlabel('Day in year 5');ax.set_ylim(0,ax.get_ylim()[1]);ax.yaxis.set_major_locator(MaxNLocator(5))
    save(fig,'behavior_energy_seasonal',env_handles(True),ncol=2,bottom=.12)

def fig3(full):
    # One row per exchange condition; three metrics in columns. Each bar is
    # a mean of 10 per-seed outcomes, not a pooled individual-level rate.
    fig,axs=plt.subplots(4,3,figsize=(10.5,9.4))
    for i,e in enumerate(EX[1:]):
        for j,(c,ylabel) in enumerate(zip(MET[:3],['Survival (%)','Reproduced (%)','Offspring / individual'])):
            ax=axs[i,j];axstyle(ax,f'({chr(97+i*3+j)}) {EX_NAMES[i]}',ylabel)
            for k,g in enumerate(GROUP):
                zz=full[(full.exchange==e)&(full.birth_exchange_group==g)]
                arr=[zz[(zz.spatial==s)&(zz.season==t)][c] for s,t in ENV]
                require(all(len(v)==10 and v.notna().all() for v in arr),'Invalid H=200 group.')
                ax.bar(np.arange(4)+(k-1)*.24,[v.mean() for v in arr],width=.23,yerr=[v.std(ddof=1) for v in arr],color=GC[k],edgecolor='#444444',linewidth=.45,error_kw={'elinewidth':.75,'capsize':1.8})
            ax.set_xticks(range(4),EL);ax.set_xlim(-.53,3.53);ax.set_ylim(bottom=0);ax.yaxis.set_major_locator(MaxNLocator(4))
    for j in range(3):
        hi=max(ax.get_ylim()[1] for ax in axs[:,j]);
        for ax in axs[:,j]:ax.set_ylim(0,hi)
    save(fig,'offspring_outcomes_200steps',group_handles(),ncol=3,bottom=.075,hspace=.53,wspace=.47,left=.09)

def paired(d,extra):
    p=d.pivot(index=K+extra,columns='birth_exchange_group',values=MET)
    a=pd.DataFrame({c:p[c]['effective_exchange']-p[c]['no_exchange'] for c in MET}).reset_index()
    require(a[MET].notna().all().all(),'Missing paired outcome.')
    return a

def fig4(common):
    p=paired(common[common.exchange!='none'],['horizon_steps'])
    fig,axs=plt.subplots(2,2,figsize=(8.6,6.6))
    names=['Survival rate','Reproduction experience','Mean offspring','Offspring among reproducers'];units=['Difference (pp)','Difference (pp)','Difference (offspring)','Difference (offspring)']
    for i,(ax,c,n,u) in enumerate(zip(axs.flat,MET,names,units)):
        axstyle(ax,f'({chr(97+i)}) {n}',u,zero=True)
        for j,(s,t) in enumerate(ENV):
            zz=subset(p,s,t);zz=zz[zz.horizon_steps<400] if i==0 else zz
            a=stats(zz,c,'horizon_steps',40);x=np.arange(len(a))+(j-1.5)*.05
            ax.errorbar(x,a['mean'],yerr=a['std'],color=COL[s],ls=LS[t],marker=MK[s],markerfacecolor='white' if t=='constant' else COL[s],ms=4,lw=1.5,capsize=2,elinewidth=.85)
        h=[100,200] if i==0 else [100,200,400];ax.set_xticks(range(len(h)),h);ax.set_xlim(-.25,len(h)-.75);ax.set_xlabel('Follow-up (steps)');ax.yaxis.set_major_locator(MaxNLocator(5))
    save(fig,'offspring_outcome_difference_horizons',env_handles(),ncol=2,bottom=.15)
    print('Mean offspring contrasts (effective - no exchange):')
    print(p.groupby(['spatial','season','horizon_steps']).mean_offspring.agg(['mean','std']).to_string())

def fig5(full,phase):
    # Standardization within trial, using the same combined two-group phase
    # distribution for no-exchange and effective-exchange births.
    q=phase.pivot(index=K+['supply_phase'],columns='birth_exchange_group',values=['n_observed','survival_rate'])
    weights=q.n_observed['no_exchange']+q.n_observed['effective_exchange']
    weights=weights/weights.groupby(level=K).transform('sum')
    standard=pd.DataFrame({g:(q.survival_rate[g]*weights).groupby(level=K).sum() for g in ['no_exchange','effective_exchange']})
    raw=full[(full.season=='seasonal')&(full.exchange!='none')]
    rawp=raw.pivot(index=K,columns='birth_exchange_group',values='survival_rate')
    comp=phase.copy();comp['share']=comp.n_observed/comp.groupby(K+['birth_exchange_group']).n_observed.transform('sum')*100
    fig,axs=plt.subplots(2,2,figsize=(9.0,6.9),gridspec_kw={'height_ratios':[1.15,1]})
    for j,s in enumerate(SP):
        ax=axs[0,j];axstyle(ax,f'({chr(97+j)}) {SP_NAME[s]}: survival','Survival (%)')
        for k,g in enumerate(['no_exchange','effective_exchange']):
            a=[rawp.loc[s,g]]+[phase[(phase.spatial==s)&(phase.supply_phase==p)&(phase.birth_exchange_group==g)].survival_rate for p in PHASES]+[standard.loc[s,g]]
            require(all(len(v)==40 and v.notna().all() for v in a),'Invalid phase standardization.')
            ax.bar(np.arange(5)+(k-.5)*.34,[v.mean() for v in a],width=.32,yerr=[v.std(ddof=1) for v in a],color=GC[0 if k==0 else 2],edgecolor='#444444',linewidth=.5,error_kw={'elinewidth':.8,'capsize':2})
        ax.set_xticks(range(5),['All','Low','Middle','High','Adjusted']);ax.set_ylim(0,100);ax.set_xlim(-.55,4.55);ax.axvline(3.5,color='#777777',ls=':',lw=.8)
        ax=axs[1,j];axstyle(ax,f'({chr(99+j)}) {SP_NAME[s]}: birth timing','Births (%)')
        bottom=np.zeros(3)
        for p,c in zip(PHASES,['#E7D1A7','#A1A1AA','#397DB8']):
            v=np.array([comp[(comp.spatial==s)&(comp.supply_phase==p)&(comp.birth_exchange_group==g)].share.mean() for g in GROUP]);ax.bar(range(3),v,bottom=bottom,color=c,edgecolor='white',width=.65)
            for k,x in enumerate(v):
                if x>=7:ax.text(k,bottom[k]+x/2,f'{x:.1f}%',ha='center',va='center',fontsize=9,color='white' if p=='high' else '#222222')
            bottom+=v
        ax.set_xticks(range(3),['No\nexchange','Without\nchange','Effective\nexchange']);ax.set_ylim(0,100)
    handles=[Patch(facecolor=GC[k],edgecolor='#444444',label=GROUP_NAMES[k]) for k in [0,2]]+[Patch(facecolor=c,label=p.capitalize()+' supply') for p,c in zip(PHASES,['#E7D1A7','#A1A1AA','#397DB8'])]
    save(fig,'offspring_survival_birth_supply_phase',handles,ncol=3,bottom=.17,hspace=.50,wspace=.32)
    print('Raw and phase-standardized survival contrasts (pp):')
    print(pd.DataFrame({'raw':rawp.effective_exchange-rawp.no_exchange,'standardized':standard.effective_exchange-standard.no_exchange}).groupby(level='spatial').agg(['mean','std']).to_string())

def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=OUT)
    args = parser.parse_args()
    OUT = args.output_dir
    style();d,full,common,phase=load()
    fig1(d);fig2(d);fig3(full);fig4(common);fig5(full,phase)
    print('Done: five figures. Inputs unchanged.')

if __name__=='__main__':main()
