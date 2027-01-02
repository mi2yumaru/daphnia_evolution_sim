"""Section 6.7: resource supply sensitivity (600 trials, read-only).
Place both section6_7_*_data.zip archives in data/thesis_inputs (or the legacy repository root).
Requires numpy, pandas, matplotlib. No simulation or raw logs required.

Run:
    python scripts/figures/plot_section6_7_resource_supply.py
    python scripts/figures/plot_section6_7_resource_supply.py --supplementary --pdf
"""
from pathlib import Path
from itertools import product
import argparse
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
RATES = [.01, .02, .03]
SP = ["random", "patch4"]
SE = ["constant", "seasonal"]
EX = ["none", "fixed_100_50", "fixed_50_25", "evolvable_zero", "evolvable_random"]
EN = EX[1:]
K = ["resource_rate", "spatial", "season", "exchange", "seed"]
ENV = K[:3]
G = K[:-1]
COL = {"random": "#397DB8", "patch4": "#40834E"}
LAB = {"random": "Random", "patch4": "4P"}
RC = {0.01: "#397DB8", 0.02: "#666666", 0.03: "#D28B35"}
PHASE_COL = {"low":"#D6DCE4", "high":"#F3E4C6"}
# Redundant visual encodings: spatial condition by marker shape, temporal
# condition by line type and fill; resource rate by line type/marker.
SP_MARKER = {"random": "o", "patch4": "^"}
RATE_MARKER = {0.01: "o", 0.02: "s", 0.03: "^"}
RATE_LINE = {0.01: "-", 0.02: "--", 0.03: "-."}
PHASE_HATCH = {"low": "//", "high": ""}
PHASE_EDGE = {"low": "#9ca4ad", "high": "none"}
B = "birth_count"
E = "gene_exchange_eligible_count"
X = "gene_exchange_event_count"
Y = "gene_exchange_effective_count"
L = "gene_exchange_selected_loci_count"
C = "gene_exchange_changed_bit_count"
FLOW = ["exchange_events","effective_exchanges","selected_loci_total","changed_bits_total"]
CT = [B, "death_count","food_respawn_count","food_consumed_count",E,X,Y,L,C,
      "shared_food_cell_count","shared_food_consumer_count"]
ST = ["population_size","food_count","food_respawn_rate","average_energy",
      "average_generation","active_lineage_count","largest_lineage_share",
      "genetic_diversity_behavior","genetic_diversity_exchange",
      "mean_consumers_per_shared_food_when_shared","shared_food_cell_ratio",
      "move_rate","total_eat_rate","average_exploration_tendency","average_site_fidelity",
      "average_risk_tolerance","average_reproduction_timing",
      "average_gene_exchange_probability","average_gene_exchange_fraction"]
TR = ["average_gene_exchange_probability","average_gene_exchange_fraction"]
BG = ["no_exchange","exchange_no_change","effective_exchange"]
OM = ["survival_rate","reproduction_rate","mean_offspring","mean_offspring_among_reproduced"]
OC = ["n_observed","n_survived","n_reproduced","total_offspring"]
RATIO = {"eligible":(E,B), "event":(X,B), "effective":(Y,B),
         "effective_per_event":(Y,X), "changed":(C,L), "changed_per_birth":(C,B)}

def require(ok, msg):
    if not bool(ok): raise ValueError(msg)

def equal(a,b,msg):
    require(np.allclose(np.asarray(a,dtype=float),np.asarray(b,dtype=float),
                        atol=1e-8,rtol=1e-8,equal_nan=True),msg)

def ratio(a,b):
    return a/b.where(b>0)

def ratios(d):
    d=d.copy()
    for n,(a,b) in RATIO.items(): d[n]=ratio(d[a],d[b])
    return d

def read(root,kind,name,cols=None):
    path=root/f"section6_7_{kind}_data.zip"
    with zipfile.ZipFile(path) as z:
        with z.open(f"section6_7_{name}.csv") as f:
            return pd.read_csv(f,usecols=cols)

def expected(enabled=False):
    return pd.MultiIndex.from_tuples(list(product(RATES,SP,SE,EN if enabled else EX,range(10))),names=K)

