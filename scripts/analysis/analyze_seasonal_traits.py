"""Exploratory follow-up to hypothesis 2 (main experiment only; read-only).
Run from repository root: python scripts/analysis/analyze_seasonal_traits.py
Existing inputs: results/thesis_analysis/main_experiment_20 and raw lineage.csv.
Optional: --daily-only, --analysis-root PATH, --raw-root PATH, --output-dir PATH.
No simulation or changes to existing experiment/analysis outputs.
"""
from pathlib import Path
from itertools import product
from io import BytesIO
import argparse
import json
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
MAIN = "main_experiment_20"
SPATIAL = ("random", "patch4")
TIME = ("constant", "seasonal")
MODES = ("none", "fixed_100_50", "fixed_50_25", "evolvable_zero", "evolvable_random")
CONDS = list(product(SPATIAL, TIME, MODES))
SEEDS = range(10)
K = ["spatial", "season", "exchange", "seed"]
C = K[:-1]
TRAITS = ["exploration_tendency", "site_fidelity", "risk_tolerance", "reproduction_timing"]
LABELS = ["Exploration tendency", "Site fidelity", "Risk tolerance", "Reproduction timing"]
MEANS = ["average_" + t for t in TRAITS]
DIVERSITY = ["genetic_diversity_behavior", "genetic_diversity_all",
             "genetic_diversity_exchange", "genotype_diversity", "unique_genotype_ratio"]
STATES = MEANS + ["std_" + t for t in TRAITS] + DIVERSITY + [
    "average_gene_exchange_probability", "average_gene_exchange_fraction",
    "food_respawn_rate", "population_size", "move_rate", "total_eat_rate"]
COUNTS = ["birth_count", "gene_exchange_event_count", "gene_exchange_effective_count"]
DAYS, DAY, STEPS, LAST = 1825, 10, 18250, 18249
YEARS = (2, 3, 4)
CAL = ["Spring", "Summer", "Autumn", "Winter"]
MONTH_END = np.cumsum([31,28,31,30,31,30,31,31,30,31,30,31])
# March 1, June 1, September 1, December 1 (day of year, 1-based).
BOUNDARY = dict(zip(CAL, [60, 152, 244, 335]))
BG = ["no_exchange", "exchange_no_change", "effective_exchange"]
BC = ["birth_" + t for t in TRAITS]
NAMES = ["n_observed", "n_survived", "n_reproduced", "total_offspring"]
RATES = ["survival_rate", "reproduction_rate", "mean_offspring"]
MIN_N = 30
MIN_SEEDS = 5
VERSION = "seasonal-v1"
COLORS = dict(zip(CAL, ["#4a9262", "#d28b31", "#9c594e", "#477db0"]))
MODE_COLORS = dict(zip(MODES, ["#666666","#397ea8","#6299ba","#398359","#ae7830"]))
MODE_LABELS = dict(zip(MODES, ["Disabled","Fixed high","Fixed middle","Evol. zero","Evol. random"]))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def close(a,b,label):
    require(np.allclose(np.asarray(a,dtype=float),np.asarray(b,dtype=float),
                        rtol=1e-8,atol=1e-9,equal_nan=True),label)

def tag(d, key):
    return d.assign(**dict(zip(K,key)))

def integer(s, label):
    x = pd.to_numeric(s,errors="raise")
    require(x.notna().all() and np.isfinite(x).all() and x.ge(0).all()
            and np.equal(x,np.floor(x)).all(), label)
    return x.astype("int64")

def calendar(day):
    day = np.asarray(day, dtype=int)
    month = np.searchsorted(MONTH_END,day,side="left")+1
    season = np.select([np.isin(month,[3,4,5]), np.isin(month,[6,7,8]),
                        np.isin(month,[9,10,11])], CAL[:3],default="Winter")
    return month,season

def transition(day):
    day = np.asarray(day,dtype=int)
    name = np.full(len(day),"",dtype=object)
    side = np.full(len(day),"",dtype=object)
    for season, boundary in BOUNDARY.items():
        before=(day>=boundary-20)&(day<boundary)
        after=(day>=boundary)&(day<boundary+20)
        name[before|after]=season
        side[before]="pre20"
        side[after]="post20"
    return name,side

def stats(d,keys,metrics):
    g=d.groupby(keys,observed=True,sort=True,dropna=False)[metrics].agg(["mean","std","count"])
    g.columns=[f"{a}_{'n' if b=='count' else b}" for a,b in g.columns]
    return g.reset_index()

def save(d,out,name):
    d.to_csv(out/f"{name}.csv",index=False,float_format="%.10g")

