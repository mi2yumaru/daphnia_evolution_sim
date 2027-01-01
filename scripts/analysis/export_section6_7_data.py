"""Section 6.7: compact, read-only exports for resource supply comparisons.

Keep this file alongside export_section6_8_data.py in scripts/analysis/.
Default: 600 trials, using only the existing thesis_analysis CSV files.
--offspring: optional second pass over the 480 exchange-enabled lineage files.
No simulation rerun; no modification to source data.
"""
from pathlib import Path
import sys

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
import argparse
import tempfile
import zipfile
import numpy as np
import pandas as pd
from src import export_thesis_analysis as original

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
GROUPS = (original.MAIN, original.FOOD)
KEY = [*original.META, 'seed']
DAY, YEAR, DAYS = 10, 3650, 1825
STATES = [
    'population_size','food_count','food_respawn_rate','average_energy',
    'average_generation','active_lineage_count','largest_lineage_share',
    'genetic_diversity_behavior','genetic_diversity_exchange',
    'mean_consumers_per_shared_food_when_shared','shared_food_cell_ratio',
    'move_rate','total_eat_rate','average_exploration_tendency',
    'average_site_fidelity','average_risk_tolerance','average_reproduction_timing',
    'average_gene_exchange_probability','average_gene_exchange_fraction',
]
COUNTS = [
    'birth_count','death_count','food_respawn_count','food_consumed_count',
    'gene_exchange_eligible_count','gene_exchange_event_count',
    'gene_exchange_effective_count','gene_exchange_selected_loci_count',
    'gene_exchange_changed_bit_count','shared_food_cell_count',
    'shared_food_consumer_count',
]
RATIOS = {k: (a,b) for k,(a,b) in original.RATIOS.items()
          if a in COUNTS and b in COUNTS}
RATIOS['changed_bits_per_birth'] = ('gene_exchange_changed_bit_count','birth_count')
BASE = ['seed','period','start_step','end_step','period_steps','alive_steps',
        'population_min','population_end',*STATES,*COUNTS]