def coverage(d, axes=(), values=None, enabled=False):
    axes=list(axes)
    require(not d.duplicated(K+axes).any(),f"Duplicate trial key / {axes}")
    idx=pd.MultiIndex.from_frame(d[K].drop_duplicates())
    exp=expected(enabled)
    require(len(idx)==len(exp) and idx.isin(exp).all(),f"Trial coverage / {axes}")
    if values is not None:
        ix=pd.MultiIndex.from_tuples([tuple(k)+tuple(v) for k in exp for v in values],names=K+axes)
        got=pd.MultiIndex.from_frame(d[K+axes])
        require(len(got)==len(ix) and got.isin(ix).all(),f"Incomplete {axes}")

def counts(d, cols, label):
    v=d[cols].to_numpy(float)
    require(np.isfinite(v).all() and (v>=0).all() and (v==np.floor(v)).all(),label+": invalid counts")

def state_counts(d,label):
    counts(d,CT,label)
    require(((d[Y]<=d[X]) & (d[X]<=d[E]) & (d[E]<=d[B]) & (d[C]<=d[L])).all(),
            label+": count order")
    require(d[[x for x in ST if x!="mean_consumers_per_shared_food_when_shared"]].notna().all().all(),
            label+": missing state")
    require(d.population_size.gt(0).all(),label+": zero population")

def check_flow_counts(d,label):
    counts(d,FLOW,label)
    require(d.effective_exchanges.le(d.exchange_events).all() and
            d.changed_bits_total.le(d.selected_loci_total).all(),label+": flow order")

def stats(d, keys, metrics):
    q=d.groupby(keys,sort=True,observed=True)[metrics].agg(["mean","std","count"])
    q.columns=[f"{a}_{b}" for a,b in q.columns]
    return q.reset_index()

def paired(d,axis,left,right,metrics,extra=()):
    ix=[k for k in K if k!=axis]+list(extra)
    a=d[d[axis].eq(left)].set_index(ix).sort_index()
    b=d[d[axis].eq(right)].set_index(ix).sort_index()
    require(a.index.is_unique and a.index.equals(b.index),f"Paired keys: {axis}")
    return (b[metrics]-a[metrics]).reset_index()

def flow_pivot(w,axis=()):
    p=w.pivot(index=K+list(axis),columns="cross_founder",values=FLOW)
    q=pd.DataFrame({
       "cross_share":ratio(p.effective_exchanges[True],p.effective_exchanges.sum(axis=1)),
       "q_same":ratio(p.changed_bits_total[False],p.selected_loci_total[False]),
       "q_cross":ratio(p.changed_bits_total[True],p.selected_loci_total[True]),
       "cross_locus_weight":ratio(p.selected_loci_total[True],p.selected_loci_total.sum(axis=1)),
       "Q":ratio(p.changed_bits_total.sum(axis=1),p.selected_loci_total.sum(axis=1)),
    })
    # A type with zero selected loci has zero weight. Rate itself remains undefined.
    x=q.cross_locus_weight; same=q.q_same; cross=q.q_cross
    equal(q.Q, (1-x)*same.fillna(0)+x*cross.fillna(0),"Weighted changed-locus identity")
    return q.reset_index()

def outcome_diff(z, extra=()):
    p=z.pivot(index=K+list(extra),columns="birth_exchange_group",values=OM)
    d=pd.DataFrame({m:p[m].effective_exchange-p[m].no_exchange for m in OM})
    d["offspring_vs_no_change"]=p.mean_offspring.effective_exchange-p.mean_offspring.exchange_no_change
    return d.reset_index()