def read_daily(base):
    tables=[]
    annual = pd.read_csv(base/"yearly_by_seed.csv",usecols=K+["period",*STATES,*COUNTS])
    require(not annual.duplicated(K+["period"]).any() and len(annual)==1000,"Unexpected annual reference keys")
    expected=set((*k,i,y) for k in CONDS for i in SEEDS for y in range(5))
    require(set(annual[K+["period"]].itertuples(index=False,name=None))==expected,"Invalid annual reference conditions/seeds")
    schedules={}
    for s,t,e in CONDS:
        path=base/"daily_by_seed"/s/t/e/"daily_by_seed.csv.gz"
        d=pd.read_csv(path,usecols=["seed","period","start_step","end_step","period_steps",
                                    "alive_steps","population_min",*STATES,*COUNTS])
        d=d.sort_values(["seed","period"]).reset_index(drop=True)
        require(len(d)==10*DAYS and np.array_equal(d.seed,np.repeat(np.arange(10),DAYS))
                and np.array_equal(d.period,np.tile(np.arange(DAYS),10)),f"{path}: missing/duplicate seed-day")
        require(d.start_step.eq(d.period*DAY).all() and d.end_step.eq(d.start_step+DAY-1).all()
                and d.period_steps.eq(DAY).all() and d.alive_steps.eq(DAY).all()
                and d.population_min.gt(0).all(),f"{path}: incomplete/extinct run")
        require(np.isfinite(d[STATES].to_numpy()).all(),f"{path}: invalid state value")
        for c in COUNTS: d[c]=integer(d[c],f"{path}: invalid {c}")
        require((d.gene_exchange_effective_count<=d.gene_exchange_event_count).all()
                and (d.gene_exchange_event_count<=d.birth_count).all(),f"{path}: invalid exchange counts")
        arr=d.food_respawn_rate.to_numpy().reshape(10,5,365)
        close(arr,np.broadcast_to(arr[0,0],arr.shape),f"{path}: inconsistent schedules")
        close(arr.mean(axis=2),np.full((10,5),.02),f"{path}: annual mean supply")
        if t=="constant": close(arr,np.full(arr.shape,.02),f"{path}: constant supply")
        if t in schedules: close(arr[0,0],schedules[t],f"{path}: supply differs by condition")
        schedules[t]=arr[0,0]
        d["year"]=d.period//365+1
        d["day_of_year"]=d.period%365+1
        d["month"],d["calendar_season"]=calendar(d.day_of_year)
        a=annual[(annual.spatial==s)&(annual.season==t)&(annual.exchange==e)].sort_values(["seed","period"])
        g=d.groupby(["seed","year"],sort=True)
        close(g[STATES].mean(),a[STATES],f"{path}: daily/yearly state means")
        close(g[COUNTS].sum(),a[COUNTS],f"{path}: daily/yearly counts")
        tables.append(d.assign(spatial=s,season=t,exchange=e)[K+["year","day_of_year",
                      "month","calendar_season",*STATES,*COUNTS]])
        print(f"Daily OK: {s}/{t}/{e}",flush=True)
    return pd.concat(tables,ignore_index=True)

def pair_time(d,keys,metrics):
    c=d[d.season=="constant"].drop(columns="season")
    s=d[d.season=="seasonal"].drop(columns="season")
    v=s.merge(c,on=keys,suffixes=("_seasonal","_constant"),validate="one_to_one")
    for m in metrics: v[m]=v[m+"_seasonal"]-v[m+"_constant"]
    return v[keys+metrics]

def mode_delta(d,keys,metrics):
    ref=d[d.exchange=="none"][keys+metrics]
    cur=d[d.exchange!="none"]
    z=cur.merge(ref,on=keys,suffixes=("","_disabled"),validate="many_to_one")
    for m in metrics: z[m]=z[m]-z[m+"_disabled"]
    return z[[*keys,"exchange",*metrics]]

def setup_plot():
    plt.rcParams.update({"font.family":"serif","font.size":10,"axes.spines.top":False,
                         "axes.spines.right":False,"axes.grid":True,"grid.alpha":.23})

def done(fig,out,name):
    fig.savefig(out/f"{name}.png",dpi=180,bbox_inches="tight")
    fig.savefig(out/f"{name}.pdf",bbox_inches="tight")
    plt.close(fig)

def season_axis(ax):
    ax.axvspan(1,59.5,color="#b2c1d3",alpha=.18,zorder=0)
    ax.axvspan(151.5,243.5,color="#e8ba69",alpha=.16,zorder=0)
    ax.axvspan(334.5,365,color="#b2c1d3",alpha=.18,zorder=0)
    ax.set_xlim(1,365)
    ax.set_xticks([16,75,167,259,350],["Jan","Mar","Jun","Sep","Dec"])
    ax.set_xlabel("Day of year")

