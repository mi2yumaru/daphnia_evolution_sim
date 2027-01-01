"""Section 6.9: read-only initial-placement extraction (300 new runs + early logs/founders from 100 uniform runs).
Optional --with-offspring reads the full lineage logs of 300 new runs. No simulation is run.
"""
from pathlib import Path
import sys

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
from itertools import product
import argparse
import zipfile
import tempfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
PATCH = 'initial_placement_300'
MAIN = 'main_experiment_20'
PLACEMENTS = ('inside','near','far')
EXCHANGES = ('none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random')
STEPS, DAY, YEAR, WINDOW = 18250, 10, 3650, 100
SEEDS = range(10)
KEY = ['group','condition','spatial','placement','season','exchange','seed']
META = KEY[:-1]
DIVERSITY = ['genetic_diversity_all','genetic_diversity_behavior','genetic_diversity_exchange','genotype_diversity','unique_genotype_ratio']
STATES = ['population_size','food_count','food_respawn_rate','active_lineage_count','largest_lineage_share','average_generation','std_generation','max_generation',*DIVERSITY,'average_gene_exchange_probability','average_gene_exchange_fraction','std_gene_exchange_probability','std_gene_exchange_fraction']
COUNTS = ['birth_count','death_count','gene_exchange_eligible_count','gene_exchange_event_count','gene_exchange_effective_count','gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']
STATES += ['average_energy','std_energy','average_age','std_age','patch_area','outside_area','food_in','food_out','density_in','density_out','density_ratio','density_pre_in','density_pre_out','birth_rate','death_rate','age_death_rate','energy_death_rate','move_rate','total_eat_rate','eat_after_move_rate','eat_without_move_rate','mean_consumers_per_shared_food','mean_consumers_per_shared_food_when_shared','shared_food_cell_ratio','shared_food_consumer_ratio','std_consumers_per_shared_food',*[f'{prefix}_{trait}' for prefix in ('average','std') for trait in ('exploration_tendency','site_fidelity','risk_tolerance','reproduction_timing')]]
COUNTS += ['food_respawn_count','food_consumed_count','food_respawn_in','food_respawn_out','food_consumed_in','food_consumed_out','age_death_count','energy_death_count','move_count','non_move_count','eat_count','eat_after_move_count','eat_without_move_count','shared_food_cell_count','shared_food_consumer_count']
DAILY = ['seed','period','start_step','end_step','period_steps','alive_steps','population_end','population_min',*STATES,*COUNTS]
FLOW = {'births':'birth_count','exchange_events':'gene_exchange_event_count','effective_exchanges':'gene_exchange_effective_count','selected_loci_total':'gene_exchange_selected_loci_count','changed_bits_total':'gene_exchange_changed_bit_count'}
CROSS = ['cross_founder_events','cross_founder_effective_exchanges']
AUX = ['gene_flow','gene_flow_windows','gene_flow_edges','gene_flow_founders','lineage_founders']

def require(ok,msg):
    if not ok: raise ValueError(msg)

def conditions(group):
    require(group in (PATCH,MAIN), 'Unknown group')
    return list(product(('patch4',),PLACEMENTS if group==PATCH else ('uniform',),('constant','seasonal'),EXCHANGES))

def condpath(group,s,p,t,e):
    return f'{s}/{p}/{t}/{e}' if group==PATCH else f'{s}/{t}/{e}'

def trialkey(group,s,p,t,e,seed):
    return (group,f'{group}/{condpath(group,s,p,t,e)}',s,p,t,e,seed)

def expected(group):
    return {trialkey(group,s,p,t,e,i) for s,p,t,e in conditions(group) for i in SEEDS}

def keys(d): return set(d[KEY].itertuples(index=False,name=None))

def read(path, cols=None):
    if not path.is_file(): raise FileNotFoundError(f'Missing input: {path}')
    return pd.read_csv(path,usecols=cols)

def ints(d, cols, label):
    for c in cols:
        v=pd.to_numeric(d[c],errors='raise').to_numpy(dtype=float)
        require(np.isfinite(v).all() and (v>=0).all() and (v==np.floor(v)).all(),f'{label}: invalid integer count {c}')

def close(a,b,label):
    require(np.allclose(np.asarray(a,dtype=float),np.asarray(b,dtype=float),rtol=1e-8,atol=1e-9,equal_nan=True),label)

def same(a,b,label):
    require(a.index.equals(b.index),f'{label}: key mismatch')
    close(a,b,label)

