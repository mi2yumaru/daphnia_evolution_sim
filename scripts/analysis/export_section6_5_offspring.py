"""Section 6.5: summarize existing lineage.csv files, one trial at a time.
No simulation is run. H=200 full-cohort results are checked against existing summaries.
H=100/200/400 sensitivity uses the same cohort with 400-step follow-up available.
"""
from pathlib import Path
from itertools import product
import argparse
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
SPATIAL=('random','patch4'); SEASONS=('constant','seasonal')
EXCHANGES=('none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random')
GROUPS=('no_exchange','exchange_no_change','effective_exchange')
TRAITS=('exploration_tendency','site_fidelity','risk_tolerance','reproduction_timing','gene_exchange_probability','gene_exchange_fraction')
BCOLS=['birth_'+t for t in TRAITS]
COLS=['organism_id','parent_id','birth_step','death_step','gene_exchange_occurred','gene_exchange_changed_bit_count',*BCOLS]
LAST=18249

def require(ok,msg):
    if not ok: raise ValueError(msg)

def root_for(raw):
    if raw is not None: return raw.resolve()
    base=ROOT/'results/experiments'
    paths=list(dict.fromkeys(p.resolve() for p in (base/'本実験/main_experiment_20',base/'main_experiment_20') if p.is_dir()))
    require(len(paths)==1,f'Expected exactly one raw main-experiment directory; found {paths}. Use --raw-root explicitly.')
    return paths[0]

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
    return observed,children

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

def run(raw,daily_root,ref):
    results=[];bins=[];phase_frames=[];schedules={};checks=0
    for s,t,e in product(SPATIAL,SEASONS,EXCHANGES):
        daily=pd.read_csv(daily_root/s/t/e/'daily_by_seed.csv.gz',usecols=['seed','period','food_respawn_rate']).sort_values(['seed','period'])
        require(len(daily)==18250 and np.array_equal(daily.seed,np.repeat(np.arange(10),1825)) and np.array_equal(daily.period,np.tile(np.arange(1825),10)),f'{s}/{t}/{e}: invalid daily schedule')
        rates=daily.food_respawn_rate.to_numpy().reshape(10,1825)
        require(np.isfinite(rates).all() and np.allclose(rates,rates[:1],rtol=0,atol=1e-12),f'{s}/{t}/{e}: seed-dependent food schedule')
        if t in schedules: require(np.allclose(rates[0],schedules[t],rtol=0,atol=1e-12),'Food schedule differs between conditions')
        else: schedules[t]=rates[0].copy()
        phase=phases(daily.loc[daily.seed.eq(0)],t)
        if not any(x['season'].iloc[0]==t for x in phase_frames): phase_frames.append(pd.DataFrame({'season':t,'period':np.arange(1825),'food_respawn_rate':rates[0],'supply_phase':phase}))
        for seed in range(10):
            label=f'{s}/{t}/{e}/seed_{seed}'
            folder=raw/s/t/e/f'seed_{seed}'/f'seed_{seed}'
            path=folder/'lineage.csv'
            log=pd.read_csv(folder/'log.csv',usecols=['step'])
            require(np.array_equal(log.step.to_numpy(),np.arange(LAST+1)),f'{label}: incomplete raw step log')
            obs,children=load_lineage(path,phase)
            d=outcomes(obs,children,200,200)
            meta=dict(spatial=s,season=t,exchange=e,seed=seed)
            z=summarize(d,['birth_exchange_group'])
            r=ref.loc[ref.spatial.eq(s)&ref.season.eq(t)&ref.exchange.eq(e)&ref.seed.eq(seed)].copy()
            check_reference(z,r,label);checks+=1
            results.append(z.assign(**meta,horizon_steps=200,cohort='full_horizon',stratum='all'))
            for keys,stratum in [(['birth_year'],'birth_year'),(['supply_phase'],'supply_phase'),(['birth_year','supply_phase'],'year_phase')]:
                results.append(summarize(d,['birth_exchange_group',*keys]).assign(**meta,horizon_steps=200,cohort='full_horizon',stratum=stratum))
            # Within each seed and birth group: outcome by each exact discrete birth trait value.
            for c in BCOLS:
                zz=d.assign(trait_value=d[c].round(6)).groupby(['birth_exchange_group','trait_value'],observed=True).agg(n_observed=('organism_id','size'),n_survived=('survived','sum'),n_reproduced=('reproduced','sum'),total_offspring=('offspring','sum')).reset_index()
                bins.append(zz.assign(**meta,trait=c.removeprefix('birth_'),horizon_steps=200))
            del d
            for h in (100,200,400):
                d=outcomes(obs,children,h,400)
                results.append(summarize(d,['birth_exchange_group']).assign(**meta,horizon_steps=h,cohort='common_400',stratum='all'))
                del d
            del obs,children
            print(f'[{checks}/200] {label}: original H=200 summary matched',flush=True)
    require(checks==200,'Incomplete trials')
    return pd.concat(results,ignore_index=True),pd.concat(bins,ignore_index=True),pd.concat(phase_frames,ignore_index=True)

def save(d,path):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.tmp');d.to_csv(tmp,index=False,compression='gzip');tmp.replace(path)
    print(f'Saved: {path} ({len(d):,} rows, {path.stat().st_size/2**20:.2f} MiB)')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-root',type=Path,default=None)
    p.add_argument('--analysis-root',type=Path,default=ROOT/'results/thesis_analysis/main_experiment_20')
    p.add_argument('--output-dir',type=Path,default=DATA_ROOT)
    a=p.parse_args();raw=root_for(a.raw_root);print(f'Raw source: {raw}',flush=True)
    ref=pd.read_csv(a.analysis_root/'auxiliary/offspring_by_seed.csv');require(len(ref)==600,'Expected 600 reference rows')
    # Check all paths before expensive processing.
    for s,t,e,seed in product(SPATIAL,SEASONS,EXCHANGES,range(10)):
        f=raw/s/t/e/f'seed_{seed}'/f'seed_{seed}'
        for name in ('lineage.csv','log.csv'): require((f/name).is_file(),f'Missing {f/name}')
    results,bins,phase=run(raw,a.analysis_root/'daily_by_seed',ref)
    save(results,a.output_dir/'section6_5_offspring_by_seed.csv.gz')
    save(bins,a.output_dir/'section6_5_offspring_trait_bins.csv.gz')
    save(phase,a.output_dir/'section6_5_supply_days.csv.gz')
    print('Validation passed: 200/200 trials matched existing H=200 reference. Done.')
if __name__=='__main__': main()