def load(root):
    dv=read(root,"daily","validation"); ov=read(root,"offspring","validation")
    coverage(dv); coverage(ov,enabled=True)
    require(dv.status.eq("ok").all() and dv.daily_rows.eq(1825).all() and ov.status.eq("ok").all(),
            "Validation status")
    a=read(root,"daily","yearly_by_seed");a["year"]=a.period+1
    coverage(a,["year"],[(i,) for i in range(1,6)])
    require(a.alive_steps.eq(3650).all() and a.period_steps.eq(3650).all(),"Annual coverage/alive")
    equal(a.food_respawn_rate,a.resource_rate,"Yearly rate")
    state_counts(a,"Annual")
    a=ratios(a);last=a[a.year.eq(5)].copy()
    use=list(dict.fromkeys(K+["year","day_of_year","simulation_day","start_step","end_step","supply_phase"]+ST+CT))
    d=read(root,"daily","daily_last_year_by_seed",use)
    coverage(d,["day_of_year"],[(i,) for i in range(1,366)])
    require(d.year.eq(5).all() and d.simulation_day.eq(1460+d.day_of_year).all() and
            d.start_step.eq((d.simulation_day-1)*10).all() and d.end_step.eq(d.start_step+9).all(),
            "Daily time bounds")
    state_counts(d,"Daily"); d=ratios(d)
    ref=last.set_index(K).sort_index();dg=d.groupby(K,sort=True)
    equal(dg[CT].sum(),ref[CT],"Daily/year5 counts")
    stable=[x for x in ST if x!="mean_consumers_per_shared_food_when_shared"]
    equal(dg[stable].mean(),ref[stable],"Daily/year5 state means")
    w=read(root,"daily","window30_by_seed")
    coverage(w,["year","window30"],list(product(range(1,6),range(1,14))))
    require(w.n_days.eq(np.where(w.window30.eq(13),5,30)).all(),"Window duration")
    state_counts(w,"Windows")
    yr=w.groupby(K+["year"],sort=True)[CT].sum()
    equal(yr,a.set_index(K+["year"]).sort_index()[CT],"Window/annual counts")
    phase=read(root,"daily","phase_last_year_by_seed")
    coverage(phase,["supply_phase"])
    require(len(phase)==1200,"Phase count")
    require(phase.n_days.eq(phase.supply_phase.map({"constant":365,"low":92,"middle":181,"high":92})).all(),"Phase days")
    equal(phase.groupby(K,sort=True)[CT].sum(),ref[CT],"Phase/year5 counts")
    equal(d.groupby(K+["supply_phase"],sort=True)[CT].sum(),phase.set_index(K+["supply_phase"]).sort_index()[CT],"Phase/daily counts")
    phase=ratios(phase)
    st=read(root,"daily","daily_statistics_by_seed");coverage(st)
    equal(st.set_index(K).sort_index().population_cv,
          dg.population_size.std(ddof=0)/dg.population_size.mean(),"Population CV")
    gen=read(root,"daily","generation100_by_seed");coverage(gen)
    require(gen.reached_generation100.eq(True).all() and gen.average_generation.ge(100).all(),"Generation 100")
    f=read(root,"daily","within_cross_5year_by_seed")
    coverage(f,["cross_founder"],[(False,),(True,)])
    check_flow_counts(f,"Five-year flow")
    fy=read(root,"offspring","within_cross_yearly_by_seed")
    coverage(fy,["year","cross_founder"],list(product(range(1,6),[False,True])),enabled=True)
    check_flow_counts(fy,"Annual flow")
    equal(f.groupby(K,sort=True)[FLOW].sum(),a.groupby(K,sort=True)[[X,Y,L,C]].sum(),"Five-year flow/year counts")
    ac=a[a.exchange.ne("none")].set_index(K+["year"]).sort_index()
    equal(fy.groupby(K+["year"],sort=True)[FLOW].sum(),ac[[X,Y,L,C]],"Annual flow/log counts")
    equal(fy.groupby(K+["cross_founder"],sort=True)[FLOW].sum(),
          f[f.exchange.ne("none")].set_index(K+["cross_founder"]).sort_index()[FLOW],
          "Annual and five-year founder flow")
    q=flow_pivot(fy,["year"])
    fq=flow_pivot(f[f.exchange.ne("none")])
    require(q[["cross_share","Q","cross_locus_weight"]].notna().all().all(),"Undefined overall flow")
    o=read(root,"offspring","offspring_by_seed");counts(o,OC,"Offspring")
    require((o.n_survived.le(o.n_observed)&o.n_reproduced.le(o.n_observed)&
             o.total_offspring.ge(o.n_reproduced)).all(),"Invalid birth outcomes")
    for m,n,den in zip(OM,["n_survived","n_reproduced","total_offspring","total_offspring"],
                       ["n_observed","n_observed","n_observed","n_reproduced"]):
        equal(o[m],ratio(o[n],o[den]),"Outcome: "+m)
    full=o.query('cohort=="full_horizon" and stratum=="all" and horizon_steps==200').copy()
    coverage(full,["birth_exchange_group"],[(b,) for b in BG],enabled=True)
    c=o.query('cohort=="common_400" and stratum=="all"').copy()
    coverage(c,["birth_exchange_group","horizon_steps"],list(product(BG,[100,200,400])),enabled=True)
    require(c.groupby(K+["birth_exchange_group"]).n_observed.nunique().eq(1).all(),"Common birth cohort")
    require(c.query("horizon_steps==400").n_survived.eq(0).all(),"Unexpected H400 survivors")
    g=c.sort_values("horizon_steps").groupby(K+["birth_exchange_group"])
    require(g.n_survived.diff().dropna().le(0).all() and
            g.n_reproduced.diff().dropna().ge(0).all() and g.total_offspring.diff().dropna().ge(0).all(),"Horizon monotonicity")
    vv=ov.set_index(K).sort_index()
    equal(full.groupby(K).n_observed.sum().sort_index(),vv.observed_H200,"H200 observed")
    equal(a[a.exchange.ne("none")].groupby(K)[B].sum().sort_index(),vv.raw_births,"Raw births")
    op=o.query('cohort=="full_horizon" and stratum=="supply_phase" and horizon_steps==200').copy()
    require(not op.duplicated(K+["birth_exchange_group","supply_phase"]).any(),"Offspring phase duplicate")
    equal(op.groupby(K+["birth_exchange_group"])[OC].sum().sort_index(),
          full.set_index(K+["birth_exchange_group"]).sort_index()[OC],"Offspring phase partition")
    diff=outcome_diff(c,["horizon_steps"]); full_diff=outcome_diff(full)
    phase_diff=outcome_diff(op,["supply_phase"])
    print("Validated 600 trials, 219000 days, 39000 windows, 480 offspring trials.",flush=True)
    return a,last,d,w,phase,st,gen,q,fq,diff,full_diff,phase_diff,c