def daily_fig(d,out):
    f,ax=plt.subplots(figsize=(9,3),layout="constrained")
    for t,col,ls in [("constant","#666666","--"),("seasonal","#367eaf","-")]:
        a=d[(d.year==5)&(d.season==t)].groupby("day_of_year").food_respawn_rate.mean()
        ax.plot(a.index,a.to_numpy(),color=col,ls=ls,label=t.capitalize(),lw=1.4)
    season_axis(ax);ax.set_ylabel("Food respawn rate");ax.legend(frameon=False)
    done(f,out,"00_food_supply_calendar")
    # Equal weight across the five exchange modes within each seed, then equal seed weights.
    z=d[d.year==5].groupby(["spatial","season","seed","day_of_year"])[STATES].mean().reset_index()
    f,axes=plt.subplots(4,2,figsize=(10,10),sharex=True,layout="constrained")
    for i,(m,title) in enumerate(zip(MEANS,LABELS)):
        for j,s in enumerate(SPATIAL):
            ax=axes[i,j]
            for t,color,ls in [("constant","#666666","--"),("seasonal","#367eaf","-")]:
                a=z[(z.spatial==s)&(z.season==t)].groupby("day_of_year")[m].mean()
                ax.plot(a.index,a.to_numpy(),color=color,ls=ls,label=t.capitalize(),lw=1.4)
            season_axis(ax)
            ax.set_ylabel(title)
            if i==0: ax.set_title("Random" if s=="random" else "4 patches")
            if i<3: ax.set_xlabel("")
    axes[0,0].legend(frameon=False)
    done(f,out,"01_behavior_daily_year5")
    # Matched seasonal-minus-constant by exchange mode, un-smoothed all 5 years.
    z=pair_time(d,K[:1]+["exchange","seed","year","day_of_year"],MEANS)
    f,axes=plt.subplots(4,2,figsize=(11,10),sharex=True,layout="constrained")
    for i,(m,title) in enumerate(zip(MEANS,LABELS)):
        for j,s in enumerate(SPATIAL):
            ax=axes[i,j]
            for e in MODES:
                a=z[(z.spatial==s)&(z.exchange==e)].groupby(["year","day_of_year"])[m].mean()
                ax.plot(np.arange(1,DAYS+1),a.to_numpy(),lw=.9,color=MODE_COLORS[e],label=MODE_LABELS[e])
            ax.axhline(0,color="black",lw=.7)
            for k in range(1,5): ax.axvline(k*365+.5,color=".65",lw=.5)
            ax.set_xticks([183,548,913,1278,1643],["Y1","Y2","Y3","Y4","Y5"])
            ax.set_ylabel(title+"\nS − C")
            if i==0: ax.set_title("Random" if s=="random" else "4 patches")
    axes[0,0].legend(frameon=False,fontsize=8,ncol=2)
    done(f,out,"02_behavior_daily_seasonal_minus_constant_5years")
    f,axes=plt.subplots(2,2,figsize=(10,6),sharex=True,layout="constrained")
    for i,t in enumerate(TIME):
        for j,s in enumerate(SPATIAL):
            ax=axes[i,j]
            for e in MODES:
                a=d[(d.year==5)&(d.spatial==s)&(d.season==t)&(d.exchange==e)].groupby("day_of_year").genetic_diversity_behavior.mean()
                ax.plot(a.index,a.to_numpy(),lw=1.3,color=MODE_COLORS[e],label=MODE_LABELS[e])
            season_axis(ax); ax.set_title(f"{s} / {t}"); ax.set_ylabel("Behavior-locus diversity")
    axes[0,0].legend(frameon=False,fontsize=8,ncol=2)
    done(f,out,"03_behavior_locus_diversity_year5")

def daily_analysis(d,out,fig):
    keys=C+["year","day_of_year"]
    save(stats(d,keys,STATES),out,"daily_by_condition")
    overview=d.groupby(["spatial","season","seed","year","day_of_year"])[STATES].mean().reset_index()
    save(stats(overview,["spatial","season","year","day_of_year"],STATES),out,"daily_overview_equal_exchange_modes")
    pairs=pair_time(d,["spatial","exchange","seed","year","day_of_year"],MEANS)
    save(stats(pairs,["spatial","exchange","year","day_of_year"],MEANS),out,"daily_behavior_seasonal_minus_constant")
    # All five years, each year separately. Winter is Jan-Feb and Dec of same simulation year.
    for label,period in [("month","month"),("season","calendar_season")]:
        by=d.groupby(K+["year",period],sort=True)[STATES].mean().reset_index()
        save(by,out,f"{label}_by_seed_year")
        save(stats(by,C+["year",period],STATES),out,f"{label}_by_condition_year")
        v=pair_time(by,["spatial","exchange","seed","year",period],STATES)
        save(v,out,f"{label}_seasonal_minus_constant_by_seed_year")
        save(stats(v,["spatial","exchange","year",period],STATES),out,f"{label}_seasonal_minus_constant_summary")
        if label=="season":
            # Direct within-year summer-minus-winter contrast; separate constant control
            # to identify secular changes that also occur without seasonal forcing.
            kk=K+["year"]
            sw=by[by.calendar_season=="Summer"].merge(by[by.calendar_season=="Winter"],
                on=kk,suffixes=("_summer","_winter"),validate="one_to_one")
            for m in STATES: sw[m]=sw[m+"_summer"]-sw[m+"_winter"]
            sw=sw[kk+STATES]
            save(sw,out,"summer_minus_winter_by_seed_year")
            save(stats(sw,C+["year"],STATES),out,"summer_minus_winter_summary")
            vv=pair_time(sw,["spatial","exchange","seed","year"],STATES)
            save(vv,out,"summer_winter_interaction_by_seed_year")
            save(stats(vv,["spatial","exchange","year"],STATES),out,"summer_winter_interaction_summary")
    mid=d[d.year.isin(YEARS)].groupby(K+["calendar_season"])[STATES].mean().reset_index()
    save(mid,out,"season_years2_4_by_seed")
    save(stats(mid,C+["calendar_season"],STATES),out,"season_years2_4_summary")
    p=pair_time(mid,["spatial","exchange","seed","calendar_season"],STATES)
    save(stats(p,["spatial","exchange","calendar_season"],STATES),out,"season_years2_4_seasonal_minus_constant")
    delta=mode_delta(mid,["spatial","season","seed","calendar_season"],DIVERSITY)
    save(delta,out,"diversity_exchange_minus_disabled_by_seed")
    save(stats(delta,C+["calendar_season"],DIVERSITY),out,"diversity_exchange_minus_disabled_summary")
    did=pair_time(delta,["spatial","exchange","seed","calendar_season"],DIVERSITY)
    save(did,out,"diversity_exchange_by_season_interaction_by_seed")
    save(stats(did,["spatial","exchange","calendar_season"],DIVERSITY),out,"diversity_exchange_by_season_interaction_summary")
    daily_fig(d,fig)

