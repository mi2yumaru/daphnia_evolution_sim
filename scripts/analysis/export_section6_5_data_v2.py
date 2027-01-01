"""Extract section 6.5 daily metrics from existing main-experiment summaries."""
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
SPATIAL = ('random', 'patch4')
SEASONS = ('constant', 'seasonal')
EXCHANGES = ('none', 'fixed_100_50', 'fixed_50_25', 'evolvable_zero', 'evolvable_random')
TRAITS = ('exploration_tendency', 'site_fidelity', 'risk_tolerance', 'reproduction_timing', 'gene_exchange_probability', 'gene_exchange_fraction')
COLS = ['seed','period','start_step','end_step','period_steps','alive_steps',
        'population_size','average_energy','std_energy','average_age','std_age','average_generation',
        'food_count','food_respawn_rate','food_respawn_count','food_consumed_count',
        'birth_count','death_count','age_death_count','energy_death_count',
        'birth_rate','death_rate','age_death_rate','energy_death_rate',
        'move_rate','total_eat_rate','eat_after_move_rate','eat_without_move_rate',
        'move_count','non_move_count','eat_count','eat_after_move_count','eat_without_move_count',
        'shared_food_cell_ratio','shared_food_consumer_ratio','mean_consumers_per_shared_food_when_shared',
        'gene_exchange_eligible_count','gene_exchange_event_count','gene_exchange_effective_count',
        'gene_exchange_selected_loci_count','gene_exchange_changed_bit_count',
        *[f'{prefix}_{trait}' for trait in TRAITS for prefix in ('average','std')]]

# Only daily event totals must be integers. food_count is a mean state.
COUNT_TOTALS = (
    'food_respawn_count', 'food_consumed_count', 'birth_count', 'death_count',
    'age_death_count', 'energy_death_count', 'move_count', 'non_move_count',
    'eat_count', 'eat_after_move_count', 'eat_without_move_count',
    'gene_exchange_eligible_count', 'gene_exchange_event_count',
    'gene_exchange_effective_count', 'gene_exchange_selected_loci_count',
    'gene_exchange_changed_bit_count',
)

def require(ok, message):
    if not ok: raise ValueError(message)

def extract(root):
    frames=[]
    for s,t,e in product(SPATIAL,SEASONS,EXCHANGES):
        path=root/s/t/e/'daily_by_seed.csv.gz'
        d=pd.read_csv(path,usecols=COLS).loc[:,COLS].sort_values(['seed','period'])
        require(len(d)==18250 and not d.duplicated(['seed','period']).any(), f'{path}: incomplete or duplicate rows')
        require(np.array_equal(d.seed.to_numpy(),np.repeat(np.arange(10),1825)) and np.array_equal(d.period.to_numpy(),np.tile(np.arange(1825),10)), f'{path}: invalid seed/day sequence')
        require((d.start_step==d.period*10).all() and (d.end_step==d.start_step+9).all() and d.period_steps.eq(10).all(),f'{path}: invalid step interval')
        require(d.alive_steps.between(0,10).all(),f'{path}: invalid alive_steps')
        # Daily mean food count can be fractional; retain the original values.
        require(np.isfinite(d.food_count).all() and d.food_count.ge(0).all(),f'{path}: invalid food_count')
        for c in COUNT_TOTALS:
            require(d[c].notna().all() and d[c].ge(0).all() and np.equal(d[c],np.floor(d[c])).all(),f'{path}: invalid {c}')
        require((d.death_count==d.age_death_count+d.energy_death_count).all(),f'{path}: death totals mismatch')
        require((d.eat_count==d.eat_after_move_count+d.eat_without_move_count).all(),f'{path}: eat totals mismatch')
        require((d.gene_exchange_effective_count<=d.gene_exchange_event_count).all() and (d.gene_exchange_event_count<=d.gene_exchange_eligible_count).all() and (d.gene_exchange_eligible_count<=d.birth_count).all(),f'{path}: exchange counts inconsistent')
        for trait in TRAITS:
            v=d['average_'+trait].dropna(); require(v.between(0,.5 if trait=='gene_exchange_fraction' else 1).all(),f'{path}: trait out of range')
        d.insert(0,'exchange',e);d.insert(0,'season',t);d.insert(0,'spatial',s)
        d['year']=d.period//365+1;d['day_of_year']=d.period%365+1
        # Keep original time-average rate columns, not ratios recomputed from daily totals.
        d['food_consumed_per_population_day']=d.food_consumed_count/d.population_size.where(d.population_size>0)
        d['changed_loci_per_birth']=d.gene_exchange_changed_bit_count/d.birth_count.where(d.birth_count>0)
        frames.append(d)
        print(f'Loaded {s}/{t}/{e}: {len(d):,} rows',flush=True)
    out=pd.concat(frames,ignore_index=True)
    require(len(out)==365000,'Unexpected total row count')
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--daily-root',type=Path,default=ROOT/'results/thesis_analysis/main_experiment_20/daily_by_seed')
    p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_5_daily_by_seed.csv.gz')
    a=p.parse_args();d=extract(a.daily_root)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.output.with_name(a.output.name+'.tmp');d.to_csv(tmp,index=False,compression='gzip');tmp.replace(a.output)
    print(f'Validation passed. Conditions: 20; trials: 200; rows: {len(d):,}; columns: {len(d.columns)}')
    print(f'Days with fewer than 10 living steps: {(d.alive_steps<10).sum():,}')
    print(f'Saved: {a.output} ({a.output.stat().st_size/2**20:.2f} MiB)')
if __name__=='__main__': main()