# ============================================================
# Drawing style: consistent with sections 6.8 and 6.9
# ============================================================
def style():
    plt.rcParams.update({"font.family":"serif",
        "font.serif":["Times New Roman","Liberation Serif","DejaVu Serif"],
        "font.size":11,"axes.titlesize":12,"axes.labelsize":11,"legend.fontsize":10,
        "axes.spines.top":False,"axes.spines.right":False,"savefig.dpi":300,
        "axes.grid":True,"grid.linestyle":"--","grid.alpha":.25,"axes.axisbelow":True,
        "pdf.fonttype":42,"ps.fonttype":42})

def prep(ax,title,yl,xl="Annual mean food respawn rate"):
    ax.set_title(title,loc="left",fontweight="normal",pad=7)
    ax.set_ylabel(yl);ax.set_xlabel(xl)

def env_handles():
    return [Line2D([0],[0],color=COL[s],ls="--" if t=="constant" else "-",
        marker=SP_MARKER[s],markerfacecolor="white" if t=="constant" else COL[s],
        label=f"{LAB[s]}-{'C' if t=='constant' else 'S'}") for s,t in product(SP,SE)]

def rate_handles(phase=False, seasons=False):
    h=[Line2D([0],[0],color=RC[r],lw=1.7,
              ls="None" if seasons else RATE_LINE[r],
              marker=RATE_MARKER[r],markerfacecolor="white",
              label=f"{r:.2f}") for r in RATES]
    if seasons:
        h.extend([Line2D([0],[0],color="#555555",ls=ls,label=t) for ls,t in [("--","Constant"),("-","Seasonal")]])
    if phase:
        h.extend([Patch(facecolor=PHASE_COL[p],edgecolor=PHASE_EDGE[p],
                        hatch=PHASE_HATCH[p],linewidth=0,alpha=.55,
                        label=p.capitalize()+" supply") for p in ["low","high"]])
    return h