def raw_folder(root,key):
    s,t,e,i=key
    outer=root/s/t/e/f"seed_{i}"
    opts=[p for p in (outer/f"seed_{i}",outer) if (p/"lineage.csv").is_file() and (p/"log.csv").is_file()]
    require(len(opts)==1,f"Expected one lineage.csv + log.csv under {outer}; found {opts}")
    return opts[0]

def rate_columns(d):
    den=d.n_observed.where(d.n_observed>0)
    d=d.copy()
    d["survival_rate"]=d.n_survived/den
    d["reproduction_rate"]=d.n_reproduced/den
    d["mean_offspring"]=d.total_offspring/den
    return d

def count_outcomes(d,keys):
    out=d.groupby(keys,observed=True,sort=False).agg(n_observed=("organism_id","size"),
             n_survived=("survived","sum"),n_reproduced=("reproduced","sum"),
             total_offspring=("offspring","sum")).reset_index()
    return out

def with_all(d,keys):
    a=count_outcomes(d,keys).assign(birth_exchange_group="all")
    b=count_outcomes(d,keys+["birth_exchange_group"])
    return pd.concat([a,b],ignore_index=True)

def combos(d,keys):
    # Distinct combinations of the four discretized behavior phenotypes, NOT genome diversity.
    out=[]
    for separate in [False,True]:
        k=keys+ (["birth_exchange_group"] if separate else [])
        c=d.groupby(k+["combo"],observed=True,sort=False).size().rename("n").reset_index()
        c["same_pairs"]=c.n*(c.n-1)
        z=c.groupby(k,observed=True,sort=False).agg(n_observed=("n","sum"),
                                     n_combinations=("combo","size"),same_pairs=("same_pairs","sum")).reset_index()
        z["combo_diversity"]=1-z.same_pairs/(z.n_observed*(z.n_observed-1)).where(z.n_observed>1)
        if not separate: z["birth_exchange_group"]="all"
        out.append(z)
    return pd.concat(out,ignore_index=True)