def daily_group(base,group,raw=None):
    frames=[]
    for s,p,t,e in conditions(group):
        path=base/group/'daily_by_seed'/condpath(group,s,p,t,e)/'daily_by_seed.csv.gz'
        if path.is_file():
            d=read(path,DAILY)
        else:
            require(raw is not None,f'Missing {path}; raw root required for fallback')
            from src import export_thesis_analysis as original
            import yaml
            cond=next(c for c in original.conditions(group) if c.path==condpath(group,s,p,t,e))
            blocks=[]
            for seed in SEEDS:
                folder=raw/condpath(group,s,p,t,e)/f'seed_{seed}'
                with (folder/'config_used.yaml').open(encoding='utf-8') as f:
                    original.check_config(yaml.safe_load(f),cond,seed)
                log=raw_trial(raw,group,s,p,t,e,seed)/'log.csv'
                stamp=log.stat()
                x=original.prepare_log(pd.read_csv(log,usecols=lambda k:k in original.RAW))
                require((stamp.st_size,stamp.st_mtime_ns)==(log.stat().st_size,log.stat().st_mtime_ns),f'Log changed: {log}')
                blocks.append(original.period_summary(x,DAY).assign(seed=seed)[DAILY])
                print(f'Reconstructed daily: {s}/{t}/{e}/seed_{seed}',flush=True)
            d=pd.concat(blocks,ignore_index=True)
        n=STEPS//DAY
        require(len(d)==len(SEEDS)*n and not d.duplicated(['seed','period']).any(),f'{path}: invalid row count or duplicate')
        require(set(d.seed)==set(SEEDS) and set(d.period)==set(range(n)),f'{path}: seed/day mismatch')
        ints(d,['seed','period','start_step','end_step','period_steps','alive_steps','population_end','population_min',*COUNTS],path)
        require(d.start_step.eq(d.period*DAY).all() and d.end_step.eq(d.start_step+DAY-1).all() and d.period_steps.eq(DAY).all(),f'{path}: period bounds')
        require(d.alive_steps.le(DAY).all(),f'{path}: alive_steps')
        b,c,x,y=(d[k] for k in ('birth_count','gene_exchange_eligible_count','gene_exchange_event_count','gene_exchange_effective_count'))
        require(((y<=x)&(x<=c)&(c<=b)).all(),f'{path}: Y <= X <= C <= B violated')
        require(d.gene_exchange_changed_bit_count.le(d.gene_exchange_selected_loci_count).all(),f'{path}: changed exceeds selected')
        require(d.patch_area.eq(596).all() and d.outside_area.eq(9404).all(),f'{path}: unexpected patch geometry')
        for c in STATES:
            v=d[c].dropna(); require(np.isfinite(v).all() and v.ge(0).all(),f'{path}: invalid state {c}')
        for c in DIVERSITY+['largest_lineage_share']:
            v=d[c].dropna(); require(v.le(.5+1e-10 if c.startswith('genetic_diversity_') else 1+1e-10).all(),f'{path}: out of range {c}')
        close(d.genetic_diversity_all,(2*d.genetic_diversity_behavior+d.genetic_diversity_exchange)/3,f'{path}: locus diversity identity')
        for k,v in zip(META,trialkey(group,s,p,t,e,0)[:-1]): d[k]=v
        d['resource_rate']=.02
        d['simulation_day']=d.period+1
        d['year']=d.start_step//YEAR+1
        d['day_of_year']=d.period%(YEAR//DAY)+1
        frames.append(d[[*KEY,'resource_rate',*[c for c in DAILY if c!='seed'],'simulation_day','year','day_of_year']])
        print(f'Daily OK: {group}/{s}/{t}/{e}',flush=True)
    return pd.concat(frames,ignore_index=True)

def check_annual(base,group,d):
    a=read(base/group/'yearly_by_seed.csv',[*KEY,'period',*DIVERSITY,*COUNTS,'alive_steps','population_size','food_count','food_respawn_rate'])
    require(len(a)==len(expected(group))*5 and keys(a)==expected(group) and not a.duplicated(KEY+['period']).any() and set(a.period)==set(range(5)),f'{group}: annual keys')
    g=d.assign(period=d.year-1).groupby(KEY+['period'],sort=True)
    a=a.set_index(KEY+['period']).sort_index()
    same(g[COUNTS+['alive_steps']].sum(),a[COUNTS+['alive_steps']],f'{group}: daily/annual counts')
    m=g[DIVERSITY].mean(); m.loc[a.alive_steps.lt(YEAR),:]=np.nan
    same(m,a[DIVERSITY],f'{group}: daily/annual diversity')
    stable=['population_size','food_count','food_respawn_rate']
    same(g[stable].mean(),a[stable],f'{group}: daily/annual population/resource')
    return a.reset_index()

def auxiliary(base,group,d):
    a={k:read(base/group/'auxiliary'/f'{k}_by_seed.csv') for k in AUX}
    exp=expected(group)
    for k,f in a.items():
        kk=keys(f)
        require(kk<=exp and (k=='gene_flow_edges' or kk==exp),f'{group}: {k} unexpected/missing trials')
    summary=a['gene_flow']; w=a['gene_flow_windows']; ed=a['gene_flow_edges']; gf=a['gene_flow_founders']; lf=a['lineage_founders']
    require(not summary.duplicated(KEY).any(),f'{group}: duplicate flow summary')
    require(len(w)==len(exp)*len(range(0,STEPS,WINDOW)) and not w.duplicated(KEY+['window_start']).any(),f'{group}: window keys')
    require(set(w.window_start)==set(range(0,STEPS,WINDOW)) and w.window_end.eq(np.minimum(w.window_start+WINDOW-1,STEPS-1)).all(),f'{group}: window bounds')
    for f in (gf,lf):
        require(len(f)==len(exp)*100 and not f.duplicated(KEY+['founder_id']).any() and f.groupby(KEY).founder_id.nunique().eq(100).all(),f'{group}: founder keys')
    require(not ed.duplicated(KEY+['donor_founder_id','recipient_founder_id']).any(),f'{group}: duplicate edges')
    for f,cols in [(w,list(FLOW)+CROSS),(summary,['total_births',*list(FLOW)[1:],*CROSS,'donor_founder_edges']),(ed,list(FLOW)[1:]),(lf,['final_alive_count'])]: ints(f,cols,group)
    idx=KEY+['window_start']; dw=d.assign(window_start=d.start_step//WINDOW*WINDOW).groupby(idx)[list(FLOW.values())].sum().rename(columns={v:k for k,v in FLOW.items()}).sort_index()
    same(dw,w.set_index(idx)[list(FLOW)].sort_index(),f'{group}: daily/window counts')
    s=summary.set_index(KEY).sort_index(); sums=w.groupby(KEY)[list(FLOW)+CROSS].sum().rename(columns={'births':'total_births'}).sort_index()
    same(sums,s[sums.columns],f'{group}: window/total counts')
    # All edges include within-founder edges and events with no change.
    ed=ed.assign(cross_founder=ed.donor_founder_id.ne(ed.recipient_founder_id))
    require(ed.effective_exchanges.le(ed.exchange_events).all() and ed.changed_bits_total.le(ed.selected_loci_total).all(),f'{group}: edge count bounds')
    evcols=list(FLOW)[1:]; es=ed.groupby(KEY)[evcols].sum().reindex(s.index,fill_value=0)
    same(es,s[evcols],f'{group}: edge/total counts')
    cross=ed[ed.cross_founder].groupby(KEY)[['exchange_events','effective_exchanges']].sum().reindex(s.index,fill_value=0); cross.columns=CROSS
    same(cross,s[CROSS],f'{group}: cross-founder counts')
    same(ed.groupby(KEY).size().reindex(s.index,fill_value=0),s.donor_founder_edges,f'{group}: edge count')
    final=d[d.period.eq(STEPS//DAY-1)].set_index(KEY).population_end.sort_index()
    same(lf.groupby(KEY).final_alive_count.sum().sort_index(),final,f'{group}: final population by founder')
    same(gf.groupby(KEY).lineage_births.sum().sort_index(),s.total_births,f'{group}: births by founder')
    # A separate full-run aggregate makes the within/cross comparison explicit.
    idx2=pd.MultiIndex.from_tuples([(*key,c) for key in sorted(exp) for c in (False,True)],names=KEY+['cross_founder'])
    rel=ed.groupby(KEY+['cross_founder'])[evcols].sum().reindex(idx2,fill_value=0).reset_index()
    rel['effective_per_event']=rel.effective_exchanges.div(rel.exchange_events.where(rel.exchange_events.gt(0)))
    rel['changed_per_selected_locus']=rel.changed_bits_total.div(rel.selected_loci_total.where(rel.selected_loci_total.gt(0)))
    rel['changed_per_event']=rel.changed_bits_total.div(rel.exchange_events.where(rel.exchange_events.gt(0)))
    rel['changed_per_effective']=rel.changed_bits_total.div(rel.effective_exchanges.where(rel.effective_exchanges.gt(0)))
    a['gene_flow_edges']=ed; a['within_cross']=rel
    print(f'Auxiliary OK: {group}',flush=True)
    return a


GROUPS=('no_exchange','exchange_no_change','effective_exchange')
TRAITS=('exploration_tendency','site_fidelity','risk_tolerance','reproduction_timing','gene_exchange_probability','gene_exchange_fraction')
BCOLS=['birth_'+t for t in TRAITS]
COLS=['organism_id','parent_id','birth_step','death_step','gene_exchange_occurred','gene_exchange_changed_bit_count','gene_exchange_selected_loci_count','founder_id','gene_exchange_donor_founder_id',*BCOLS]
LAST=18249

def phases(d,season):
    # Rank within each year. In ties use smaller day index, same for all seeds.
    require(len(d)==1825 and np.array_equal(d.period.to_numpy(),np.arange(1825)), 'Invalid daily rate series')
    out=np.full(1825,'middle',dtype=object)
    if season=='constant': out[:]='constant';return out
    for y in range(5):
        z=d.iloc[y*365:(y+1)*365]; lo=z.sort_values(['food_respawn_rate','period'],ascending=[True,True]).period.iloc[:92].to_numpy(); hi=z.sort_values(['food_respawn_rate','period'],ascending=[False,True]).period.iloc[:92].to_numpy()
        require(len(np.intersect1d(lo,hi))==0,'Low and high supply days overlap')
        out[lo]='low';out[hi]='high'
    return out

def load_lineage(path,phase):
    d=pd.read_csv(path,usecols=COLS)
    for c in ('organism_id','parent_id','birth_step','death_step','gene_exchange_changed_bit_count',*BCOLS): d[c]=pd.to_numeric(d[c],errors='raise')
    require(d.organism_id.notna().all() and d.organism_id.is_unique,f'{path}: invalid ID')
    b=d.birth_step; require(b.notna().all() and b.between(0,LAST).all() and np.equal(b,np.floor(b)).all(),f'{path}: invalid birth step')
    require((d.death_step.isna()|((d.death_step>=b)&(d.death_step<=LAST))).all(),f'{path}: invalid death step')
    flags=d.gene_exchange_occurred.fillna(False).astype(str).str.strip().str.lower()
    require(flags.isin(['true','false','1','0','yes','no']).all(),f'{path}: invalid exchange flag')
    event=flags.isin(['true','1','yes']);change=d.gene_exchange_changed_bit_count.fillna(0)
    require(change.ge(0).all() and not ((change>0)&~event).any(),f'{path}: inconsistent exchange flag')
    d['birth_exchange_group']=np.select([change.gt(0),event],['effective_exchange','exchange_no_change'],default='no_exchange')
    children=d.loc[d.parent_id.notna(),['organism_id','parent_id','birth_step']].copy()
    parent_birth=children.parent_id.map(d.set_index('organism_id').birth_step)
    require(parent_birth.notna().all(),f'{path}: missing parent record')
    elapsed=children.birth_step-parent_birth
    # Match original analyzer: strictly later child birth and within horizon.
    children['elapsed']=elapsed
    observed=d.loc[d.parent_id.notna(),['organism_id','parent_id','birth_step','death_step','birth_exchange_group',*BCOLS]].copy()
    observed['birth_year']=(observed.birth_step//3650+1).astype(int)
    observed['supply_phase']=phase[(observed.birth_step//10).astype(int).to_numpy()]
    for c in BCOLS:
        require(observed[c].notna().all() and observed[c].between(0,.5 if c.endswith('exchange_fraction') else 1).all(),f'{path}: invalid {c}')
    # Additional exact annual within/cross counts from the same raw lineage read.
    selected=pd.to_numeric(d.gene_exchange_selected_loci_count,errors='raise')
    founder=pd.to_numeric(d.founder_id,errors='raise')
    donor=pd.to_numeric(d.gene_exchange_donor_founder_id,errors='raise')
    require(founder.notna().all() and donor[event].notna().all() and d.parent_id[event].notna().all(),f'{path}: invalid founder IDs')
    require(selected.notna().all() and selected.ge(0).all() and change.le(selected).all() and np.equal(selected,np.floor(selected)).all() and np.equal(change,np.floor(change)).all(),f'{path}: invalid selected/changed loci')
    require(not ((~event)&(selected.gt(0)|donor.notna())).any(),f'{path}: donor without event')
    ev=pd.DataFrame({'year':(b[event]//YEAR+1).astype(int),'cross_founder':founder[event].ne(donor[event]),'exchange_events':1,'effective_exchanges':change[event].gt(0).astype(int),'selected_loci_total':selected[event].astype(int),'changed_bits_total':change[event].astype(int)})
    cols=['exchange_events','effective_exchanges','selected_loci_total','changed_bits_total']
    idx=pd.MultiIndex.from_product([range(1,6),(False,True)],names=['year','cross_founder'])
    rel=ev.groupby(['year','cross_founder'])[cols].sum().reindex(idx,fill_value=0).reset_index()
    rel['changed_per_selected_locus']=rel.changed_bits_total/rel.selected_loci_total.where(rel.selected_loci_total.gt(0))
    rel['effective_per_event']=rel.effective_exchanges/rel.exchange_events.where(rel.exchange_events.gt(0))
    rel['changed_per_event']=rel.changed_bits_total/rel.exchange_events.where(rel.exchange_events.gt(0))
    rel['changed_per_effective']=rel.changed_bits_total/rel.effective_exchanges.where(rel.effective_exchanges.gt(0))
    return observed,children,rel

def outcomes(obs,children,h,cutoff):
    d=obs.loc[obs.birth_step<=LAST-cutoff].copy()
    d['survived']=(d.death_step.isna()|(d.death_step>d.birth_step+h)).astype(int)
    counts=children.loc[children.elapsed.gt(0)&children.elapsed.le(h)].groupby('parent_id').size()
    d['offspring']=d.organism_id.map(counts).fillna(0).astype(int)
    d['reproduced']=d.offspring.gt(0).astype(int)
    return d

def summarize(d,keys):
    z=d.groupby(keys,sort=False,observed=True).agg(n_observed=('organism_id','size'),n_survived=('survived','sum'),n_reproduced=('reproduced','sum'),total_offspring=('offspring','sum'),**{c+'_mean':(c,'mean') for c in BCOLS}).reset_index()
    if keys==['birth_exchange_group']:
        z=z.set_index('birth_exchange_group').reindex(GROUPS).rename_axis('birth_exchange_group').reset_index()
        for c in ('n_observed','n_survived','n_reproduced','total_offspring'): z[c]=z[c].fillna(0).astype(int)
    n=z.n_observed.where(z.n_observed>0)
    z['survival_rate']=z.n_survived/n;z['reproduction_rate']=z.n_reproduced/n;z['mean_offspring']=z.total_offspring/n
    z['mean_offspring_among_reproduced']=z.total_offspring/z.n_reproduced.where(z.n_reproduced>0)
    return z

def check_reference(z,ref,label):
    a=z.set_index('birth_exchange_group').loc[list(GROUPS)];b=ref.set_index('birth_exchange_group').loc[list(GROUPS)]
    require(len(ref)==3 and ref.horizon_steps.eq(200).all(),f'{label}: invalid original reference')
    require(np.array_equal(a.n_observed,b.n_observed),f'{label}: observed counts differ from original H=200 summary')
    for c in ('survival_rate','reproduction_rate','mean_offspring'):
        require(np.allclose(a[c],b[c],rtol=1e-9,atol=1e-10,equal_nan=True),f'{label}: {c} differs from original H=200 summary')


def raw_root_for(path,group):
    if path is not None:
        require(path.is_dir(),f'Raw root not found: {path}')
        return path.resolve()
    b=ROOT/'results/experiments'
    paths=list(dict.fromkeys(x.resolve() for x in (b/group,b/'本実験'/group) if x.is_dir()))
    require(len(paths)==1,f'Expected one raw experiment directory, found {paths}. Specify --raw-root.')
    return paths[0]


def raw_trial(raw,group,s,p,t,e,seed):
    outer=raw/condpath(group,s,p,t,e)/f'seed_{seed}'
    paths=[p for p in (outer/f'seed_{seed}',outer) if (p/'lineage.csv').is_file() and (p/'log.csv').is_file()]
    require(len(paths)==1,f'Expected one lineage/log pair in {outer}, found {paths}')
    return paths[0]


def rates_for(d):
    schedules={}
    for (p,t,e),v in d.groupby(['placement','season','exchange'],sort=False):
        v=v.sort_values(['seed','period'])
        arr=v.food_respawn_rate.to_numpy().reshape(len(SEEDS),STEPS//DAY)
        require(np.isfinite(arr).all() and np.allclose(arr,arr[:1],rtol=0,atol=1e-12),f'{t}/{e}: inconsistent seed schedules')
        a=arr[0].reshape(5,365)
        require(np.allclose(a,a[:1],rtol=0,atol=1e-12) and np.allclose(a.mean(axis=1),.02,rtol=0,atol=1e-9),f'{t}/{e}: inconsistent annual supply')
        if t=='constant': require(np.allclose(a,.02,rtol=0,atol=1e-12),'Constant supply changed')
        if t in schedules: close(arr[0],schedules[t],f'{t}: supply differs by exchange condition')
        else: schedules[t]=arr[0]
    return schedules


def offspring_and_annual_flow(raw,daily,aux,annual,ref):
    require(len(ref)==len(expected(PATCH))*3 and keys(ref)==expected(PATCH) and not ref.duplicated(KEY+['birth_exchange_group']).any(),'Invalid H=200 reference keys')
    schedules=rates_for(daily)
    phases_by_season={t:phases(pd.DataFrame({'period':np.arange(STEPS//DAY),'food_respawn_rate':v}),t) for t,v in schedules.items()}
    results=[]; flows=[]; checks=[]
    ref=ref.set_index(KEY).sort_index(); aa=annual.set_index(KEY).sort_index(); full=aux['within_cross'].set_index(KEY).sort_index()
    cols=['exchange_events','effective_exchanges','selected_loci_total','changed_bits_total']
    raw_cols=['gene_exchange_event_count','gene_exchange_effective_count','gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']
    for s,p,t,e in conditions(PATCH):
        for seed in SEEDS:
            key=trialkey(PATCH,s,p,t,e,seed);meta=dict(zip(KEY,key));label='/'.join(map(str,key[2:]))
            f=raw_trial(raw,PATCH,s,p,t,e,seed);log=read(f/'log.csv',['step'])
            require(np.array_equal(log.step.to_numpy(),np.arange(STEPS)),f'{label}: incomplete raw log')
            path=f/'lineage.csv';stamp=path.stat()
            obs,children,rel=load_lineage(path,phases_by_season[t])
            require((stamp.st_size,stamp.st_mtime_ns)==(path.stat().st_size,path.stat().st_mtime_ns),f'{label}: lineage changed while reading')
            # Exact annual counts against annual log summary and full-run edge summary.
            a=aa.loc[key,:].sort_values('period')
            require(len(children)==a.birth_count.sum(),f'{label}: raw birth total mismatch')
            close(rel.groupby('year')[cols].sum().to_numpy(),a[raw_cols].to_numpy(),f'{label}: raw annual flow mismatch')
            close(rel.groupby('cross_founder')[cols].sum().to_numpy(),full.loc[key,:].sort_values('cross_founder')[cols].to_numpy(),f'{label}: raw full within/cross mismatch')
            flows.append(rel.assign(**meta))
            z=outcomes(obs,children,200,200);r=summarize(z,['birth_exchange_group']);check_reference(r,ref.loc[key,:].reset_index(drop=True),label)
            results.append(r.assign(**meta,horizon_steps=200,cohort='full_horizon',stratum='all'))
            for keys_,stratum in [(['birth_year'],'birth_year'),(['supply_phase'],'supply_phase'),(['birth_year','supply_phase'],'year_phase')]:
                results.append(summarize(z,['birth_exchange_group',*keys_]).assign(**meta,horizon_steps=200,cohort='full_horizon',stratum=stratum))
            del z
            for h in (100,200,400):
                z=outcomes(obs,children,h,400)
                results.append(summarize(z,['birth_exchange_group']).assign(**meta,horizon_steps=h,cohort='common_400',stratum='all'))
                del z
            checks.append(dict(**meta,status='ok',raw_births=len(children),observed_H200=int(r.n_observed.sum())))
            del obs,children,rel
            print(f'[{len(checks)}/{len(expected(PATCH))}] {label}: H200 / annual / full flow OK',flush=True)
    return pd.concat(results,ignore_index=True),pd.concat(flows,ignore_index=True),pd.DataFrame(checks)



EARLY=1000
FOUNDER_COLS=['organism_id','parent_id','founder_id','birth_step','birth_x','birth_y','lifespan','death_step','death_cause',*BCOLS]
EARLY_COLS=['step','population_size','food_count','food_respawn_rate','average_energy','average_age','average_generation','active_lineage_count','largest_lineage_share',*DIVERSITY,'average_exploration_tendency','average_reproduction_timing','average_gene_exchange_probability','average_gene_exchange_fraction','move_rate','total_eat_rate','mean_consumers_per_shared_food_when_shared','shared_food_consumer_ratio',*COUNTS]

def founder_distances(f):
    # Exact radius-7 patch cells on the 100x100 periodic grid.
    xy=np.array([(x,y) for x in range(100) for y in range(100)])
    centers=np.array([(25,25),(25,75),(75,25),(75,75)])
    delta=np.abs(xy[:,None,:]-centers[None,:,:]);delta=np.minimum(delta,100-delta)
    cells=xy[(delta**2).sum(axis=2).min(axis=1)<=49]
    require(len(cells)==596,'Unexpected patch geometry')
    pos=f[['birth_x','birth_y']].to_numpy(dtype=float)
    require(np.isfinite(pos).all() and (pos==np.floor(pos)).all() and ((pos>=0)&(pos<100)).all(),'Invalid founder coordinates')
    delta=np.abs(pos[:,None,:]-cells[None,:,:]);delta=np.minimum(delta,100-delta)
    return np.sqrt((delta**2).sum(axis=2).min(axis=1))

def early_and_founders(raw,group):
    from src import export_thesis_analysis as original
    import yaml
    early=[];founders=[];validation=[]
    conds={c.path:c for c in original.conditions(group)}
    for s,p,t,e in conditions(group):
        c=conds[condpath(group,s,p,t,e)]
        for seed in SEEDS:
            key=trialkey(group,s,p,t,e,seed);meta=dict(zip(KEY,key)); label=key[1]+f'/seed_{seed}'
            folder=raw/condpath(group,s,p,t,e)/f'seed_{seed}'
            with (folder/'config_used.yaml').open(encoding='utf-8') as f: cfg=yaml.safe_load(f)
            original.check_config(cfg,c,seed)
            org=cfg['organism']
            require(org['initial_placement_distance_mode']=='relative' and org['initial_placement_near_fraction']==.2 and org['initial_placement_far_fraction']==.4,label+': placement thresholds mismatch')
            trial=raw_trial(raw,group,s,p,t,e,seed)
            log=trial/'log.csv'; stamp=log.stat()
            x=original.prepare_log(pd.read_csv(log,usecols=lambda k:k in original.RAW,nrows=EARLY),expected_steps=EARLY)
            require((stamp.st_size,stamp.st_mtime_ns)==(log.stat().st_size,log.stat().st_mtime_ns),label+': log changed')
            early.append(x[EARLY_COLS].assign(**meta,resource_rate=.02))
            path=trial/'lineage.csv'; stamp=path.stat()
            # runner.py saves lineage sorted by organism_id; founders are registered first.
            f=pd.read_csv(path,usecols=FOUNDER_COLS,nrows=100)
            require(len(f)==100 and f.parent_id.isna().all() and f.organism_id.is_unique and f.founder_id.eq(f.organism_id).all(),label+': first 100 rows are not all founders')
            require(f.birth_step.eq(0).all() and f.lifespan.notna().all() and f[BCOLS].notna().all().all(),label+': invalid initial records')
            require((stamp.st_size,stamp.st_mtime_ns)==(path.stat().st_size,path.stat().st_mtime_ns),label+': lineage changed')
            f['distance_to_patch']=founder_distances(f)
            if p=='inside': require(f.distance_to_patch.eq(0).all(),label+': inside violation')
            if p=='near': require((f.distance_to_patch.gt(0)&f.distance_to_patch.le(10)).all(),label+': near violation')
            if p=='far': require(f.distance_to_patch.ge(20).all(),label+': far violation')
            founders.append(f.assign(**meta,resource_rate=.02))
            validation.append(dict(**meta,status='ok',early_steps=len(x),founders=len(f)))
        print(f'Early log/founders OK: {group}/{condpath(group,s,p,t,e)}',flush=True)
    return pd.concat(early,ignore_index=True),pd.concat(founders,ignore_index=True),pd.DataFrame(validation)

def check_founder_pairing(f):
    k=['season','exchange','seed','organism_id'];cols=['lifespan',*BCOLS]
    base=f[f.placement.eq('uniform')].set_index(k).sort_index()
    require(len(base)==10000 and base.index.is_unique,'Uniform founder keys invalid')
    for p in PLACEMENTS:
        z=f[f.placement.eq(p)].set_index(k).sort_index()
        same(z[cols],base[cols],f'{p}: initial phenotype/lifespan mismatch against uniform')
    # The logs record phenotypes, not full founder genomes.

def check_early(early,daily):
    # Compare all 100 early daily intervals with the corresponding daily export.
    keys_=KEY+['period']
    g=early.assign(period=early.step//DAY).groupby(keys_,sort=True)
    d=daily[daily.period.lt(EARLY//DAY)].set_index(keys_).sort_index()
    same(g[COUNTS].sum(),d[COUNTS],'Early steps / daily counts')
    cols=['population_size','food_count','active_lineage_count','average_gene_exchange_probability','average_gene_exchange_fraction']
    same(g[cols].mean(),d[cols],'Early steps / daily states')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis-root',type=Path,default=ROOT/'results/thesis_analysis')
    p.add_argument('--raw-root',type=Path,default=None,help='Actual raw initial_placement_300 directory')
    p.add_argument('--baseline-raw-root',type=Path,default=None,help='Actual raw main_experiment_20 directory')
    p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_9_data.zip')
    p.add_argument('--with-offspring',action='store_true',help='Also re-read all 300 complete lineage logs for H100/200/400 and exact yearly within/cross counts (heavy)')
    p.add_argument('--force',action='store_true',help='Replace only the generated archive after checks pass')
    a=p.parse_args();out=a.output.resolve();base=a.analysis_root.resolve();raw=raw_root_for(a.raw_root,PATCH);baseline=raw_root_for(a.baseline_raw_root,MAIN)
    require(out.suffix.lower()=='.zip','Output must be ZIP')
    require(not out.exists() or a.force,f'Output already exists: {out}. Use --force to replace.')
    require(all(r not in out.parents for r in (raw,baseline,base)),'Output must not be inside input directories')
    print(f'Raw root: {raw}\nBaseline raw: {baseline}\nAnalysis root: {base}',flush=True)
    for group,r in [(PATCH,raw),(MAIN,baseline)]:
        for s,pl,t,e in conditions(group):
            for seed in SEEDS: raw_trial(r,group,s,pl,t,e,seed)
    daily=daily_group(base,PATCH,raw);check_annual(base,PATCH,daily);rates_for(daily)
    require(daily.alive_steps.eq(DAY).all(),'Unexpected extinction in placement runs')
    annual=read(base/PATCH/'yearly_by_seed.csv');last=read(base/PATCH/'last_year_by_seed.csv')
    final=annual.loc[annual.period.eq(4)].sort_values(KEY).reset_index(drop=True)
    pd.testing.assert_frame_equal(final,last.sort_values(KEY).reset_index(drop=True),check_dtype=False,rtol=1e-9,atol=1e-10)
    aux=auxiliary(base,PATCH,daily)
    ref=read(base/PATCH/'auxiliary/offspring_by_seed.csv')
    require(len(ref)==900 and keys(ref)==expected(PATCH) and not ref.duplicated(KEY+['birth_exchange_group']).any() and ref.horizon_steps.eq(200).all(),'Invalid H200 reference')
    es,fs,vs=early_and_founders(raw,PATCH);check_early(es,daily)
    eb,fb,vb=early_and_founders(baseline,MAIN)
    allf=pd.concat([fs,fb],ignore_index=True);check_founder_pairing(allf)
    # Independently check initial founder IDs against the existing lifetime summary.
    same_ids=fs[KEY+['founder_id']].sort_values(KEY+['founder_id']).reset_index(drop=True)
    pd.testing.assert_frame_equal(same_ids,aux['lineage_founders'][KEY+['founder_id']].sort_values(KEY+['founder_id']).reset_index(drop=True),check_dtype=False)
    tables={'daily_by_seed':daily,'yearly_by_seed':annual,'last_year_by_seed':last,
            **{f'{k}_by_seed':v for k,v in aux.items()},'offspring_reference_by_seed':ref,
            'early_steps_by_seed':pd.concat([es,eb],ignore_index=True),'initial_founders_by_seed':allf,
            'validation':pd.concat([vs,vb],ignore_index=True)}
    if a.with_offspring:
        offspring,annual_flow,checks=offspring_and_annual_flow(raw,daily,aux,annual,ref)
        require(len(checks)==300 and len(annual_flow)==3000,'Incomplete offspring trials')
        tables.update(offspring_by_seed=offspring,within_cross_yearly_by_seed=annual_flow,offspring_validation=checks)
    require(len(daily)==547500 and len(allf)==40000 and len(tables['early_steps_by_seed'])==400000,'Unexpected final sizes')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        temp=Path(td)/out.name
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,f in tables.items():
                with z.open('section6_9_'+name+'.csv','w') as stream:
                    f.to_csv(stream,index=False,encoding='utf-8',lineterminator='\n',chunksize=10000)
                print(f'{name}: {len(f):,} rows',flush=True)
            z.writestr('README.txt','Section 6.9: 300 additional placements; daily/annual/auxiliary data for these runs. Early steps 0..999 and initial founder records include 100 uniform main-experiment runs. Reuse section6_6_data.zip for baseline daily/flow/founder summaries. Founder phenotypes and lifespan are checked, not full genomes. H200 reference included; optional --with-offspring adds common H400 cohort and exact yearly within/cross counts. Undefined denominators remain blank. No simulation rerun or modification of input files.\n')
        if out.exists() and not a.force: raise FileExistsError(out)
        temp.replace(out)
    print(f'Done: {out} ({out.stat().st_size/2**20:.2f} MiB)',flush=True)

if __name__=='__main__': main()
