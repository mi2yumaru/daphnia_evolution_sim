"""Section 6.9, read-only plotting and seed-level analysis.
Run from repository root with section6_9_data_with_offspring.zip,
section6_6_data.zip, section6_5_daily_by_seed.csv.gz and
section6_5_offspring_by_seed.csv.gz. Requires numpy, pandas, matplotlib.
Writes six section-6.9 figures and CSVs; does not modify input archives.
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

K=['placement','season','exchange','seed']
P=['uniform','inside','near','far']
T=['constant','seasonal']
EX=['none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random']
EN=EX[1:]
LABEL=dict(zip(P,['Uniform','Inside','Near','Far']))
COL=dict(zip(P,['#397DB8','#40834E','#D2A05B','#805D9F']))
# Initial placement by marker; temporal condition by line type and fill.
PLACE_MARKER=dict(zip(P,['o','^','s','D']))
DECOMP_COL=['#555555','#E5C991','#A68CB9']
XL=['High','Mid','Evol. 0','Evol. R']
ST=['population_size','food_count','active_lineage_count','largest_lineage_share',
    'genetic_diversity_all','genetic_diversity_behavior','genetic_diversity_exchange',
    'average_gene_exchange_probability','average_gene_exchange_fraction',
    'std_gene_exchange_probability','std_gene_exchange_fraction']
BH=['average_energy','average_exploration_tendency','average_reproduction_timing','move_rate','total_eat_rate']
CT=['birth_count','death_count','gene_exchange_eligible_count','gene_exchange_event_count',
    'gene_exchange_effective_count','gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']
FCT=['exchange_events','effective_exchanges','selected_loci_total','changed_bits_total']
BC=['birth_'+x for x in ['exploration_tendency','site_fidelity','risk_tolerance','reproduction_timing','gene_exchange_probability','gene_exchange_fraction']]
def require(ok,msg):
    if not bool(ok): raise ValueError(msg)
def equal(a,b,msg):
    require(np.allclose(a,b,rtol=1e-8,atol=1e-8,equal_nan=True),msg)
def ratio(a,b):return a/b.where(b>0)
def read(root,v,n,cols=None):
    path = root / ('section6_9_data_with_offspring.zip' if v == 9 else f'section6_{v}_data.zip')
    with zipfile.ZipFile(path) as z:
        with z.open(f'section6_{v}_{n}.csv') as f:
            return pd.read_csv(f,usecols=cols)
def base(root,n,cols=None):
    # Older 6.6 exports lack the placement column in some tables.
    d=read(root,6,n,None if cols is None else list(dict.fromkeys(['group','spatial']+[c for c in cols if c!='placement'])))
    d=d.loc[d.group.eq('main_experiment_20') & d.spatial.eq('patch4')].copy()
    d['placement']='uniform'
    return d if cols is None else d[cols]
def both(root,n,cols=None):
    return pd.concat([base(root,n,cols),read(root,9,n,cols)],ignore_index=True)
def coverage(d,axis,values,n=400):
    require(not d.duplicated(K+[axis]).any(),axis+' duplicated')
    g=d.groupby(K)[axis].agg(lambda v:sorted(v.tolist()))
    require(len(g)==n and g.map(lambda v:v==values).all(),axis+' incomplete')
def stats(d,keys,metrics):
    q=d.groupby(keys,sort=False)[metrics].agg(['mean','std','count'])
    q.columns=[f'{a}_{b}' for a,b in q.columns];return q.reset_index()
def ratios(d):
    for k,n,b in [('eligible','gene_exchange_eligible_count','birth_count'),('event','gene_exchange_event_count','birth_count'),('effective','gene_exchange_effective_count','birth_count'),('changed','gene_exchange_changed_bit_count','gene_exchange_selected_loci_count'),('changes_per_birth','gene_exchange_changed_bit_count','birth_count')]:
        d[k]=ratio(d[n],d[b])
    return d
def paired(d,metrics,extra=()):
    kk=K[1:]+list(extra)
    base=d[d.placement.eq('uniform')].set_index(kk).sort_index()
    result=[]
    for p in P[1:]:
        v=d[d.placement.eq(p)].set_index(kk).sort_index()
        require(v.index.equals(base.index),'paired keys mismatch '+p)
        result.append((v[metrics]-base[metrics]).reset_index().assign(placement=p))
    return pd.concat(result,ignore_index=True)
def load(root):
    cols=K+['period','period_steps','alive_steps','population_end','population_min','food_respawn_rate']+ST+CT
    d0=base(root,'daily_by_seed',cols)
    bh=pd.read_csv(root/'section6_5_daily_by_seed.csv.gz',usecols=['spatial']+K[1:]+['period']+BH)
    bh=bh.query('spatial=="patch4"').drop(columns='spatial').assign(placement='uniform')
    d0=d0.merge(bh,on=K+['period'],validate='one_to_one')
    d=pd.concat([d0,read(root,9,'daily_by_seed',cols+BH)],ignore_index=True)
    coverage(d,'period',list(range(1825)))
    require(len(d)==730000 and d.alive_steps.eq(10).all() and d.period_steps.eq(10).all(),'daily coverage/alive')
    require(d[ST+BH+CT].notna().all().all(),'missing states/counts')
    require(((d.gene_exchange_effective_count<=d.gene_exchange_event_count)&(d.gene_exchange_event_count<=d.gene_exchange_eligible_count)&(d.gene_exchange_eligible_count<=d.birth_count)&(d.gene_exchange_changed_bit_count<=d.gene_exchange_selected_loci_count)).all(),'exchange counts')
    equal(d.genetic_diversity_all,(2*d.genetic_diversity_behavior+d.genetic_diversity_exchange)/3,'diversity')
    d['year']=d.period//365+1
    equal(d.groupby(K+['year']).food_respawn_rate.mean(),.02,'annual resource rate')
    annual=ratios(d.groupby(K+['year'])[ST+BH].mean().join(d.groupby(K+['year'])[CT].sum()).reset_index())
    yy=read(root,9,'yearly_by_seed'); yy['year']=yy.period+1
    zz=annual.query('placement!="uniform"').merge(yy,on=K+['year'],suffixes=('_new','_old'),validate='one_to_one')
    require(len(zz)==1500,'annual coverage')
    for c in ST+BH+CT:equal(zz[c+'_new'],zz[c+'_old'],'annual '+c)
    early=read(root,9,'early_steps_by_seed',K+['step','population_size','average_energy','active_lineage_count','average_exploration_tendency','food_count','food_respawn_rate']+CT)
    coverage(early,'step',list(range(1000)))
    e=early.assign(period=early.step//10).groupby(K+['period'])
    ref=d.query('period<100').set_index(K+['period']).sort_index()
    equal(e[CT].sum(),ref[CT],'early counts')
    equal(e[['population_size','active_lineage_count','average_energy']].mean(),ref[['population_size','active_lineage_count','average_energy']],'early states')
    f=read(root,9,'initial_founders_by_seed')
    coverage(f,'founder_id',list(range(100)))
    require(f.parent_id.isna().all() and f.founder_id.eq(f.organism_id).all() and f.birth_step.eq(0).all(),'founder records')
    require(f.death_step.notna().all() and f.death_step.le(400).all(),'founder death records')
    require(f.birth_x.between(0,99).all() and f.birth_y.between(0,99).all(),'founder coordinate')
    # Independently recompute toroidal distance to exact patch cells.
    xy=np.indices((100,100)).reshape(2,-1).T
    centers=np.array([[25,25],[25,75],[75,25],[75,75]])
    delta=np.abs(xy[:,None,:]-centers);delta=np.minimum(delta,100-delta)
    cells=xy[(delta**2).sum(axis=2).min(axis=1)<=49]
    require(len(cells)==596,'patch geometry')
    delta=np.abs(xy[:,None,:]-cells);delta=np.minimum(delta,100-delta)
    dist=np.sqrt((delta**2).sum(axis=2).min(axis=1)).reshape(100,100)
    equal(f.distance_to_patch,dist[f.birth_x.to_numpy(int),f.birth_y.to_numpy(int)],'distance')
    require(f.query('placement=="inside"').distance_to_patch.eq(0).all(),'inside')
    require(f.query('placement=="near"').distance_to_patch.gt(0).all() and f.query('placement=="near"').distance_to_patch.le(10).all(),'near')
    require(f.query('placement=="far"').distance_to_patch.ge(20).all(),'far')
    fk=K[1:]+['founder_id']; ff=f.query('placement=="uniform"').set_index(fk).sort_index()
    for p in P[1:]:
        v=f[f.placement.eq(p)].set_index(fk).sort_index()
        require(v.index.equals(ff.index),'founder pairing keys')
        equal(v[['lifespan']+BC],ff[['lifespan']+BC],'founder phenotype/lifespan pairing')
    val=read(root,9,'validation');require(len(val)==400 and not val.duplicated(K).any() and val.status.eq('ok').all() and val.early_steps.eq(1000).all() and val.founders.eq(100).all(),'validation')
    gf=both(root,'gene_flow_by_seed'); win=both(root,'gene_flow_windows_by_seed')
    w=both(root,'within_cross_by_seed'); lf=both(root,'lineage_founders_by_seed')
    edge=both(root,'gene_flow_edges_by_seed'); 
    coverage(win,'window_start',list(range(0,18250,100)))
    coverage(lf,'founder_id',list(range(100)))
    coverage(w,'cross_founder',[False,True])
    require(len(gf)==400 and not gf.duplicated(K).any(),'gene flow coverage')
    gg=gf.set_index(K).sort_index(); dg=d.groupby(K)[CT].sum();wg=win.groupby(K).sum(numeric_only=True)
    for gc,wc,dc in [('total_births','births','birth_count'),('exchange_events','exchange_events','gene_exchange_event_count'),('effective_exchanges','effective_exchanges','gene_exchange_effective_count'),('selected_loci_total','selected_loci_total','gene_exchange_selected_loci_count'),('changed_bits_total','changed_bits_total','gene_exchange_changed_bit_count')]:
        equal(gg[gc],dg[dc],gc+' daily');equal(gg[gc],wg[wc],gc+' windows')
    for c in ['cross_founder_events','cross_founder_effective_exchanges']:equal(gg[c],wg[c],c)
    ei=edge.groupby(K+['cross_founder'])[FCT].sum().reindex(w.set_index(K+['cross_founder']).index,fill_value=0)
    equal(ei,w.set_index(K+['cross_founder'])[FCT],'edges vs within/cross')
    equal(w.groupby(K)[FCT].sum(),gg[FCT],'within/cross vs total')
    equal(lf.groupby(K).final_alive_count.sum(),d.query('period==1824').set_index(K).population_end.sort_index(),'final population')
    zf=f.merge(lf,on=K+['founder_id'],validate='one_to_one')
    equal(zf[BC],zf[['founder_'+c[6:] for c in BC]],'founder phenotype vs lineage summary')
    # Actual initial individual survival and survival of its primary-parent lineage differ.
    for t in (50,100,200,400,1000):
        zf[f'founder_alive_{t}']=zf.death_step.gt(t).astype(int)
        zf[f'lineage_alive_{t}']=(~zf.is_extinct | zf.extinction_step.gt(t)).astype(int)
    for t in (50,100,200,400):
        equal(zf.groupby(K)[f'lineage_alive_{t}'].sum(),early[early.step.eq(t)].set_index(K).active_lineage_count.sort_index(),'lineage extinction vs step '+str(t))
    zf['energy_death']=zf.death_cause.eq('energy').astype(int)
    zf['lineage_final']=zf.final_alive_count.gt(0).astype(int)
    zf['inside_start']=zf.distance_to_patch.eq(0).astype(int)
    fkcols=['distance_to_patch','inside_start','energy_death','death_step','lineage_final']+[f'{v}_alive_{t}' for v in ('founder','lineage') for t in (50,100,200,400,1000)]
    init=zf.groupby(K)[fkcols].mean().reset_index()
    first=early.loc[early.population_size.ge(1000)].groupby(K).step.min().rename('first_1000')
    early_summary=early.groupby(K).agg(min_population=('population_size','min'),min_step=('population_size',lambda x:early.loc[x.idxmin(),'step']),population_step999=('population_size','last')).join(first).reset_index().merge(init,on=K,validate='one_to_one')
    # Time series for founders: exact records, not survival of descendants.
    surv=[]
    for t in range(0,401,10):
        tmp=f.assign(alive=f.death_step.gt(t).astype(float)).groupby(K).alive.mean().reset_index().assign(step=t)
        surv.append(tmp)
    surv=pd.concat(surv,ignore_index=True)
    last=win.query('window_start>=14600').groupby(K)[['births','effective_exchanges','cross_founder_effective_exchanges']].sum().reset_index()
    last['cross_last']=ratio(last.cross_founder_effective_exchanges,last.effective_exchanges)
    flow=gf.merge(last[K+['cross_last']],on=K,validate='one_to_one').query('exchange!="none"')
    # Non-overlapping 500-step bins; ratio of sums per trial. Last bin 250 steps.
    win['bin']=win.window_start//500
    times=win.groupby(K+['bin'])[['window_start','window_end','births','effective_exchanges','cross_founder_effective_exchanges']].agg({'window_start':'min','window_end':'max','births':'sum','effective_exchanges':'sum','cross_founder_effective_exchanges':'sum'}).reset_index().query('exchange!="none"')
    times['cross_share']=ratio(times.cross_founder_effective_exchanges,times.effective_exchanges)
    q=w.query('exchange!="none"').pivot(index=K,columns='cross_founder',values=['selected_loci_total','changed_bits_total'])
    q.columns=[f'{m}_{"c" if c else "s"}' for m,c in q.columns]
    q['qs']=ratio(q.changed_bits_total_s,q.selected_loci_total_s);q['qc']=ratio(q.changed_bits_total_c,q.selected_loci_total_c)
    q['w']=ratio(q.selected_loci_total_c,q.selected_loci_total_s+q.selected_loci_total_c)
    q['Q']=ratio(q.changed_bits_total_c+q.changed_bits_total_s,q.selected_loci_total_c+q.selected_loci_total_s)
    require(q[['qs','qc','w','Q']].notna().all().all(),'undefined full-period lineage change')
    equal(q.Q,(1-q.w)*q.qs+q.w*q.qc,'weighted change')
    q=q.reset_index()
    u=q.query('placement=="uniform"').set_index(K[1:]).sort_index()
    de=[]
    for p in P[1:]:
        v=q[q.placement.eq(p)].set_index(K[1:]).sort_index()
        require(v.index.equals(u.index),'decomposition pairing')
        wbar=(v.w+u.w)/2
        dd=pd.DataFrame({'gap':v.Q-u.Q,'comp':(v.w-u.w)*((v.qc-v.qs)+(u.qc-u.qs))/2,'rate':(1-wbar)*(v.qs-u.qs)+wbar*(v.qc-u.qc)}).reset_index().assign(placement=p)
        equal(dd.gap,dd.comp+dd.rate,'decomposition '+p)
        de.append(dd)
    de=pd.concat(de,ignore_index=True)
    return d,annual,early,early_summary,surv,zf,flow,times,q,de

def style():
    plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','Liberation Serif','DejaVu Serif'],'font.size':11,'axes.titlesize':12,'axes.labelsize':11,'legend.fontsize':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':300,'axes.grid':True,'grid.linestyle':'--','grid.alpha':.25,'axes.axisbelow':True})
def handles(points=False):
    return [Line2D([0],[0],color=COL[p],ls='None' if points else ('--' if t=='constant' else '-'),marker=PLACE_MARKER[p],markerfacecolor='white' if t=='constant' else COL[p],label=LABEL[p]+'-'+('C' if t=='constant' else 'S')) for p in P for t in T]
def prep(ax,title,ylabel,xlabel):
    ax.set_title(title,loc='left',fontweight='normal');ax.set_ylabel(ylabel);ax.set_xlabel(xlabel)
def line(ax,d,x,y,scale=1,band=False,markers=True):
    for p in P:
        for t in T:
            v=d[(d.placement==p)&(d.season==t)].groupby(x)[y].agg(['mean','std']).sort_index()
            xx=v.index.to_numpy(float);m=v['mean'].to_numpy()*scale;s=v['std'].to_numpy()*scale
            kw=dict(color=COL[p],ls='--' if t=='constant' else '-',lw=1.5)
            if band:
                ax.plot(xx,m,marker=PLACE_MARKER[p],mfc='white' if t=='constant' else COL[p],ms=3.5,markevery=(P.index(p)*2+T.index(t),max(9,len(xx)//8)),**kw);ax.fill_between(xx,m-s,m+s,color=COL[p],alpha=.10,linewidth=0)
            else: ax.errorbar(xx,m,yerr=s,marker=PLACE_MARKER[p] if markers else None,mfc='white' if t=='constant' else COL[p],ms=4,capsize=2,**kw)
def points(ax,d,y,scale=1):
    for i,p in enumerate(P):
        for j,t in enumerate(T):
            g=d[(d.placement==p)&(d.season==t)].groupby('exchange')[y].agg(['mean','std']).reindex(EN)
            ax.errorbar(np.arange(4)+(i*2+j-3.5)*.09,g['mean']*scale,yerr=g['std']*scale,fmt=PLACE_MARKER[p],ms=4,capsize=2,color=COL[p],mfc='white' if j==0 else COL[p])
    ax.set_xticks(range(4),XL)
def save(fig,out,name,legend=True,point=False,band=False):
    hh=handles(point)
    if legend:fig.legend(handles=hh,loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,.01))
    fig.tight_layout(rect=(0,.07 if legend else 0,1,1),h_pad=1.8,w_pad=2)
    fig.savefig(out/name,bbox_inches='tight');plt.close(fig)

def plots(out,d,a,e,es,surv,zf,flow,times,q,de):
    style()
    # Figure 1: early trajectory, direct founder survival, and lineage survival.
    fig,axs=plt.subplots(2,3,figsize=(14,8))
    for ax,y,title,yl,end in [(axs[0,0],'population_size','(a) Population: first 100 steps','Individuals',99),(axs[0,1],'population_size','(b) Population: first 1,000 steps','Individuals',999),(axs[1,0],'active_lineage_count','(d) Active founder lineages','Lineages',999),(axs[1,1],'average_energy','(e) Mean energy','Energy',999),(axs[1,2],'average_exploration_tendency','(f) Exploration','Trait value',999)]:
        line(ax,e[e.step.le(end)],'step',y,band=True);prep(ax,title,yl,'Elapsed steps');ax.set_xlim(0,end);ax.set_ylim(bottom=0)
    # Log scale preserves the early bottleneck and subsequent rapid increase.
    from matplotlib.ticker import FixedLocator, ScalarFormatter, NullLocator
    ax=axs[0,0];ax.set_yscale('log');ax.set_ylim(50,3000)
    ax.yaxis.set_major_locator(FixedLocator([50,100,200,500,1000,2000]))
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_ylabel('Individuals (log scale)')
    line(axs[0,2],surv,'step','alive',100,band=True);prep(axs[0,2],'(c) Initial individual survival','Surviving founders (%)','Elapsed steps');axs[0,2].set_ylim(0,105)
    save(fig,out,'initial_placement_early_dynamics.png',band=True)
    # Figure 2: annual population, behavior and opportunity.
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.7))
    for ax,(y,t,yl,s) in zip(axs.flat,[('population_size','(a) Population size','Individuals',1),('average_exploration_tendency','(b) Exploration','Trait value',1),('average_reproduction_timing','(c) Reproduction timing','Trait value',1),('eligible','(d) Exchange eligibility','Eligible births (%)',100)]):
        line(ax,a,'year',y,s);prep(ax,t,yl,'Year');ax.set_xticks(range(1,6));ax.set_ylim(bottom=0)
        if y=='eligible':ax.set_ylim(80,90)
    save(fig,out,'initial_placement_longterm_dynamics.png')
    # Figure 3: exchange traits, annual 10-seed SD.
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.7))
    for ax,(ex,y,t) in zip(axs.flat,[(EN[2],'probability','(a) Zero initial - probability'),(EN[2],'fraction','(b) Zero initial - fraction'),(EN[3],'probability','(c) Random initial - probability'),(EN[3],'fraction','(d) Random initial - fraction')]):
        line(ax,a[a.exchange.eq(ex)],'year','average_gene_exchange_'+y,scale=100);prep(ax,t,'Exchange '+y+' (%)','Year');ax.set_xticks(range(1,6));ax.set_ylim(bottom=0)
    save(fig,out,'initial_placement_exchange_traits.png')
    # Figure 4: genetic diversity and lineage structure.
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.7))
    for ax,(y,t,yl,s) in zip(axs.flat,[('genetic_diversity_all','(a) All loci','Genetic diversity',1),('genetic_diversity_behavior','(b) Behavior loci','Genetic diversity',1),('active_lineage_count','(c) Active lineages','Lineages',1),('largest_lineage_share','(d) Largest lineage','Population share (%)',100)]):
        line(ax,a,'year',y,s);prep(ax,t,yl,'Year');ax.set_xticks(range(1,6));ax.set_ylim(bottom=0)
        if y.startswith('genetic'):ax.set_ylim(0,.55)
        if y=='largest_lineage_share':ax.set_ylim(0,100)
    save(fig,out,'initial_placement_diversity_lineages.png')
    # Figure 5: frequency, realized change, cross-founder share and decomposition.
    fig,axs=plt.subplots(2,3,figsize=(15,8.4))
    last=a.query('year==5 and exchange!="none"')
    for ax,(y,t,yl) in zip(axs.flat[:3],[('event','(a) Exchange events','Births (%)'),('effective','(b) Effective exchanges','Births (%)'),('changed','(c) Changed loci','Selected loci changed (%)')]):
        points(ax,last,y,100);prep(ax,t,yl,'Gene-exchange condition');ax.set_ylim(bottom=0)
        if y!='changed':ax.set_ylim(0,100)
    ax=axs[1,0];points(ax,flow,'cross_founder_share_of_effective',100);prep(ax,'(d) Cross-lineage: five years','Cross-lineage / effective (%)','Gene-exchange condition')
    ax=axs[1,1];points(ax,flow,'cross_last',100);prep(ax,'(e) Cross-lineage: final year','Cross-lineage / effective (%)','Gene-exchange condition')
    ax=axs[1,2]
    for i,p in enumerate(P[1:]):
        v=de[de.placement.eq(p)].groupby('season')[['gap','comp','rate']].agg(['mean','std']).reindex(T)
        for j,t in enumerate(T):
            for k,(c,color) in enumerate(zip(['gap','comp','rate'],DECOMP_COL)):
                x=i*2+j+(k-1)*.24
                ax.bar(x,v.loc[t,(c,'mean')]*100,.22,yerr=v.loc[t,(c,'std')]*100,color=color,edgecolor='#444444',linewidth=.5,capsize=2)
    ax.set_xticks(range(6),[LABEL[p]+'\n'+('C' if t=='constant' else 'S') for p in P[1:] for t in T]);ax.axhline(0,color='black',lw=.8)
    ax.legend(handles=[Patch(facecolor=c,edgecolor='#444444',linewidth=.5,label=l) for c,l in zip(DECOMP_COL,['Total','Composition','Within-type rate'])],frameon=False,fontsize=8)
    prep(ax,'(f) Gap vs. uniform','Difference (pp)','Initial placement')

    # Unify y-axis limits for cross-lineage comparisons.
    for ax in (axs[1,0], axs[1,1]):
        ax.set_ylim(-10,80)
        ax.set_yticks(range(-10,81,10))

    save(fig,out,'initial_placement_exchange_flow.png',point=True)


def offspring_extension(root, out, tables, annual):
    """Validate newly exported birth outcomes and use the matched H400 cohort."""
    g=K+['birth_exchange_group']
    ms=['survival_rate','reproduction_rate','mean_offspring','mean_offspring_among_reproduced']
    counts=['n_observed','n_survived','n_reproduced','total_offspring']
    extra=read(root,9,'offspring_by_seed')
    validation=read(root,9,'offspring_validation')
    require(len(validation)==300 and not validation.duplicated(K).any() and validation.status.eq('ok').all(),'offspring validation')
    require(len(extra)==16860,'unexpected offspring data row count')
    full=extra.query('cohort=="full_horizon" and stratum=="all" and horizon_steps==200').set_index(g).sort_index()
    ref=read(root,9,'offspring_reference_by_seed').set_index(g).sort_index()
    require(len(full)==900 and full.index.equals(ref.index),'H200 reference keys')
    equal(full[['n_observed']+ms[:3]],ref[['n_observed']+ms[:3]],'H200 reference outcomes')
    vv=validation.set_index(K).sort_index()
    equal(full.groupby(K).n_observed.sum(),vv.observed_H200,'H200 observed counts')
    equal(annual.query('placement!="uniform"').groupby(K).birth_count.sum(),vv.raw_births,'raw birth counts')
    original=pd.read_csv(root/'section6_5_offspring_by_seed.csv.gz')
    original=original.query('spatial=="patch4"').assign(placement='uniform')
    cohort=pd.concat([original,extra],ignore_index=True).query('cohort=="common_400" and stratum=="all"').copy()
    require(len(cohort)==3600 and not cohort.duplicated(g+['horizon_steps']).any(),'common H400 rows/keys')
    require(cohort.groupby(g).horizon_steps.agg(lambda v:sorted(v)==[100,200,400]).all(),'H400 horizons')
    require(cohort.groupby(g).n_observed.nunique().eq(1).all(),'common H400 cohort counts')
    require((cohort[counts]>=0).all().all(),'negative birth outcome counts')
    require((cohort.n_survived<=cohort.n_observed).all() and (cohort.n_reproduced<=cohort.n_observed).all() and (cohort.total_offspring>=cohort.n_reproduced).all(),'invalid birth outcome counts')
    for metric,n,d in zip(ms,['n_survived','n_reproduced','total_offspring','total_offspring'],['n_observed','n_observed','n_observed','n_reproduced']):
        equal(cohort[metric],ratio(cohort[n],cohort[d]),metric+' recomputed')
    require(cohort.query('horizon_steps==400').n_survived.eq(0).all(),'surviving individuals at H400')
    require(cohort.sort_values('horizon_steps').groupby(g).n_survived.diff().dropna().le(0).all(),'survival not monotone')
    for col in ['n_reproduced','total_offspring']:
        require(cohort.sort_values('horizon_steps').groupby(g)[col].diff().dropna().ge(0).all(),col+' not monotone')
    # Validate exact year-level lineage counts for the three added placements.
    yearly=read(root,9,'within_cross_yearly_by_seed')
    require(len(yearly)==3000 and not yearly.duplicated(K+['year','cross_founder']).any(),'yearly lineage keys')
    require(yearly.groupby(K+['cross_founder']).year.agg(lambda v:sorted(v)==[1,2,3,4,5]).all(),'yearly lineage coverage')
    w=read(root,9,'within_cross_by_seed').set_index(K+['cross_founder']).sort_index()
    equal(yearly.groupby(K+['cross_founder'])[FCT].sum(),w[FCT],'yearly lineage totals')
    ar=annual.query('placement!="uniform"').set_index(K+['year']).sort_index()
    equal(yearly.groupby(K+['year'])[FCT].sum(),ar[['gene_exchange_event_count','gene_exchange_effective_count','gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']],'yearly lineage vs annual')
    # Undefined zero-count groups are kept missing, never imputed.
    pv=cohort.query('exchange!="none"').pivot(index=K+['horizon_steps'],columns='birth_exchange_group',values=ms)
    od=pd.DataFrame({m:pv[m].effective_exchange-pv[m].no_exchange for m in ms})
    od['eff_minus_nochange']=pv.mean_offspring.effective_exchange-pv.mean_offspring.exchange_no_change
    od=od.reset_index()
    require(len(od)==960 and not od.duplicated(K+['horizon_steps']).any() and od.notna().all().all(),'H400 contrast coverage')
    mm=ms+['eff_minus_nochange']
    lifetime=od.query('horizon_steps==400').copy()
    require(len(lifetime)==320,'lifetime trial coverage')
    pp=paired(lifetime,mm)
    def signed_summary(data,keys,metrics):
        ss=stats(data,keys,metrics)
        ns=data.groupby(keys,sort=False)[metrics].agg(lambda x:int((x>0).sum())).reset_index()
        ns=ns.rename(columns={m:m+'_positive' for m in metrics})
        return ss.merge(ns,on=keys,validate='one_to_one')
    tables['offspring_H400_by_seed']=od
    tables['offspring_H400_horizon_summary']=signed_summary(od,['placement','season','horizon_steps'],mm)
    tables['offspring_H400_lifetime_by_condition']=signed_summary(lifetime,['placement','season','exchange'],mm)
    tables['offspring_H400_lifetime_pooled']=signed_summary(lifetime,['placement','season'],mm)
    tables['offspring_H400_lifetime_by_placement']=signed_summary(lifetime,['placement'],mm)
    tables['offspring_H400_paired_by_seed']=pp
    tables['offspring_H400_paired_summary']=signed_summary(pp,['placement','season','exchange'],mm)
    tables['offspring_H400_paired_pooled']=signed_summary(pp,['placement'],mm)
    tables['offspring_H400_cohort_counts']=cohort.groupby(['placement','season','horizon_steps'])[counts].sum().reset_index()
    yearly['q']=ratio(yearly.changed_bits_total,yearly.selected_loci_total)
    tables['within_cross_yearly_summary']=stats(yearly.query('exchange!="none"'),['placement','season','exchange','year','cross_founder'],['q'])
    # Figure 6: use the same color and seasonal coding as figures 1–5.
    style()
    fig,axs=plt.subplots(2,2,figsize=(11.8,8.5))
    for ax,m,title,ylabel,scale in [
        (axs[0,0],'mean_offspring','(a) Mean offspring: effective - none','Difference (offspring)',1),
        (axs[0,1],'reproduction_rate','(b) Reproduction experience: effective - none','Difference (pp)',100)]:
        for pl in P:
            for t in T:
                z=od[(od.placement==pl)&(od.season==t)].groupby('horizon_steps')[m].agg(['mean','std']).reindex([100,200,400])
                ax.errorbar(z.index,z['mean']*scale,yerr=z['std']*scale,color=COL[pl],
                    ls='--' if t=='constant' else '-',marker=PLACE_MARKER[pl],
                    mfc='white' if t=='constant' else COL[pl],ms=4,capsize=2,lw=1.5)
        ax.axhline(0,color='black',lw=.8);ax.set_xticks([100,200,400])
        prep(ax,title,ylabel,'Observation horizon (steps)')
    for ax,m,title in [(axs[1,0],'mean_offspring','(c) Lifetime offspring: effective - none'),
                         (axs[1,1],'eff_minus_nochange','(d) Lifetime offspring: effective - no change')]:
        points(ax,lifetime,m);ax.axhline(0,color='black',lw=.8)
        prep(ax,title,'Difference (offspring)','Gene-exchange condition')
    # Common y-scale for lifetime contrasts, with no clipped SD.
    limits=[ax.get_ylim() for ax in axs[1]]
    for ax in axs[1]:ax.set_ylim(min(x[0] for x in limits),max(x[1] for x in limits))
    hh=handles(True)
    for h,t in zip(hh,T*len(P)):h.set_linestyle('--' if t=='constant' else '-')
    fig.legend(handles=hh,loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,.01))
    fig.tight_layout(rect=(0,.08,1,1),h_pad=1.8,w_pad=2.0)
    fig.savefig(out/'initial_placement_offspring_outcomes.png',bbox_inches='tight');plt.close(fig)
    print('Validated 300 additional H200 references, 400 H400 cohorts, zero survivors at H400, yearly lineage totals.',flush=True)
    print('H400 observed individuals:',int(cohort.query('horizon_steps==400').n_observed.sum()),flush=True)

def main():
    pa=argparse.ArgumentParser(description=__doc__);pa.add_argument('--root',type=Path,default=DATA_ROOT);pa.add_argument('--output-dir',type=Path,default=None)
    args=pa.parse_args();root=args.root.resolve();out=(args.output_dir or ROOT/'results/thesis_figures').resolve();out.mkdir(parents=True,exist_ok=True)
    data=load(root)
    print('Validated 400 runs, 730000 daily rows, 400000 early steps, 40000 founders.',flush=True)
    outputs(out,*data,root=root)

def outputs(out,d,a,e,es,surv,zf,flow,times,q,de,root=None):
    earlymetrics=['distance_to_patch','inside_start','min_population','min_step','first_1000','energy_death','death_step','founder_alive_100','founder_alive_200','lineage_alive_100','lineage_alive_400','lineage_alive_1000','lineage_final']
    finalmetrics=['population_size','average_exploration_tendency','average_reproduction_timing','eligible','genetic_diversity_behavior','active_lineage_count','largest_lineage_share']
    tr=['average_gene_exchange_probability','average_gene_exchange_fraction','std_gene_exchange_probability','std_gene_exchange_fraction']
    aa=a.query('year==5');tt=aa[aa.exchange.isin(EN[2:])]
    dp=paired(tt,tr)
    pfinal=paired(aa,finalmetrics)
    pex=paired(aa.query('exchange!="none"'),['event','effective','changed','changes_per_birth'])
    eb=ratios(e.assign(bin=e.step//20).groupby(K+['bin'])[CT].sum().reset_index())
    tables={
        'early_eligibility':stats(eb,['placement','season','bin'],['eligible']),
        'early_by_seed':es,'table1_early':stats(es,['placement','season'],earlymetrics),
        'annual_by_seed':a,'annual_summary':stats(a,['placement','season','year'],ST+BH+['eligible']),
        'table2_longterm':stats(a.query('year in [1,5]'),['placement','season','year'],finalmetrics),
        'table3_traits':stats(tt,['placement','season','exchange'],tr),
        'traits_paired_by_seed':dp,'traits_paired_summary':stats(dp,['placement','season','exchange'],tr),
        'final_paired_by_seed':pfinal,'exchange_paired_by_seed':pex,
        'exchange_final':stats(aa.query('exchange!="none"'),['placement','season','exchange'],['event','effective','changed','changes_per_birth']),
        'flow_summary':stats(flow,['placement','season','exchange'],['cross_founder_share_of_effective','cross_last','cross_founder_effective_per_birth']),
        'flow_timecourse':stats(times,['placement','season','exchange','bin'],['cross_share']),
        'within_cross_summary':stats(q,['placement','season','exchange'],['qs','qc','w','Q']),
        'decomposition_by_seed':de,'table4_decomposition':stats(de,['placement','season','exchange'],['gap','comp','rate']),
        'decomposition_pooled':stats(de,['placement','season'],['gap','comp','rate']),
    }
    if root is not None:
        ref=read(root,9,'offspring_reference_by_seed')
        require(len(ref)==900 and ref.horizon_steps.eq(200).all(),'H200 additional reference')
        optional=root/'section6_5_offspring_by_seed.csv.gz'
        if optional.is_file():
            v=pd.read_csv(optional)
            v=v.query('spatial=="patch4" and cohort=="full_horizon" and stratum=="all" and horizon_steps==200').assign(placement='uniform')
            require(len(v)==300,'H200 baseline reference')
            ref=pd.concat([ref,v],ignore_index=True)
        require(not ref.duplicated(K+['birth_exchange_group']).any(),'H200 duplicate group')
        ms=['survival_rate','reproduction_rate','mean_offspring']
        pv=ref.query('exchange!="none"').pivot(index=K,columns='birth_exchange_group',values=ms)
        od=pd.DataFrame({m:pv[m].effective_exchange-pv[m].no_exchange for m in ms}).reset_index()
        require(len(od)==(320 if optional.is_file() else 240) and od[ms].notna().all().all(),'H200 coverage')
        tables['offspring_H200_by_seed']=od
        tables['offspring_H200_summary']=stats(od,['placement','season','exchange'],ms)
    require(root is not None,'repository root required for offspring extension')
    offspring_extension(root,out,tables,a)
    for n,v in tables.items():v.to_csv(out/f'section6_9_{n}.csv',index=False)
    plots(out,d,a,e,es,surv,zf,flow,times,q,de)
    print(f'Finished: 6 figures, {len(tables)} CSVs in {out}',flush=True)
if __name__=='__main__':main()