def read_lineage(folder,key,daycounts,ref):
    path=folder/"lineage.csv"; stamp=path.stat()
    log=pd.read_csv(folder/"log.csv",usecols=["step"])
    require(np.array_equal(log.step.to_numpy(),np.arange(STEPS)),f"{folder}: incomplete raw step log")
    cols=["organism_id","parent_id","birth_step","death_step","gene_exchange_occurred",
          "gene_exchange_changed_bit_count",*BC]
    d=pd.read_csv(path,usecols=cols)
    require((stamp.st_size,stamp.st_mtime_ns)==(path.stat().st_size,path.stat().st_mtime_ns),f"{path}: source changed")
    for c in ["organism_id","parent_id","birth_step","death_step","gene_exchange_changed_bit_count",*BC]:
        d[c]=pd.to_numeric(d[c],errors="raise")
    d["organism_id"]=integer(d.organism_id,f"{path}: IDs")
    require(d.organism_id.is_unique,f"{path}: duplicate ID")
    b=integer(d.birth_step,f"{path}: birth step")
    require(b.le(LAST).all() and (d.death_step.isna()|((d.death_step>=b)&(d.death_step<=LAST)&
                np.equal(d.death_step,np.floor(d.death_step)))).all(),f"{path}: invalid lifetime")
    d["birth_step"]=b
    flags=d.gene_exchange_occurred.fillna(False).astype(str).str.strip().str.lower()
    require(flags.isin(["true","false","1","0","1.0","0.0","yes","no"]).all(),f"{path}: unexpected exchange flag")
    ev=flags.isin(["true","1","1.0","yes"])
    changed=integer(d.gene_exchange_changed_bit_count.fillna(0),f"{path}: changed bits")
    require(not ((changed>0)&~ev).any(),f"{path}: change without event")
    d["birth_exchange_group"]=np.select([changed.gt(0),ev],["effective_exchange","exchange_no_change"],default="no_exchange")
    obs=d[d.parent_id.notna()].copy()
    p=integer(obs.parent_id,f"{path}: invalid parent ID")
    obs["parent_id"]=p
    parent_birth=p.map(d.set_index("organism_id").birth_step)
    require(parent_birth.notna().all() and (obs.birth_step>=parent_birth).all(),f"{path}: missing/invalid parent")
    elapsed=obs.birth_step-parent_birth
    require(len(obs)==int(daycounts.birth_count.sum()),f"{path}: birth count differs from daily")
    counts=obs.assign(event=obs.birth_exchange_group.ne("no_exchange"),
                      effective=obs.birth_exchange_group.eq("effective_exchange"),
                      day=obs.birth_step//DAY).groupby("day").agg(
                          birth_count=("organism_id","size"),
                          gene_exchange_event_count=("event","sum"),
                          gene_exchange_effective_count=("effective","sum")).reindex(range(DAYS),fill_value=0)
    close(counts[COUNTS].sum(),daycounts[COUNTS].sum(),f"{path}: lineage/daily exchange totals")
    close(counts.groupby(counts.index//365)[COUNTS].sum(),
          daycounts.groupby("year",sort=True)[COUNTS].sum(),f"{path}: lineage/daily yearly exchange totals")
    for c in BC:
        x=obs[c].to_numpy(dtype=float)
        require(np.isfinite(x).all() and (x>=0).all() and (x<=1).all()
                and np.allclose(x*20,np.round(x*20),rtol=0,atol=1e-7),f"{path}: invalid discrete trait {c}")
        obs[c]=np.rint(x*20).astype("int8")
    obs["birth_year"]=obs.birth_step//3650+1
    obs["birth_day"]=obs.birth_step//DAY%365+1
    _,obs["calendar_season"]=calendar(obs.birth_day)
    obs["transition_to"],obs["transition_side"]=transition(obs.birth_day)
    # Full H200 comparison to existing Section 6.5 summary; match its strict later-birth rule.
    counts_by_h={}
    for h in (200,400):
        counts_by_h[h]=obs.loc[elapsed.gt(0)&elapsed.le(h)].groupby("parent_id").size()
    def outcomes(h,cutoff):
        z=obs[obs.birth_step<=LAST-cutoff].copy()
        z["survived"]=(z.death_step.isna()|z.death_step.gt(z.birth_step+h)).astype("int8")
        z["offspring"]=z.organism_id.map(counts_by_h[h]).fillna(0).astype("int64")
        z["reproduced"]=z.offspring.gt(0).astype("int8")
        return z
    full=outcomes(200,200)
    a=rate_columns(count_outcomes(full,["birth_exchange_group"]).set_index("birth_exchange_group").reindex(BG).fillna(0).reset_index())
    r=ref.set_index("birth_exchange_group").reindex(BG)
    require(len(ref)==3 and ref.horizon_steps.eq(200).all() and r.n_observed.notna().all(),f"{path}: invalid H200 reference")
    close(a.n_observed,r.n_observed,f"{path}: H200 n_observed differs from existing summary")
    for c in RATES:
        # Zero-denominator groups are missing, not zero.
        close(a[c],r[c].where(r.n_observed>0),f"{path}: H200 {c} differs from existing summary")
    del full
    tables={"birth":[],"bins":[],"transitions":[]}
    combo_table=None
    for h in (200,400):
        z=outcomes(h,400)
        # All years reported separately; primary aggregation later uses only complete years 2–4.
        ke=["birth_year","calendar_season"]
        tables["birth"].append(with_all(z,ke).assign(horizon_steps=h))
        for c,t in zip(BC,TRAITS):
            a=with_all(z,ke+[c]).rename(columns={c:"trait_index"})
            tables["bins"].append(a.assign(trait=t,horizon_steps=h))
        trans=z[z.transition_to!=""]
        tables["transitions"].append(with_all(trans,["birth_year","transition_to","transition_side"]).assign(horizon_steps=h))
        if h==200:
            z["combo"]=sum(z[c].astype("int64")*(21**i) for i,c in enumerate(BC))
            combo_table=combos(z,ke)
        del z
    result={name:tag(pd.concat(parts,ignore_index=True),key) for name,parts in tables.items()}
    result["combos"]=tag(combo_table,key)
    result["validation"]=pd.DataFrame([dict(zip(K,key))|{"raw_births":len(obs),"h200_observed":int(ref.n_observed.sum()),
                                  "common_h400_observed":int((obs.birth_step<=LAST-400).sum()),
                                  "status":"OK"}])
    return result

def file_signature(p):
    st=p.stat()
    return [str(p.resolve()),st.st_size,st.st_mtime_ns]

def cache_trial(folder,key,daycounts,ref,cache,refs_path,daily_path):
    name="__".join(map(str,key))+".zip"
    path=cache/name
    manifest={"version":VERSION,"inputs":[file_signature(p) for p in
               (folder/"lineage.csv",folder/"log.csv",refs_path,daily_path)]}
    if path.is_file():
        try:
            with zipfile.ZipFile(path) as z:
                if json.loads(z.read("manifest.json"))==manifest:
                    tables={n:pd.read_csv(z.open(n+".csv")) for n in ("birth","bins","transitions","combos","validation")}
                    print("Cached OK: "+"/".join(map(str,key)),flush=True)
                    return tables
        except (OSError,ValueError,KeyError,zipfile.BadZipFile):
            pass
    parts=read_lineage(folder,key,daycounts,ref)
    tmp=path.with_suffix(".tmp")
    with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False))
        for n,a in parts.items(): z.writestr(n+".csv",a.to_csv(index=False))
    tmp.replace(path)
    print("Lineage OK: "+"/".join(map(str,key)),flush=True)
    return parts

def pooled_counts(d,keys):
    return rate_columns(d.groupby(keys,observed=True,sort=True)[NAMES].sum().reset_index())

def filter_support(d):
    return d[d.n_observed>=MIN_N].copy()

def birth_deltas(d,keys):
    parts=[]
    for b in ("no_exchange","exchange_no_change"):
        a=d[d.birth_exchange_group=="effective_exchange"]
        base=d[d.birth_exchange_group==b]
        z=a.merge(base,on=keys,suffixes=("_effective","_comparison"),validate="one_to_one")
        z=z[(z.n_observed_effective>=MIN_N)&(z.n_observed_comparison>=MIN_N)].copy()
        for m in RATES: z[m]=z[m+"_effective"]-z[m+"_comparison"]
        parts.append(z[keys+["n_observed_effective","n_observed_comparison",*RATES]].assign(comparison=b))
    return pd.concat(parts,ignore_index=True)