FLOW = ['exchange_events','effective_exchanges','selected_loci_total','changed_bits_total']
RAWFLOW = ['gene_exchange_event_count','gene_exchange_effective_count',
           'gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def equal(a,b,msg):
    require(np.allclose(np.asarray(a,dtype=float),np.asarray(b,dtype=float),
                        rtol=1e-8,atol=1e-9,equal_nan=True),msg)

def rates(d):
    d=d.copy()
    for k,(a,b) in RATIOS.items():
        d[k]=d[a]/d[b].where(d[b]>0)
    return d

def phases(d, season):
    out=np.full(DAYS,'middle',dtype=object)
    if season=='constant':
        out[:]='constant'
        return out
    for y in range(5):
        z=d.iloc[y*365:(y+1)*365]
        lo=z.sort_values(['food_respawn_rate','period'],ascending=[True,True]).period.iloc[:92].to_numpy()
        hi=z.sort_values(['food_respawn_rate','period'],ascending=[False,True]).period.iloc[:92].to_numpy()
        require(len(np.intersect1d(lo,hi))==0,'Overlapping low/high phases')
        out[lo]='low'; out[hi]='high'
    return out

def summary(d, keys):
    # All trials have 10 living steps per day; the ordinary state mean is exact.
    # Shared-food conditional means here deliberately weight valid days equally.
    g=d.groupby(keys,sort=True,observed=True)
    z=g[STATES].mean().join(g[COUNTS].sum())
    z['n_days']=g.size()
    z['first_day']=g.period.min()+1
    z['last_day']=g.period.max()+1
    z['population_cv']=g.population_size.std(ddof=0)/z.population_size.where(z.population_size>0)
    z['shared_food_conditional_valid_days']=g.mean_consumers_per_shared_food_when_shared.count()
    return rates(z.reset_index())

def get_daily(base,c):
    path=base/c.group/'daily_by_seed'/c.path/'daily_by_seed.csv.gz'
    d=pd.read_csv(path,usecols=BASE).sort_values(['seed','period']).reset_index(drop=True)
    require(len(d)==10*DAYS and not d.duplicated(['seed','period']).any(),f'{path}: count/duplicate')
    require(np.array_equal(d.seed.to_numpy(),np.repeat(np.arange(10),DAYS)),f'{path}: seeds')
    require(np.array_equal(d.period.to_numpy(),np.tile(np.arange(DAYS),10)),f'{path}: days')
    require(d.start_step.eq(d.period*DAY).all() and d.end_step.eq(d.start_step+DAY-1).all()
            and d.period_steps.eq(DAY).all() and d.alive_steps.eq(DAY).all()
            and d.population_min.gt(0).all(),f'{path}: incomplete or extinct trial')
    v=d[COUNTS].to_numpy(dtype=float)
    require(np.isfinite(v).all() and (v>=0).all() and (v==np.floor(v)).all(),f'{path}: invalid counts')
    b,e,x,f=[d[k] for k in ('birth_count','gene_exchange_eligible_count',
                            'gene_exchange_event_count','gene_exchange_effective_count')]
    require(((f<=x)&(x<=e)&(e<=b)).all(),f'{path}: invalid exchange counts')
    require(d.gene_exchange_changed_bit_count.le(d.gene_exchange_selected_loci_count).all(),f'{path}: changed > selected')
    arr=d.food_respawn_rate.to_numpy().reshape(10,5,365)
    require(np.isfinite(arr).all(),f'{path}: invalid supply')
    equal(arr,arr[0,0,:],f'{path}: differing schedule across seeds or years')
    equal(arr.mean(axis=2),c.resource_rate,f'{path}: supply mean')
    if c.season=='constant':
        equal(arr,c.resource_rate,f'{path}: constant supply')
    phase=phases(d.iloc[:DAYS],c.season)
    d['supply_phase']=phase[d.period.to_numpy()]
    d['year']=d.period//365+1
    d['day_of_year']=d.period%365+1
    d['simulation_day']=d.period+1
    for k,v in c.metadata().items(): d[k]=v
    return rates(d),phase

def annual_for(base, group, cs):
    a=pd.read_csv(base/group/'yearly_by_seed.csv')
    f=pd.read_csv(base/group/'last_year_by_seed.csv')
    expected={(c.id,i,p) for c in cs for i in range(10) for p in range(5)}
    require(len(a)==len(expected) and set(a[['condition','seed','period']].itertuples(index=False,name=None))==expected,
            f'{group}: annual keys')
    cols=KEY+['period']
    pd.testing.assert_frame_equal(a[a.period.eq(4)].sort_values(cols).reset_index(drop=True),
        f.sort_values(cols).reset_index(drop=True),check_dtype=False,rtol=1e-9,atol=1e-10)
    return a

def check_annual(d, a, label):
    g=d.groupby(['seed','year'],sort=True)
    a=a.sort_values(['seed','period'])
    equal(g[COUNTS].sum(),a[COUNTS],label+': yearly counts')
    # Conditional shared-food means are not necessarily equal to means of days.
    stable=[k for k in STATES if k!='mean_consumers_per_shared_food_when_shared']
    equal(g[stable].mean(),a[stable],label+': yearly states')
    equal(g.alive_steps.sum(),a.alive_steps,label+': yearly alive steps')
    equal(g.population_min.min(),a.population_min,label+': annual population min')
    equal(g.population_end.last(),a.population_end,label+': annual population end')

def correlation(a,b):
    z=pd.DataFrame({'a':a,'b':b}).dropna()
    if len(z)<2 or z.a.nunique()<2 or z.b.nunique()<2:
        return np.nan
    return z.a.corr(z.b)

def extract_daily(base, chosen):
    tables={k:[] for k in ('daily_last_year_by_seed','window30_by_seed',
        'phase_last_year_by_seed','daily_statistics_by_seed','generation100_by_seed',
        'within_cross_5year_by_seed','yearly_by_seed','validation')}
    schedule={}
    for group in chosen:
        cs=original.conditions(group); a=annual_for(base,group,cs)
        tables['yearly_by_seed'].append(a)
        edges=pd.read_csv(base/group/'auxiliary/gene_flow_edges_by_seed.csv',usecols=KEY+[
              'donor_founder_id','recipient_founder_id',*FLOW])
        edges['cross_founder']=edges.donor_founder_id.ne(edges.recipient_founder_id)
        flow=edges.groupby(KEY+['cross_founder'])[FLOW].sum()
        expected=pd.MultiIndex.from_tuples([tuple(c.metadata()[k] for k in original.META)+(seed,cross)
                  for c in cs for seed in range(10) for cross in (False,True)],
                  names=KEY+['cross_founder'])
        require(flow.index.isin(expected).all(),f'{group}: unexpected edge key')
        flow=flow.reindex(expected,fill_value=0).reset_index()
        aa=a.groupby(KEY)[RAWFLOW].sum().sort_index()
        equal(flow.groupby(KEY)[FLOW].sum().sort_index(),aa,group+': edges/yearly totals')
        flow['changed_per_selected_locus']=flow.changed_bits_total/flow.selected_loci_total.where(flow.selected_loci_total>0)
        tables['within_cross_5year_by_seed'].append(flow)
        for c in cs:
            d,_=get_daily(base,c)
            check_annual(d,a[a.condition.eq(c.id)],c.id)
            sched=d.iloc[:DAYS].food_respawn_rate.to_numpy()
            k=(c.resource_rate,c.season)
            if k in schedule: equal(sched,schedule[k],c.id+': schedule differs by spatial/exchange')
            else: schedule[k]=sched
            daily=d[d.year.eq(5)].copy()
            cols=KEY+['simulation_day','year','day_of_year','start_step','end_step',
                      'supply_phase',*STATES,*COUNTS,*RATIOS]
            tables['daily_last_year_by_seed'].append(daily[cols])
            d['window30']=(d.day_of_year-1)//30+1
            tables['window30_by_seed'].append(summary(d,KEY+['year','window30']))
            tables['phase_last_year_by_seed'].append(summary(daily,KEY+['supply_phase']))
            stat=summary(daily,KEY)
            pairs=[('food_respawn_rate','population_size'),
                   ('population_size','gene_exchange_eligible_per_birth'),
                   ('mean_consumers_per_shared_food_when_shared','gene_exchange_eligible_per_birth'),
                   ('gene_exchange_event_per_birth','gene_exchange_effective_per_birth')]
            for j,(x,y) in enumerate(pairs):
                byseed=daily.groupby('seed')[[x,y]].apply(lambda z: correlation(z[x],z[y]))
                stat['corr_'+x+'__'+y]=stat.seed.map(byseed)
            tables['daily_statistics_by_seed'].append(stat)
            gen=d[d.average_generation.ge(100)].groupby('seed',sort=True).head(1)
            gen=gen[['seed','simulation_day','average_generation',
                     'average_gene_exchange_probability','average_gene_exchange_fraction']]
            gen=pd.DataFrame({'seed':range(10)}).merge(gen,how='left',on='seed',validate='1:1')
            gen['reached_generation100']=gen.simulation_day.notna()
            for key,value in c.metadata().items(): gen[key]=value
            tables['generation100_by_seed'].append(gen[KEY+[x for x in gen if x not in KEY]])
            tables['validation'].append(pd.DataFrame([{**c.metadata(),'seed':i,'status':'ok','daily_rows':DAYS}
                                                       for i in range(10)]))
            print(f'Daily OK: {c.id}',flush=True)
    return {k:pd.concat(v,ignore_index=True) for k,v in tables.items()}

def extract_offspring(base, chosen, input_root, fallback_root):
    # Reuse the exact lineage reader and cohort definitions already used for 6.8.
    from export_section6_8_data import load_lineage, outcomes, summarize, check_reference, raw_trial
    tables={k:[] for k in ('offspring_by_seed','within_cross_yearly_by_seed','validation')}
    for group in chosen:
        cs=original.conditions(group); annual=annual_for(base,group,cs)
        refs=pd.read_csv(base/group/'auxiliary/offspring_by_seed.csv')
        raw=original.group_source(input_root,fallback_root,group)
        for c in cs:
            if c.exchange=='none': continue
            # Raw path includes low/high for the new experiment.
            _,phase=get_daily(base,c)
            for seed in range(10):
                inner=raw/c.path/f'seed_{seed}'
                candidates=[p for p in (inner/f'seed_{seed}',inner)
                            if (p/'lineage.csv').is_file() and (p/'log.csv').is_file()]
                require(len(candidates)==1,f'Expected one raw lineage/log pair in {inner}')
                p=candidates[0]; label=f'{c.id}/seed_{seed}'
                log=pd.read_csv(p/'log.csv',usecols=['step'])
                require(np.array_equal(log.step.to_numpy(),np.arange(18250)),label+': raw log incomplete')
                path=p/'lineage.csv'; stamp=path.stat()
                obs,children,rel=load_lineage(path,phase)
                require((stamp.st_size,stamp.st_mtime_ns)==(path.stat().st_size,path.stat().st_mtime_ns),
                        label+': lineage changed during read')
                a=annual[annual.condition.eq(c.id)&annual.seed.eq(seed)].sort_values('period')
                require(len(children)==a.birth_count.sum(),label+': birth count mismatch')
                equal(rel.groupby('year')[FLOW].sum(),a[RAWFLOW],label+': yearly lineage flow mismatch')
                meta={**c.metadata(),'seed':seed}
                tables['within_cross_yearly_by_seed'].append(rel.assign(**meta))
                z=outcomes(obs,children,200,200)
                r=summarize(z,['birth_exchange_group'])
                ref=refs[refs.condition.eq(c.id)&refs.seed.eq(seed)]
                check_reference(r,ref,label)
                tables['offspring_by_seed'].append(r.assign(**meta,horizon_steps=200,cohort='full_horizon',stratum='all'))
                for keys_,stratum in [(['birth_year'],'birth_year'),(['supply_phase'],'supply_phase'),
                                       (['birth_year','supply_phase'],'year_phase')]:
                    tables['offspring_by_seed'].append(summarize(z,['birth_exchange_group',*keys_]).assign(
                        **meta,horizon_steps=200,cohort='full_horizon',stratum=stratum))
                del z
                for h in (100,200,400):
                    z=outcomes(obs,children,h,400)
                    tables['offspring_by_seed'].append(summarize(z,['birth_exchange_group']).assign(
                        **meta,horizon_steps=h,cohort='common_400',stratum='all'))
                    del z
                tables['validation'].append(pd.DataFrame([{**meta,'status':'ok','raw_births':len(children),
                                                          'observed_H200':int(r.n_observed.sum())}]))
                del obs,children,rel
                print(f'Offspring OK: {label}',flush=True)
    return {k:pd.concat(v,ignore_index=True) for k,v in tables.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis-root',type=Path,default=original.OUTPUT)
    p.add_argument('--input-root',type=Path,default=original.INPUT)
    p.add_argument('--fallback-root',type=Path,default=original.FALLBACK)
    p.add_argument('--groups',nargs='+',choices=GROUPS,default=list(GROUPS))
    p.add_argument('--offspring',action='store_true',help='Optional raw lineage pass instead of daily pass')
    p.add_argument('--output',type=Path,default=None)
    args=p.parse_args()
    require(len(set(args.groups))==len(args.groups),'Duplicate groups')
    base=args.analysis_root.resolve()
    out=(args.output or DATA_ROOT/('section6_7_offspring_data.zip' if args.offspring else
                              'section6_7_daily_data.zip')).resolve()
    require(out.suffix.lower()=='.zip' and not out.exists(),f'ZIP output must be new: {out}')
    for src in (base,args.input_root.resolve(),args.fallback_root.resolve()):
        require(src not in out.parents,'Output may not be inside inputs')
    tables=(extract_offspring(base,args.groups,args.input_root,args.fallback_root)
            if args.offspring else extract_daily(base,args.groups))
    expected=sum(len(original.conditions(g))*10 for g in args.groups)
    n=expected*4//5 if args.offspring else expected
    require(len(tables['validation'])==n and not tables['validation'].duplicated(KEY).any(),'Incomplete validation')
    if not args.offspring:
        require(len(tables['daily_last_year_by_seed'])==expected*365,'Incomplete daily data')
        require(len(tables['window30_by_seed'])==expected*5*13,'Incomplete windows')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        tmp=Path(td)/out.name
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,df in tables.items():
                with z.open('section6_7_'+name+'.csv','w') as f:
                    df.to_csv(f,index=False,encoding='utf-8',lineterminator='\n')
                print(f'{name}: {len(df):,} rows',flush=True)
            z.writestr('README.txt',
                'Daily: year 5 (365 days), full five years in 30-day windows within each year (last window 5 days).\n'
                'Counts are sums, event ratios are ratios of sums; undefined denominators remain blank.\n'
                'State means in windows/phase are equal-day means; shared-food conditional means use valid days only.\n'
                'Population CV uses SD(ddof=0) across daily means; correlations use valid days, constant series undefined.\n'
                'Phase: seasonal 92 low, 92 high, 181 middle days per year; ties resolved by earlier day.\n'
                'Generation100: first day mean generation reaches 100, absent if never reached.\n'
                'Within/cross: founder lineage labels, not allele ancestry; 5-year edges or exact yearly raw counts.\n'
                'Offspring: exchange-enabled only; H200 matches previous export. H100/H200/H400 common birth cohort.\n'
                'No simulation rerun; no source modification.\n')
        require(not out.exists(),f'Output already exists: {out}')
        tmp.replace(out)
    print(f'Done: {out} ({out.stat().st_size/2**20:.2f} MiB)',flush=True)

if __name__=='__main__':
    main()