def save(fig,out,name,pdf,handles=None):
    if handles:
        fig.legend(handles=handles,loc="lower center",ncol=len(handles),frameon=False,
                   bbox_to_anchor=(.5,.012))
        fig.tight_layout(rect=(0,.075,1,1),h_pad=1.75,w_pad=1.9)
    else:
        fig.tight_layout(h_pad=1.75,w_pad=1.9)
    for ext in (["png","pdf"] if pdf else ["png"]):
        fig.savefig(out/f"{name}.{ext}",bbox_inches="tight",facecolor="white",dpi=300)
    plt.close(fig)
    print(name,flush=True)

def resp(ax,d,m,scale=1):
    # Slight horizontal dodge on categorical supply axis avoids overlapping SD caps.
    for i,(s,t) in enumerate(product(SP,SE)):
        g=d[(d.spatial==s)&(d.season==t)].groupby("resource_rate")[m].agg(["mean","std"]).reindex(RATES)
        xx=np.arange(3)+(i-1.5)*.065
        ax.errorbar(xx,g["mean"]*scale,yerr=g["std"]*scale,color=COL[s],
                    ls="--" if t=="constant" else "-",marker=SP_MARKER[s],
                    mfc="white" if t=="constant" else COL[s],ms=4.5,capsize=2.5,lw=1.4)
    ax.set_xticks(range(3),["0.01","0.02","0.03"]);ax.set_xlim(-.28,2.28)

def baseline(ax,upper=None):
    # Do not hide SD bars beyond theoretical bounds.
    lo,hi=ax.get_ylim()
    ax.set_ylim(min(0,lo),max(upper,hi) if upper is not None else hi)

def share_limits(axs,lower=None):
    limits=[ax.get_ylim() for ax in axs]
    mn=min(l[0] for l in limits);mx=max(l[1] for l in limits)
    if lower is not None: mn=min(mn,lower)
    for ax in axs: ax.set_ylim(mn,mx)

def daily_line(ax,d,s,m,scale=1):
    for r in RATES:
        z=d[(d.spatial==s)&(d.resource_rate==r)&(d.season=="seasonal")]
        g=z.groupby("day_of_year")[m].agg(["mean","std"])
        xx=g.index.to_numpy(); mu=g["mean"].to_numpy()*scale;sd=g["std"].to_numpy()*scale
        ax.plot(xx,mu,color=RC[r],ls=RATE_LINE[r],marker=RATE_MARKER[r],
                markevery=(RATES.index(r)*10,45),mfc="white",ms=3.5,lw=1.35)
        ax.fill_between(xx,mu-sd,mu+sd,color=RC[r],alpha=.10,lw=0)
    ax.set_xlim(1,365);ax.set_xticks([1,90,180,270,365])

def shade_phase(ax, d):
    z=d.query('spatial=="random" and season=="seasonal" and exchange=="none" and seed==0 and resource_rate==0.02')
    z=z.sort_values("day_of_year")
    for ph in ["low","high"]:
        days=z.loc[z.supply_phase.eq(ph),"day_of_year"].to_numpy()
        for run in np.split(days,np.where(np.diff(days)!=1)[0]+1):
            if len(run):ax.axvspan(run[0]-.5,run[-1]+.5,facecolor=PHASE_COL[ph],
                                  edgecolor=PHASE_EDGE[ph],hatch=PHASE_HATCH[ph],
                                  alpha=.55,lw=0,zorder=0)