def relative_fitness(bins,out):
    # Within one trial, compare each value to one common reference value, in the same season.
    # Select ref once per spatial/exchange/trait from the largest pooled birth support
    # among bins with >=5 supported seeds in EVERY time-condition/calendar-season pair.
    d=filter_support(bins[bins.birth_exchange_group=="all"])
    choose=d[d.horizon_steps==200]
    ref_rows=[]
    for (s,e,t),g in choose.groupby(["spatial","exchange","trait"]):
        support=g.groupby(["trait_index","season","calendar_season"]).seed.nunique().unstack(["season","calendar_season"],fill_value=0)
        support=support.reindex(columns=pd.MultiIndex.from_product([TIME,CAL],names=["season","calendar_season"]),fill_value=0)
        candidates=support.index[support.ge(MIN_SEEDS).all(axis=1)]
        if len(candidates):
            sizes=g[g.trait_index.isin(candidates)].groupby("trait_index").n_observed.sum()
            val=int(sizes.sort_index().idxmax())
            ref_rows.append({"spatial":s,"exchange":e,"trait":t,"reference_index":val})
    refs=pd.DataFrame(ref_rows,columns=["spatial","exchange","trait","reference_index"])
    refs["reference_index"]=refs.reference_index.astype("int64")
    refs["reference_value"]=refs.reference_index/20
    save(refs,out,"fitness_common_reference_values")
    d=d.merge(refs,on=["spatial","exchange","trait"],validate="many_to_one")
    key=K+["calendar_season","trait","horizon_steps"]
    ref=d[d.trait_index==d.reference_index][key+RATES+["n_observed"]]
    z=d.merge(ref,on=key,suffixes=("","_reference"),validate="many_to_one")
    for m in RATES: z[m]=z[m]-z[m+"_reference"]
    z=z[key+["trait_index","trait_value","reference_index","reference_value","n_observed","n_observed_reference",*RATES]]
    save(z,out,"fitness_relative_to_common_value_by_seed")
    sk=C+["calendar_season","trait","trait_index","trait_value","reference_index","reference_value","horizon_steps"]
    save(stats(z,sk,RATES),out,"fitness_relative_to_common_value_summary")
    # Relative fitness change between two calendar seasons; compare changes for the same seed
    # and trait value in constant and seasonal environments.
    ks=K+["trait","trait_index","trait_value","reference_index","reference_value","horizon_steps"]
    comparisons=[]
    for i, a in enumerate(CAL):
        for b in CAL[i+1:]:
            v=z[z.calendar_season==a].merge(z[z.calendar_season==b],on=ks,suffixes=("_a","_b"),validate="one_to_one")
            for m in RATES: v[m]=v[m+"_b"]-v[m+"_a"]
            comparisons.append(v[ks+RATES].assign(season_from=a,season_to=b))
    q=pd.concat(comparisons,ignore_index=True)
    save(q,out,"fitness_relative_season_change_by_seed")
    summarykeys=[k for k in ks if k!="seed"]+["season_from","season_to"]
    save(stats(q,summarykeys,RATES),out,"fitness_relative_season_change_summary")
    paired=pair_time(q,[k for k in ks if k!="season"]+["season_from","season_to"],RATES)
    save(paired,out,"fitness_relative_season_change_interaction_by_seed")
    save(stats(paired,[k for k in summarykeys if k!="season"],RATES),out,"fitness_relative_season_change_interaction_summary")
    return z

def fitness_fig(bins,fig):
    d=filter_support(bins[bins.birth_exchange_group=="all"])
    a=stats(d,C+["calendar_season","trait","trait_index","horizon_steps"],RATES)
    # Disabled, fixed high and evolvable random illustrated; all five modes remain in CSV.
    for s,t,e in product(SPATIAL,TIME,["none","fixed_100_50","evolvable_random"]):
        f,axes=plt.subplots(2,4,figsize=(13,6),sharex="col",layout="constrained")
        for j,(trait,title) in enumerate(zip(TRAITS,LABELS)):
            for i,(h,m) in enumerate([(200,"survival_rate"),(400,"mean_offspring")]):
                ax=axes[i,j]
                for cal in CAL:
                    z=a[(a.spatial==s)&(a.season==t)&(a.exchange==e)&(a.trait==trait)&
                        (a.horizon_steps==h)&(a.calendar_season==cal)].set_index("trait_index").reindex(range(21))
                    vals=z[m+"_mean"].where(z[m+"_n"]>=MIN_SEEDS)
                    # Missing/unsupported values break lines; no interpolation.
                    ax.plot(np.arange(21)/20,vals.to_numpy(float),marker=".",ms=4,lw=1,color=COLORS[cal],label=cal)
                if i==0: ax.set_title(title)
                if j==0: ax.set_ylabel("Survival at H200" if i==0 else "Offspring by H400")
                if i==1: ax.set_xlabel("Birth trait value")
        axes[0,0].legend(frameon=False,fontsize=8)
        f.suptitle(f"{s} / {t} / {MODE_LABELS[e]} (years 2–4)")
        done(f,fig,f"04_fitness_{s}_{t}_{e}")

def exchange_fig(d,fig):
    z=stats(d,C+["calendar_season","horizon_steps","comparison"],RATES)
    for t in TIME:
        f,axes=plt.subplots(2,2,figsize=(10,6),sharex=True,layout="constrained")
        for j,s in enumerate(SPATIAL):
            for i,(h,m) in enumerate([(200,"survival_rate"),(400,"mean_offspring")]):
                ax=axes[i,j]
                for e in MODES[1:]:
                    a=z[(z.spatial==s)&(z.season==t)&(z.exchange==e)&(z.horizon_steps==h)&
                        (z.comparison=="no_exchange")].set_index("calendar_season").reindex(CAL)
                    y=a[m+"_mean"].where(a[m+"_n"]>=MIN_SEEDS)
                    ax.plot(range(4),y.to_numpy(float),marker="o",ms=4,color=MODE_COLORS[e],label=MODE_LABELS[e])
                ax.axhline(0,color="black",lw=.8)
                ax.set_xticks(range(4),CAL)
                if i==0: ax.set_title("Random" if s=="random" else "4 patches")
                ax.set_ylabel("H200 survival difference" if i==0 else "H400 offspring difference")
        axes[0,0].legend(frameon=False,fontsize=8)
        done(f,fig,f"05_effective_minus_no_exchange_{t}")

