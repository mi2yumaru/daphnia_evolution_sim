"""Export section 6.6 data from existing thesis_analysis files (read-only inputs)."""
from pathlib import Path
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
MAIN = 'main_experiment_20'
CONTROL = 'control_zero_no_exchange_40'
EXCHANGES = ('none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random')
ZERO = 'zero_initial_exchange_disabled'
STEPS, DAY, YEAR, WINDOW = 18250, 10, 3650, 100
SEEDS = range(10)
KEY = ['group','condition','spatial','season','exchange','seed']
META = KEY[:-1]
DIVERSITY = ['genetic_diversity_all','genetic_diversity_behavior','genetic_diversity_exchange','genotype_diversity','unique_genotype_ratio']
STATES = ['population_size','food_count','food_respawn_rate','active_lineage_count','largest_lineage_share','average_generation','std_generation','max_generation',*DIVERSITY,'average_gene_exchange_probability','average_gene_exchange_fraction','std_gene_exchange_probability','std_gene_exchange_fraction']
COUNTS = ['birth_count','death_count','gene_exchange_eligible_count','gene_exchange_event_count','gene_exchange_effective_count','gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']
DAILY = ['seed','period','start_step','end_step','period_steps','alive_steps','population_end','population_min',*STATES,*COUNTS]
FLOW = {'births':'birth_count','exchange_events':'gene_exchange_event_count','effective_exchanges':'gene_exchange_effective_count','selected_loci_total':'gene_exchange_selected_loci_count','changed_bits_total':'gene_exchange_changed_bit_count'}
CROSS = ['cross_founder_events','cross_founder_effective_exchanges']
AUX = ['gene_flow','gene_flow_windows','gene_flow_edges','gene_flow_founders','lineage_founders']

def require(ok,msg):
    if not ok: raise ValueError(msg)

def conditions(group):
    return list(product(('random','patch4'),('constant','seasonal'),EXCHANGES if group==MAIN else (ZERO,)))

def expected(group):
    return {(group,f'{group}/{s}/{t}/{e}',s,t,e,i) for s,t,e in conditions(group) for i in SEEDS}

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

def daily_group(base,group):
    frames=[]
    for s,t,e in conditions(group):
        path=base/group/'daily_by_seed'/s/t/e/'daily_by_seed.csv.gz'
        d=read(path,DAILY)
        n=STEPS//DAY
        require(len(d)==len(SEEDS)*n and not d.duplicated(['seed','period']).any(),f'{path}: invalid row count or duplicate')
        require(set(d.seed)==set(SEEDS) and set(d.period)==set(range(n)),f'{path}: seed/day mismatch')
        ints(d,['seed','period','start_step','end_step','period_steps','alive_steps','population_end','population_min',*COUNTS],path)
        require(d.start_step.eq(d.period*DAY).all() and d.end_step.eq(d.start_step+DAY-1).all() and d.period_steps.eq(DAY).all(),f'{path}: period bounds')
        require(d.alive_steps.le(DAY).all(),f'{path}: alive_steps')
        for c in STATES:
            v=d[c].dropna(); require(np.isfinite(v).all() and v.ge(0).all(),f'{path}: invalid state {c}')
        for c in DIVERSITY+['largest_lineage_share']:
            v=d[c].dropna(); require(v.le(.5+1e-10 if c.startswith('genetic_diversity_') else 1+1e-10).all(),f'{path}: out of range {c}')
        close(d.genetic_diversity_all,(2*d.genetic_diversity_behavior+d.genetic_diversity_exchange)/3,f'{path}: locus diversity identity')
        for k,v in zip(META,(group,f'{group}/{s}/{t}/{e}',s,t,e)): d[k]=v
        d['simulation_day']=d.period+1
        d['year']=d.start_step//YEAR+1
        d['day_of_year']=d.period%(YEAR//DAY)+1
        frames.append(d[[*KEY,*[c for c in DAILY if c!='seed'],'simulation_day','year','day_of_year']])
        print(f'Daily OK: {group}/{s}/{t}/{e}',flush=True)
    return pd.concat(frames,ignore_index=True)

def check_annual(base,group,d):
    a=read(base/group/'yearly_by_seed.csv',[*KEY,'period',*DIVERSITY,*COUNTS,'alive_steps'])
    require(len(a)==len(expected(group))*5 and keys(a)==expected(group) and not a.duplicated(KEY+['period']).any() and set(a.period)==set(range(5)),f'{group}: annual keys')
    g=d.assign(period=d.year-1).groupby(KEY+['period'],sort=True)
    a=a.set_index(KEY+['period']).sort_index()
    same(g[COUNTS+['alive_steps']].sum(),a[COUNTS+['alive_steps']],f'{group}: daily/annual counts')
    m=g[DIVERSITY].mean(); m.loc[a.alive_steps.lt(YEAR),:]=np.nan
    same(m,a[DIVERSITY],f'{group}: daily/annual diversity')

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

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis-root',type=Path,default=ROOT/'results'/'thesis_analysis')
    p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_6_data.zip')
    p.add_argument('--force',action='store_true',help='Replace only the output archive')
    args=p.parse_args(); out=args.output.resolve()
    require(out.suffix.lower()=='.zip','Output must be a .zip file')
    require(not out.exists() or args.force,f'Output already exists: {out} (use --force to replace)')
    out.parent.mkdir(parents=True,exist_ok=True)
    daily=[]; aux={}
    for group in (MAIN,CONTROL):
        d=daily_group(args.analysis_root,group); check_annual(args.analysis_root,group,d); daily.append(d)
        for k,f in auxiliary(args.analysis_root,group,d).items(): aux.setdefault(k,[]).append(f)
    tables={'section6_6_daily_by_seed':pd.concat(daily,ignore_index=True),**{f'section6_6_{k}_by_seed':pd.concat(v,ignore_index=True) for k,v in aux.items()}}
    # Write a temporary archive first; a failed extraction never replaces an existing output.
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        temp=Path(td)/out.name
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,f in tables.items():
                with z.open(name+'.csv','w') as stream: f.to_csv(stream,index=False,encoding='utf-8',lineterminator='\n')
                print(f'{name}.csv: {len(f):,} rows',flush=True)
            z.writestr('README.txt','Section 6.6; MAIN=200 runs; CONTROL=40 runs.\nDaily states are time means; event counts are sums.\n100-step windows: last window is 50 steps.\nEdges and founder totals are full-run data, not time-resolved.\nWithin/cross ratios use event/selected-locus denominators; undefined denominators remain blank.\nFounder IDs are only comparable within a trial.\n')
        if out.exists() and not args.force: raise FileExistsError(out)
        temp.replace(out)
    print(f'Done: {out}',flush=True)

if __name__=='__main__': main()