def plots(out,pdf,a,last,d,w,phase,st,gen,q,fq,diff,full_diff,phase_diff,c,supplementary):
    style()
    # 1: environmental response, all 50 trials per rate / spatial / season.
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3))
    for ax,(m,t,yl,sc) in zip(axs.flat,[
        ("population_size","(a) Population size","Individuals",1),
        ("food_count","(b) Remaining food","Food items",1),
        ("mean_consumers_per_shared_food_when_shared","(c) Shared food","Consumers per shared food",1),
        ("eligible","(d) Exchange eligibility","Eligible births (%)",100)]):
        prep(ax,t,yl);resp(ax,last,m,sc);baseline(ax,100 if m=="eligible" else None)
    save(fig,out,"resource_supply_population_encounter",pdf,env_handles())

    # 2: actual last-year daily series, 3 rates and 50 trials per line.
    # Phase shading is based on the middle-rate schedule, verified identical rankings.
    seasons=d.query('season=="seasonal"')
    ref=seasons.query('spatial=="random" and exchange=="none" and seed==0')
    pp=ref.pivot(index="day_of_year",columns="resource_rate",values="supply_phase")
    require(pp.nunique(axis=1).eq(1).all(),"Seasonal phase differs by supply rate")
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3),sharey="row")
    for i,(m,yl,sc) in enumerate([("population_size","Individuals",1),("eligible","Eligible births (%)",100)]):
        for j,s in enumerate(SP):
            ax=axs[i,j]
            prep(ax,f"({chr(97+i*2+j)}) {LAB[s]} - "+("population" if i==0 else "eligibility"),yl,"Day of final year")
            shade_phase(ax,d);daily_line(ax,d,s,m,sc)
        baseline(axs[i,0],100 if i else None)
    save(fig,out,"resource_supply_seasonal_daily",pdf,rate_handles(phase=True))

    # 3: fixed p=1, fraction=.5, isolates resource/environment from evolving traits.
    h=last.query('exchange=="fixed_100_50"')
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3))
    for ax,(m,t,yl,sc) in zip(axs.flat,[
        ("effective","(a) Effective exchanges","Effective births (%)",100),
        ("effective_per_event","(b) Effective exchanges per event","Effective events (%)",100),
        ("changed","(c) Changed loci","Selected loci changed (%)",100),
        ("changed_per_birth","(d) Changes per birth","Changed loci / birth",1)]):
        prep(ax,t,yl);resp(ax,h,m,sc)
        if m=="effective_per_event":
            # Narrow, explicitly ticked scale to show the high effective-event ratios.
            lo,hi=ax.get_ylim();ax.set_ylim(min(85,lo),max(100,hi))
        else:baseline(ax,100 if m=="effective" else None)
    save(fig,out,"resource_supply_fixed_exchange",pdf,env_handles())

    # 4: two evolving initial conditions; separate probability and fraction.
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3),sharey="col")
    for i,e in enumerate(EX[3:]):
        for j,(m,yl) in enumerate(zip(TR,["Exchange probability (%)","Exchange fraction (%)"])):
            ax=axs[i,j];prep(ax,f"({chr(97+i*2+j)}) "+("Zero initial" if i==0 else "Random initial")+" - "+("probability" if j==0 else "fraction"),yl)
            resp(ax,last[last.exchange.eq(e)],m,scale=100)
    for j in range(2):baseline(axs[0,j])
    save(fig,out,"resource_supply_exchange_traits",pdf,env_handles())

    # 5: year 5, lineage dominance (n=50); effective and selected-locus flow (n<=40).
    # Undefined within/cross locus rates are left NaN, never imputed as zero.
    q5=q.query("year==5")
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3))
    for ax,z,m,t,yl in [
        (axs[0,0],last,"largest_lineage_share","(a) Largest lineage","Population share (%)"),
        (axs[0,1],q5,"cross_share","(b) Cross-lineage effective exchanges","Cross-lineage / effective (%)"),
        (axs[1,0],q5,"q_same","(c) Within-lineage changes","Selected loci changed (%)"),
        (axs[1,1],q5,"q_cross","(d) Cross-lineage changes","Selected loci changed (%)")]:
        prep(ax,t,yl);resp(ax,z,m,100);baseline(ax,100 if m in ("largest_lineage_share","cross_share") else None)
    share_limits(list(axs[1]),0)
    save(fig,out,"resource_supply_lineage_flow",pdf,env_handles())

    # 6: common H400 birth cohort, compared within the same run.
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3))
    for ax,h,m,t,yl,sc in [
        (axs[0,0],200,"survival_rate","(a) Survival at H200","Difference (pp)",100),
        (axs[0,1],200,"mean_offspring","(b) Offspring by H200","Difference (offspring)",1),
        (axs[1,0],400,"reproduction_rate","(c) Reproduction experience by H400","Difference (pp)",100),
        (axs[1,1],400,"mean_offspring","(d) Offspring by H400","Difference (offspring)",1)]:
        prep(ax,t,yl);resp(ax,diff[diff.horizon_steps.eq(h)],m,sc)
        ax.axhline(0,color="black",lw=.8,zorder=0)
    share_limits(list(axs[:,1]),0)
    save(fig,out,"resource_supply_offspring_outcomes",pdf,env_handles())

    if supplementary:
        # Separate annual figures by initial state to avoid 12 lines on one panel.
        for e,tag in [(EX[3],"zero"),(EX[4],"random")]:
            fig,axs=plt.subplots(2,2,figsize=(10.8,7.3),sharey="row")
            for i,(m,yl) in enumerate(zip(TR,["Exchange probability","Exchange fraction"])):
                for j,s in enumerate(SP):
                    ax=axs[i,j];prep(ax,f"({chr(97+i*2+j)}) {LAB[s]} - "+("probability" if i==0 else "fraction"),yl,"Year")
                    for r,t in product(RATES,SE):
                        z=a[(a.resource_rate==r)&(a.season==t)&(a.spatial==s)&(a.exchange==e)]
                        g=z.groupby("year")[m].agg(["mean","std"])
                        # Mean +/- SD; lines connect annual means, not individual trajectories.
                        ax.errorbar(g.index.to_numpy()+({"constant":-.055,"seasonal":.055}[t]),
                            g["mean"],yerr=g["std"],color=RC[r],ls="--" if t=="constant" else "-",
                            marker=RATE_MARKER[r],mfc="white",ms=3,capsize=2,lw=1.1)
                    ax.set_xticks(range(1,6));ax.set_xlim(.75,5.25)
                baseline(axs[i,0])
            save(fig,out,f"resource_supply_supplement_annual_traits_{tag}",pdf,rate_handles(seasons=True))
        # Seasonal birth-phase outcomes; use full H200 cohorts, not common H400.
        fig,axs=plt.subplots(2,2,figsize=(10.8,7.3),sharey="row")
        for i,(m,yl,scale) in enumerate([("survival_rate","Difference (pp)",100),("mean_offspring","Difference (offspring)",1)]):
            for j,s in enumerate(SP):
                ax=axs[i,j];prep(ax,f"({chr(97+i*2+j)}) {LAB[s]} - "+("survival" if i==0 else "offspring"),yl,"Supply phase at birth")
                for r in RATES:
                    z=phase_diff[(phase_diff.season=="seasonal")&(phase_diff.spatial==s)&(phase_diff.resource_rate==r)]
                    g=z.groupby("supply_phase")[m].agg(["mean","std"]).reindex(["low","middle","high"])
                    x0=np.arange(3)+(RATES.index(r)-1)*.08
                    ax.errorbar(x0,g["mean"]*scale,yerr=g["std"]*scale,color=RC[r],marker=RATE_MARKER[r],ls=RATE_LINE[r],mfc="white",ms=4,capsize=2,lw=1.2)
                ax.set_xticks(range(3),["Low","Middle","High"]);ax.set_xlim(-.25,2.25);ax.axhline(0,color="k",lw=.8)
        save(fig,out,"resource_supply_supplement_birth_phase",pdf,rate_handles())