def raw_analysis(parts,out,fig):
    b=parts["birth"]; bins=parts["bins"]; trans=parts["transitions"]; combo=parts["combos"]
    for label,d in [("birth_outcomes",b),("birth_trait_bins",bins),("transition_outcomes",trans)]:
        z=rate_columns(d)
        if "trait_index" in z: z["trait_value"]=z.trait_index/20
        z.to_csv(out/f"{label}_by_seed_year.csv.gz",index=False,compression="gzip",float_format="%.10g")
        if label!="birth_trait_bins":
            keys=C+["birth_year","horizon_steps","birth_exchange_group"]
            keys+=["calendar_season"] if label=="birth_outcomes" else ["transition_to","transition_side"]
            save(stats(filter_support(z),keys,RATES+["n_observed"]),out,f"{label}_summary_year")
    for name,d in [("birth",b),("bins",bins),("transitions",trans)]:
        w=d[d.birth_year.isin(YEARS)]
        extra=(["calendar_season"] if name!="transitions" else ["transition_to","transition_side"])
        if name=="bins": extra+=["trait","trait_index"]
        keys=K+extra+["horizon_steps","birth_exchange_group"]
        p=pooled_counts(w,keys)
        if name=="bins": p["trait_value"]=p.trait_index/20
        save(p,out,f"{name}_years2_4_by_seed")
        sk=[i for i in keys if i!="seed"]
        if name=="bins": sk+=["trait_value"]
        save(stats(filter_support(p),sk,RATES+["n_observed"]),out,f"{name}_years2_4_summary")
        dk=[i for i in keys if i!="birth_exchange_group"]
        if name=="bins": dk+=["trait_value"]
        delta=birth_deltas(p,dk)
        save(delta,out,f"{name}_effective_differences_by_seed")
        save(stats(delta,[i for i in dk if i!="seed"]+["comparison"],RATES),out,f"{name}_effective_differences_summary")
        dp=pair_time(delta,[i for i in dk if i!="season"]+["comparison"],RATES)
        save(dp,out,f"{name}_effective_differences_season_interaction_by_seed")
        save(stats(dp,[i for i in dk if i not in ("season","seed")]+["comparison"],RATES),out,f"{name}_effective_differences_season_interaction_summary")
        if name=="bins":
            relative_fitness(p,out)
            fitness_fig(p,fig)
        if name=="birth": exchange_fig(delta,fig)
    save(combo,out,"birth_behavior_combination_diversity_by_seed_year")
    cd=combo[combo.birth_year.isin(YEARS)&(combo.n_observed>=MIN_N)]
    # Average year-specific Simpson diversity, requiring all three full years.
    ck=K+["calendar_season","birth_exchange_group"]
    x=cd.groupby(ck).combo_diversity.agg(["mean","count"]).reset_index()
    x=x[x["count"]==len(YEARS)].rename(columns={"mean":"combo_diversity"})
    save(x,out,"birth_behavior_combination_diversity_years2_4_by_seed")
    save(stats(x,[k for k in ck if k!="seed"],["combo_diversity"]),out,"birth_behavior_combination_diversity_years2_4_summary")
    c=mode_delta(x[x.birth_exchange_group=="all"],["spatial","season","seed","calendar_season"],["combo_diversity"])
    save(c,out,"birth_combination_diversity_exchange_minus_disabled_by_seed")
    v=pair_time(c,["spatial","exchange","seed","calendar_season"],["combo_diversity"])
    save(stats(v,["spatial","exchange","calendar_season"],["combo_diversity"]),out,"birth_combination_diversity_exchange_by_season_interaction")