def tables(out,a,last,d,w,phase,st,gen,q,fq,diff,full_diff,phase_diff,c):
    em=ST+["genetic_diversity_all","eligible","shared_food_consumer_ratio"]
    xm=list(RATIO)
    fm=["cross_share","q_same","q_cross","cross_locus_weight","Q"]
    dm=OM+["offspring_vs_no_change"]
    traits=last[last.exchange.isin(EX[3:])]
    phkeys=ENV+["supply_phase"]
    # Match seed AND exchange, not individual births or days.
    sp=paired(last,"spatial","random","patch4",em)
    lowhigh=paired(last,"resource_rate",.01,.03,em+xm)
    midhigh=paired(last,"resource_rate",.02,.03,em+xm)
    psp=paired(phase.query('season=="seasonal"'),"spatial","random","patch4",["population_size","eligible"],["supply_phase"])
    traits100=gen[gen.exchange.isin(EX[3:])]
    # Descriptive trait contrast to the exchange-disabled condition (random initial).
    dr=paired(last[last.exchange.isin(["none","evolvable_random"])],"exchange","none","evolvable_random",TR)
    dr100=paired(gen[gen.exchange.isin(["none","evolvable_random"])],"exchange","none","evolvable_random",TR)
    outputs={
        "table1_environment":stats(last,ENV,em),
        "table2_exchange_traits":stats(traits,G,TR),
        "table3_offspring":stats(diff,ENV+["horizon_steps"],dm),
        "annual_by_condition":stats(a,G+["year"],em+xm),
        "annual_environment":stats(a,ENV+["year"],em),
        "exchange_by_condition":stats(last,G,xm),
        "fixed_exchange":stats(last.query('exchange=="fixed_100_50"'),ENV,xm),
        "exchange_enabled":stats(last[last.exchange.ne("none")],ENV,xm),
        "phase_environment":stats(phase,phkeys,["population_size","food_count","eligible","mean_consumers_per_shared_food_when_shared"]),
        "phase_paired_by_seed":psp,
        "phase_paired_summary":stats(psp,["resource_rate","supply_phase"],["eligible","population_size"]),
        "daily_statistics":stats(st,ENV,[x for x in st if x.startswith("corr_") or x=="population_cv"]),
        "window30_environment":stats(w,ENV+["year","window30"],ST+["gene_exchange_eligible_per_birth"]),
        "generation100":stats(traits100,G,TR+["simulation_day","average_generation"]),
        "generation100_by_seed":gen,
        "trait_difference_vs_disabled":stats(dr,ENV,TR),
        "trait_difference_vs_disabled_gen100":stats(dr100,ENV,TR),
        "within_cross_yearly_by_seed":q,
        "within_cross_yearly":stats(q,ENV+["year"],fm),
        "within_cross_by_condition":stats(q,G+["year"],fm),
        "within_cross_5year":stats(fq,ENV,fm),
        "offspring_common_by_seed":diff,
        "offspring_common_by_condition":stats(diff,G+["horizon_steps"],dm),
        "offspring_absolute":stats(c,G+["horizon_steps","birth_exchange_group"],OM),
        "offspring_full_H200":stats(full_diff,ENV,dm),
        "offspring_birth_phase_H200":stats(phase_diff,phkeys,dm),
        "paired_spatial_by_seed":sp,
        "paired_spatial_summary":stats(sp,["resource_rate","season"],em),
        "paired_rate_003_minus_001":lowhigh,
        "paired_rate_003_minus_002":midhigh,
        "paired_rate_summary_003_minus_001":stats(lowhigh,["spatial","season","exchange"],em+xm),
    }
    for n,v in outputs.items():v.to_csv(out/f"section6_7_{n}.csv",index=False)
    print(f"Wrote {len(outputs)} summary CSV files.",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-dir",type=Path,default=DATA_ROOT)
    p.add_argument("--output-dir",type=Path,default=ROOT/"results"/"thesis_figures")
    p.add_argument("--pdf",action="store_true",help="Also save vector PDF files")
    p.add_argument("--supplementary",action="store_true",help="Also draw 3 diagnostic figures")
    p.add_argument("--force",action="store_true",help="Replace previously generated section 6.7 outputs")
    args=p.parse_args();out=args.output_dir.resolve()
    if out.exists() and not args.force:
        require(not list(out.glob("resource_supply_*.png")) and
                not list(out.glob("resource_supply_*.pdf")) and
                not list(out.glob("section6_7_*.csv")),
                "Section 6.7 outputs already exist. Use --force to replace them.")
    data=load(args.input_dir.resolve())
    out.mkdir(parents=True,exist_ok=True)
    plots(out,args.pdf,*data,args.supplementary)
    tables(out,*data)
    print("Done:",out,flush=True)

if __name__=="__main__":
    main()