README = """Exploratory hypothesis 2 follow-up, main experiment (20 conditions x 10 seeds).
Daily inputs: all 5 years, one row per day per seed; yearly reference matched.
Calendar seasons: Spring Mar-May, Summer Jun-Aug, Autumn Sep-Nov, Winter Jan-Feb + Dec
in the same simulation year (not one contiguous winter). Jan 1 = day 1; no leap day.
Calendar seasons are labels, not necessarily the lowest/highest food supply.
Summer-minus-winter interactions subtract the same contrast in constant conditions;
this is descriptive and winter spans separated portions of the simulation year.
Primary offspring and diversity contrasts: years 2-4, excluding initialization and
end-of-run censoring; yearly tables also include years 1 and 5 (year 5 incomplete
for the common H400 birth cohort). H200/H400 use the identical complete H400 cohort.
Birth-year/season means classify by BIRTH date, not the entire observation interval.
Transition tables: 20 birth days immediately before/after Mar 1, Jun 1, Sep 1, Dec 1.
A pre20 H400 follow-up crosses the calendar boundary, but this does not track later generations.
Only non-founder births. Survival = death missing or strictly after birth+h;
offspring = direct children born strictly later and within h, matches prior H200 analysis.
Raw full H200 cohort is validated against previous auxiliary/offspring_by_seed.csv.
Counts in primary offspring tables pool births within each seed over years 2-4;
then arithmetic mean/SD across seeds (SD ddof=1). No treating births/days as independent seeds.
Rates: survival_rate, reproduction_rate, mean_offspring. N=number of births.
Only >=30 births per seed-cell are used in summaries/comparisons, >=5 supported seeds
for plotted fitness and birth-group contrasts; all raw counts retained.
Trait values are 0..1 in 0.05 increments (trait_index/20); "all" pools birth groups.
Relative fitness uses one common *supported* reference trait value selected per
spatial/exchange/trait, same in all calendar seasons and constant/seasonal conditions.
Difference = value minus reference within a seed, same season; subsequent differences
are season_to minus season_from, and interaction = seasonal minus constant.
Effective differences = effective birth group minus no-exchange or exchange-no-change
within a seed, same condition/season (also same trait value for bins).
Birth groups are not randomly assigned; trait-fitness and group differences are associations.
Mode contrasts = exchange-enabled condition minus disabled, same spatial/time/seed/season;
interaction = contrast in seasonal minus contrast in constant.
Daily and locus-diversity means are unweighted daily means within each seed; daily
overview graph averages the 5 exchange modes equally within seed first; other
daily plots separate modes. Graphs show means, not formal significance; SD/n in CSV.
Birth combination diversity: probability two distinct births have different 4-trait
phenotype combinations, 1-sum(n_i*(n_i-1))/(N*(N-1)), not genomic diversity;
computed per year, then averaged across complete years 2-4, within seed.
No inference on causality, optimal trait combinations, future-season descendant fitness,
or long-term selection from these descriptive analyses alone.
All data and figures are exploratory pending thesis figure selection.
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--analysis-root",type=Path,default=ROOT/"results"/"thesis_analysis",
                   help="parent of main_experiment_20, or that directory itself")
    p.add_argument("--raw-root",type=Path,help="directory containing random/ and patch4/ main experiment")
    p.add_argument("--output-dir",type=Path,default=ROOT/"results"/"seasonal_traits_analysis")
    p.add_argument("--daily-only",action="store_true",help="skip raw lineage; only daily analyses, no final all-analysis ZIP")
    args=p.parse_args()
    base=args.analysis_root.resolve()
    if base.name!=MAIN: base=base/MAIN
    out=args.output_dir.resolve()
    require(base.is_dir(),f"Missing daily analysis root: {base}")
    raw=None
    if not args.daily_only:
        if args.raw_root is not None: raw=args.raw_root.resolve()
        else:
            x=ROOT/"results"/"experiments"
            candidates=list(dict.fromkeys(v.resolve() for v in (x/"本実験"/MAIN,x/MAIN) if v.is_dir()))
            require(len(candidates)==1,f"Expected one raw main experiment directory, found {candidates}; specify --raw-root.")
            raw=candidates[0]
        require(raw.is_dir(),f"Missing raw experiment directory: {raw}")
    for source in [base]+([raw] if raw else []):
        require(out!=source and source not in out.parents and out not in source.parents,"Output overlaps source directory")
    out.mkdir(parents=True,exist_ok=True)
    data=out/"data"; fig=out/"figures"
    data.mkdir(exist_ok=True);fig.mkdir(exist_ok=True)
    # Keep daily-only products separate, so stale prior full results cannot enter daily ZIP.
    if args.daily_only:
        data=out/"daily_only_data"; fig=out/"daily_only_figures"
        data.mkdir(exist_ok=True);fig.mkdir(exist_ok=True)
    setup_plot()
    d=read_daily(base)
    daily_analysis(d,data,fig)
    (out/"README.txt").write_text(README,encoding="utf-8")
    print("Daily analyses completed.",flush=True)
    if not args.daily_only:
        ref_path=base/"auxiliary"/"offspring_by_seed.csv"
        ref=pd.read_csv(ref_path)
        require(len(ref)==600 and not ref.duplicated(K+["birth_exchange_group"]).any(),"Expected 600 H200 reference rows")
        expected=set((*k,i,g) for k in CONDS for i in SEEDS for g in BG)
        require(set(ref[K+["birth_exchange_group"]].itertuples(index=False,name=None))==expected,"Unexpected H200 reference keys")
        cache=out/"cache"
        cache.mkdir(exist_ok=True)
        parts={k:[] for k in ["birth","bins","transitions","combos","validation"]}
        groups=d.groupby(K,sort=False)
        refgroups=ref.groupby(K,sort=False)
        for s,t,e in CONDS:
            dp=base/"daily_by_seed"/s/t/e/"daily_by_seed.csv.gz"
            for seed in SEEDS:
                key=(s,t,e,seed)
                r=cache_trial(raw_folder(raw,key),key,groups.get_group(key),refgroups.get_group(key),cache,ref_path,dp)
                for name,a in r.items(): parts[name].append(a)
        parts={name:pd.concat(a,ignore_index=True) for name,a in parts.items()}
        require(len(parts["validation"])==200 and parts["validation"].status.eq("OK").all(),"Incomplete raw analysis")
        save(parts["validation"],data,"lineage_validation")
        raw_analysis(parts,data,fig)
    zipname="seasonal_traits_daily_only.zip" if args.daily_only else "seasonal_traits_analysis.zip"
    zpath=out/zipname; temp=out/(zipname+".tmp")
    with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        z.write(out/"README.txt","README.txt")
        for folder in [data,fig]:
            for path in sorted(folder.glob("*")):
                if path.is_file(): z.write(path,folder.name+"/"+path.name)
    temp.replace(zpath)
    print(f"Completed: {zpath}",flush=True)

if __name__=="__main__":
    main()
