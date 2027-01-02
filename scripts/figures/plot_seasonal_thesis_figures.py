"""Publication-oriented figures for the seasonal hypothesis follow-up.
Read only existing output from analyze_seasonal_traits.py (folder or ZIP).
Run from repository root: python scripts/figures/plot_seasonal_thesis_figures.py
No simulation, lineage extraction, or modification of previous analysis outputs.
"""
from pathlib import Path
from contextlib import contextmanager
import argparse
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, FormatStrFormatter
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[2]
SPATIAL = ("random", "patch4")
SP_LABEL = {"random": "Random", "patch4": "4 patches"}
SP_COLOR = {"random": "#377eb1", "patch4": "#397f52"}
TIME = ("constant", "seasonal")
MODES = ["none", "fixed_100_50", "fixed_50_25", "evolvable_zero", "evolvable_random"]
ENABLED = MODES[1:]
# The zero-initial disabled control was not in the supplied main-experiment data.
# Only these three conditions share the random-initial disabled comparison.
MATCHED = ["fixed_100_50", "fixed_50_25", "evolvable_random"]
MLABEL = {"none":"Disabled", "fixed_100_50":"Fixed high", "fixed_50_25":"Fixed mid",
          "evolvable_zero":"Evol. zero", "evolvable_random":"Evol. random"}
MCOLOR = {"none":"#777777","fixed_100_50":"#377eb1","fixed_50_25":"#8065a5",
          "evolvable_zero":"#397f52","evolvable_random":"#ce8c31"}
MARKER = {"none":"X","fixed_100_50":"o","fixed_50_25":"s","evolvable_zero":"^","evolvable_random":"D"}
CAL = ["Spring","Summer","Autumn","Winter"]
TRAITS = ["average_exploration_tendency","average_site_fidelity",
          "average_risk_tolerance","average_reproduction_timing"]
TLABEL = ["Exploration tendency","Site fidelity","Risk tolerance","Reproduction timing"]
KEY = ["spatial","season","exchange","seed"]
YEARS = (2,3,4)
SEEDS = tuple(range(10))
PROJ = "seasonal_traits_analysis"

def require(ok,msg):
    if not ok: raise ValueError(msg)

def close(a,b,msg):
    require(np.allclose(np.asarray(a,dtype=float),np.asarray(b,dtype=float),
                        rtol=1e-7,atol=1e-9,equal_nan=True),msg)

@contextmanager
def input_reader(path):
    if path.is_dir():
        base = path / "data" if (path / "data").is_dir() else path
        def read(name,cols=None):
            return pd.read_csv(base/(name+".csv"),usecols=cols)
        yield read
    else:
        with zipfile.ZipFile(path) as z:
            def read(name,cols=None):
                member=f"data/{name}.csv"
                require(member in z.namelist(), f"Missing ZIP member: {member}")
                with z.open(member) as f: return pd.read_csv(f,usecols=cols)
            yield read

def check_keys(d,keys,expected,label):
    require(not d.duplicated(keys).any(),f"{label}: duplicate keys")
    require(set(d[keys].itertuples(index=False,name=None))==set(expected),f"{label}: missing/unexpected keys")

def stats(d,keys,metrics):
    g=d.groupby(keys,sort=True,observed=True)[metrics].agg(["mean","std","count"])
    g.columns=[a+"_"+("n" if b=="count" else b) for a,b in g.columns]
    return g.reset_index()

def save_csv(d,out,name):
    d.to_csv(out/(name+".csv"),index=False,float_format="%.10g")

def setup():
    plt.rcParams.update({
      "font.family":"serif","font.serif":["Times New Roman","Liberation Serif","DejaVu Serif"],
      "font.size":11,"axes.titlesize":11.5,"axes.labelsize":11,"xtick.labelsize":10.5,
      "ytick.labelsize":10.5,"legend.fontsize":10.5,"axes.spines.top":False,
      "axes.spines.right":False,"axes.grid":True,"grid.color":"#b0b0b0","grid.alpha":.30,
      "grid.linestyle":"--","grid.linewidth":.6,"axes.axisbelow":True,
      "pdf.fonttype":42,"ps.fonttype":42,"savefig.facecolor":"white",
    })

def finish(fig,out,name):
    for ext in ("png","pdf"):
        fig.savefig(out/f"{name}.{ext}",dpi=300,bbox_inches="tight",pad_inches=.08)
    plt.close(fig)

def panel(ax,letter,title):
    ax.set_title(f"({letter}) {title}",loc="left",pad=5)

def daily_axis(ax):
    ax.axvspan(1,59.5,facecolor="#8d9eb4",edgecolor="#888888",hatch="//",alpha=.20,linewidth=0,zorder=0)
    ax.axvspan(151.5,243.5,color="#dfba6f",alpha=.15,zorder=0)
    ax.axvspan(334.5,365,facecolor="#8d9eb4",edgecolor="#888888",hatch="//",alpha=.20,linewidth=0,zorder=0)
    for b in (59.5,151.5,243.5,334.5): ax.axvline(b,color=".72",lw=.5,zorder=.5)
    ax.set_xlim(1,365)
    ax.set_xticks([1,60,152,244,335],["Jan","Mar","Jun","Sep","Dec"])
    ax.set_xlabel("Day of final year")

def cal_axis(ax):
    ax.set_xticks(range(4),CAL)
    ax.set_xlim(-.35,3.35)
    ax.axhline(0,color=".15",lw=.85,zorder=1)
    ax.set_xlabel("Season of birth" if getattr(ax,"birth_axis",False) else "Calendar season")

def time_handles():
    return [Line2D([0],[0],color="#555555",ls="--",marker="o",mfc="white",mec="#555555",label="Constant"),
            Line2D([0],[0],color="#555555",ls="-",marker="s",mfc="#555555",mec="#555555",label="Seasonal")]

def mode_handles(modes, linestyle="-"):
    return [Line2D([0],[0],color=MCOLOR[m],ls=linestyle,lw=1.4,marker=MARKER[m],ms=5,
                   mfc="white" if m=="fixed_50_25" else MCOLOR[m],label=MLABEL[m]) for m in modes]

def draw_daily(ax,d,sp,m,shade=True):
    for t,ls in [("constant","--"),("seasonal","-")]:
        q=d[(d.spatial==sp)&(d.season==t)&(d.year==5)].sort_values("day_of_year")
        require(len(q)==365 and q[m+"_n"].eq(10).all(),f"Invalid final-year daily data: {sp}/{t}/{m}")
        x=q.day_of_year.to_numpy();y=q[m+"_mean"].to_numpy();sd=q[m+"_std"].to_numpy()
        color=SP_COLOR[sp]
        if shade: ax.fill_between(x,y-sd,y+sd,color=color,alpha=.10 if t=="seasonal" else .055,lw=0)
        ax.plot(x,y,color=color,ls=ls,lw=1.55,alpha=1 if t=="seasonal" else .8,
                marker="s" if t=="seasonal" else "o", ms=3.5,
                mfc=color if t=="seasonal" else "white", mec=color,
                markevery=(22,45) if t=="seasonal" else (0,45))
    daily_axis(ax)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))

def read_exploration(read):
    b=read("bins_years2_4_by_seed",KEY+["calendar_season","trait","trait_value","horizon_steps","birth_exchange_group",
                                            "n_observed","survival_rate","mean_offspring"])
    b=b[(b.trait=="exploration_tendency")&(b.birth_exchange_group=="all")&
        b.trait_value.isin([0,.05])&b.horizon_steps.isin([200,400])]
    require(b.n_observed.ge(30).all(),"Insufficient births for a selected exploration value")
    expected=[(*k,cal,h,v) for k in ((s,t,e,i) for s in SPATIAL for t in TIME for e in MODES for i in SEEDS)
              for cal in CAL for h in (200,400) for v in (0,.05)]
    keys=KEY+["calendar_season","horizon_steps","trait_value"]
    check_keys(b,keys,expected,"exploration bins")
    idx=keys[:-1]
    low=b[b.trait_value==0].set_index(idx).sort_index()
    high=b[b.trait_value==.05].set_index(idx).sort_index()
    require(low.index.equals(high.index),"Exploration value alignment failed")
    delta=(high[["survival_rate","mean_offspring"]]-low[["survival_rate","mean_offspring"]]).reset_index()
    delta["n_births_000"]=low.n_observed.to_numpy()
    delta["n_births_005"]=high.n_observed.to_numpy()
    delta["survival_pp"]=delta.survival_rate*100
    # One value per seed: equal weight across 5 experimental exchange modes before SD.
    g=delta.groupby(["spatial","season","seed","calendar_season","horizon_steps"])[["survival_pp","mean_offspring"]].mean().reset_index()
    summary=stats(g,["spatial","season","calendar_season","horizon_steps"],["survival_pp","mean_offspring"])
    require(summary.survival_pp_n.eq(10).all(),"Unexpected exploration sample size")
    return delta,g,summary

def main_behavior(daily,summary,out):
    fig,axes=plt.subplots(3,2,figsize=(9.3,8.3),sharey=False)
    for j,s in enumerate(SPATIAL):
        a=axes[0,j]
        draw_daily(a,daily,s,TRAITS[0],shade=True)
        panel(a,"ab"[j],SP_LABEL[s]+" - exploration")
        a.set_ylabel("Exploration tendency")
        a.yaxis.set_major_formatter(FormatStrFormatter("%.3f" if s=="patch4" else "%.4f"))
        for i,(h,m,title,ylabel) in enumerate([(200,"survival_pp","H200 survival","Difference (pp)"),
                      (400,"mean_offspring","H400 offspring","Difference (offspring)")],1):
            ax=axes[i,j]
            for t,ls,marker,shift in [("constant","--","o",-.045),("seasonal","-","s",.045)]:
                q=summary[(summary.spatial==s)&(summary.season==t)&(summary.horizon_steps==h)].set_index("calendar_season").reindex(CAL)
                y=q[m+"_mean"].to_numpy();sd=q[m+"_std"].to_numpy()
                ax.errorbar(np.arange(4)+shift,y,yerr=sd,color=SP_COLOR[s],ls=ls,
                     marker=marker,ms=4.8,mfc="white" if t=="constant" else SP_COLOR[s],
                     lw=1.4,elinewidth=1.1,capsize=2.8,label=t.capitalize())
            ax.birth_axis=True;cal_axis(ax)
            panel(ax,"cdef"[(i-1)*2+j],SP_LABEL[s]+" - "+title)
            ax.set_ylabel(ylabel)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    # Match y ranges only for the same fitness measure, not the two distinct exploration scales.
    for i in (1,2):
        lo=min(ax.get_ylim()[0] for ax in axes[i,:]); hi=max(ax.get_ylim()[1] for ax in axes[i,:])
        # Keep zero visible without extra blank space.
        for ax in axes[i,:]:ax.set_ylim(lo,max(hi,abs(lo)*.015))
    for j in range(2):axes[1,j].set_xlabel("")
    fig.legend(handles=time_handles(),loc="lower center",bbox_to_anchor=(.5,.004),ncol=2,frameon=False)
    fig.subplots_adjust(left=.102,right=.98,top=.965,bottom=.105,wspace=.32,hspace=.48)
    finish(fig,out,"seasonal_exploration_and_outcomes")

def all_traits(daily,out):
    fig,axes=plt.subplots(4,2,figsize=(9.3,9.8))
    for i,(m,lab) in enumerate(zip(TRAITS,TLABEL)):
        for j,s in enumerate(SPATIAL):
            ax=axes[i,j]
            # Means only for visibility of fine within-year trends; SD provided in CSV.
            draw_daily(ax,daily,s,m,shade=False)
            panel(ax,"abcdefgh"[i*2+j],SP_LABEL[s]+" - "+lab.lower())
            ax.set_ylabel(lab)
            if i==0:ax.yaxis.set_major_formatter(FormatStrFormatter("%.3f" if s=="patch4" else "%.4f"))
            if i<3:ax.set_xlabel("")
    fig.legend(handles=time_handles(),loc="lower center",bbox_to_anchor=(.5,.003),ncol=2,frameon=False)
    fig.subplots_adjust(left=.105,right=.98,top=.975,bottom=.085,wspace=.34,hspace=.37)
    finish(fig,out,"seasonal_behavior_daily_all_traits")

def recurrence(read,out,tables):
    d=read("summer_winter_interaction_by_seed_year",["spatial","exchange","seed","year",*TRAITS])
    check_keys(d,["spatial","exchange","seed","year"],
               [(s,e,i,y) for s in SPATIAL for e in MODES for i in SEEDS for y in range(1,6)],"annual interaction")
    # Convert shape value contrasts (0–1) to percentage points for easier reading.
    d[TRAITS]=d[TRAITS]*100
    g=d.groupby(["spatial","seed","year"])[TRAITS].mean().reset_index()
    z=stats(g,["spatial","year"],TRAITS)
    save_csv(d,tables,"seasonal_recurrence_by_mode_seed_pp")
    save_csv(z,tables,"seasonal_recurrence_mean_sd_pp")
    fig,axes=plt.subplots(1,2,figsize=(9.3,3.05))
    for j,s in enumerate(SPATIAL):
        ax=axes[j]
        # Plot only years 2–5 to avoid domination by the initial transient. Y1 remains in CSV.
        for e in MODES:
            q=d[(d.spatial==s)&(d.exchange==e)&(d.year>=2)].groupby("year")[TRAITS[0]].mean()
            ax.plot(q.index,q,ls="--",color=MCOLOR[e],marker=MARKER[e],ms=3.8,lw=1.05,alpha=.86, mfc="white" if e=="fixed_50_25" else MCOLOR[e])
        q=z[(z.spatial==s)&(z.year>=2)]
        ax.errorbar(q.year,q[TRAITS[0]+"_mean"],yerr=q[TRAITS[0]+"_std"],
                    color="black",lw=1.7,marker="o",ms=4,elinewidth=1.2,capsize=3,zorder=5)
        ax.axhline(0,color=".15",lw=.8)
        ax.set_xticks([2,3,4,5]);ax.set_xlabel("Year")
        ax.set_ylabel("Summer-winter interaction (pp)")
        panel(ax,"ab"[j],SP_LABEL[s])
    fig.legend(handles=mode_handles(MODES, "--")+[Line2D([0],[0],color="black",marker="o",label="Mode mean")],
               loc="lower center",bbox_to_anchor=(.5,.005),ncol=3,frameon=False)
    fig.subplots_adjust(left=.09,right=.98,top=.90,bottom=.29,wspace=.38)
    finish(fig,out,"seasonal_exploration_recurrence")

def checked_combo_interaction(read):
    c=read("birth_combination_diversity_exchange_minus_disabled_by_seed")
    c=c[c.exchange.isin(MATCHED)].copy()
    keys=["spatial","exchange","seed","calendar_season"]
    w=c.pivot(index=keys,columns="season",values="combo_diversity")
    require(w.notna().all().all() and set(w.columns)==set(TIME),"Missing combo-diversity pair")
    z=(w.seasonal-w.constant).rename("combo_diversity").reset_index()
    check_keys(z,keys,[(s,e,i,ca) for s in SPATIAL for e in MATCHED for i in SEEDS for ca in CAL],"combo interaction")
    prior=read("birth_combination_diversity_exchange_by_season_interaction")
    prior=prior[prior.exchange.isin(MATCHED)].sort_values(["spatial","exchange","calendar_season"])
    summary=stats(z,["spatial","exchange","calendar_season"],["combo_diversity"]).sort_values(["spatial","exchange","calendar_season"])
    close(summary.combo_diversity_mean,prior.combo_diversity_mean,"Combo interaction means differ from original summary")
    close(summary.combo_diversity_std,prior.combo_diversity_std,"Combo interaction SD differ from original summary")
    return z,c

def plot_modes(ax,summary,s,m,modes):
    offsets=np.linspace(-.14,.14,len(modes))
    for e,shift in zip(modes,offsets):
        q=summary[(summary.spatial==s)&(summary.exchange==e)].set_index("calendar_season").reindex(CAL)
        require(len(q)==4 and q[m+"_n"].ge(5).all(),f"Insufficient support: {s}/{e}/{m}")
        ax.errorbar(np.arange(4)+shift,q[m+"_mean"],yerr=q[m+"_std"],
                    color=MCOLOR[e],marker=MARKER[e],mfc="white" if e=="fixed_50_25" else MCOLOR[e],
                    ls="-",lw=1.3,ms=4.8,elinewidth=1.05,capsize=2.5)
    cal_axis(ax)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))

def diversity(read,out,tables):
    d=read("diversity_exchange_by_season_interaction_by_seed",["spatial","exchange","seed","calendar_season","genetic_diversity_behavior"])
    d=d[d.exchange.isin(MATCHED)]
    keys=["spatial","exchange","seed","calendar_season"]
    expected=[(s,e,i,ca) for s in SPATIAL for e in MATCHED for i in SEEDS for ca in CAL]
    check_keys(d,keys,expected,"locus diversity interaction")
    z,c=checked_combo_interaction(read)
    w=d.merge(z,on=keys,validate="one_to_one")
    w["combo_diversity_pp"]=w.combo_diversity*100
    sm=stats(w,["spatial","exchange","calendar_season"],["genetic_diversity_behavior","combo_diversity_pp"])
    save_csv(w,tables,"seasonal_diversity_interaction_by_seed")
    save_csv(sm,tables,"seasonal_diversity_interaction_summary")
    # Preserve the absolute contrasts for discussion: enabled minus its matched disabled condition.
    l=read("diversity_exchange_minus_disabled_by_seed",KEY+["calendar_season","genetic_diversity_behavior"])
    l=l[l.exchange.isin(MATCHED)]
    lc=l.merge(c,on=KEY+["calendar_season"],validate="one_to_one")
    save_csv(stats(lc,["spatial","season","exchange","calendar_season"],["genetic_diversity_behavior","combo_diversity"]),
             tables,"seasonal_diversity_absolute_contrasts")
    # Equal weights for the four calendar season means within seed; not an annual time-weighted value.
    four=lc.groupby(KEY)[["genetic_diversity_behavior","combo_diversity"]].mean().reset_index()
    save_csv(stats(four,["spatial","season","exchange"],["genetic_diversity_behavior","combo_diversity"]),
             tables,"seasonal_diversity_four_season_mean_contrasts")
    fig,axes=plt.subplots(2,2,figsize=(9.3,6.15),sharey="row")
    for i,(m,label,title) in enumerate([("genetic_diversity_behavior","Interaction (diversity)","behavior loci"),
                                        ("combo_diversity_pp","Interaction (pp)","birth trait combinations")]):
        for j,s in enumerate(SPATIAL):
            ax=axes[i,j]
            plot_modes(ax,sm,s,m,MATCHED)
            panel(ax,"abcd"[i*2+j],SP_LABEL[s]+" - "+title)
            ax.set_ylabel(label if j==0 else "")
            if i==0:ax.set_xlabel("")
    fig.legend(handles=mode_handles(MATCHED),loc="lower center",bbox_to_anchor=(.5,.005),ncol=3,frameon=False)
    fig.subplots_adjust(left=.11,right=.98,top=.957,bottom=.14,wspace=.15,hspace=.32)
    finish(fig,out,"seasonal_diversity_interactions")

def exchange_birth(read,out,tables):
    source=read("birth_effective_differences_by_seed")
    b=source[(source.comparison=="no_exchange")&source.horizon_steps.isin([200,400])].copy()
    keys=["spatial","season","exchange","seed","calendar_season","horizon_steps"]
    check_keys(b,keys,[(s,t,e,i,ca,h) for s in SPATIAL for t in TIME for e in ENABLED for i in SEEDS for ca in CAL for h in (200,400)],"birth group difference")
    require(b.n_observed_effective.ge(30).all() and b.n_observed_comparison.ge(30).all(),"Insufficient birth count")
    b["survival_pp"]=b.survival_rate*100
    bs=stats(b,["spatial","season","exchange","calendar_season","horizon_steps"],["survival_pp","mean_offspring"])
    save_csv(bs,tables,"seasonal_birth_exchange_group_differences_summary")
    k=[i for i in keys if i!="season"]
    w=b[b.season=="seasonal"].merge(b[b.season=="constant"],on=k,suffixes=("_s","_c"),validate="one_to_one")
    for m in ["survival_pp","mean_offspring"]:w[m]=w[m+"_s"]-w[m+"_c"]
    z=w[k+["survival_pp","mean_offspring"]]
    prior=read("birth_effective_differences_season_interaction_by_seed")
    prior=prior[prior.comparison=="no_exchange"].sort_values(k)
    q=z.sort_values(k); close(q.survival_pp,prior.survival_rate*100,"Birth survival interaction mismatch")
    close(q.mean_offspring,prior.mean_offspring,"Birth offspring interaction mismatch")
    sm=stats(z,["spatial","exchange","calendar_season","horizon_steps"],["survival_pp","mean_offspring"])
    save_csv(z,tables,"seasonal_birth_exchange_interaction_by_seed")
    save_csv(sm,tables,"seasonal_birth_exchange_interaction_summary")
    fig,axes=plt.subplots(2,2,figsize=(9.3,6.2),sharey="row")
    for i,(h,m,title,label) in enumerate([(200,"survival_pp","H200 survival","Interaction (pp)"),(400,"mean_offspring","H400 offspring","Interaction (offspring)")]):
        for j,s in enumerate(SPATIAL):
            ax=axes[i,j];ax.birth_axis=True
            plot_modes(ax,sm[sm.horizon_steps==h],s,m,ENABLED)
            panel(ax,"abcd"[i*2+j],SP_LABEL[s]+" - "+title)
            ax.set_ylabel(label if j==0 else "")
            if i==0:ax.set_xlabel("")
    fig.legend(handles=mode_handles(ENABLED),loc="lower center",bbox_to_anchor=(.5,.005),ncol=4,frameon=False)
    fig.subplots_adjust(left=.11,right=.98,top=.956,bottom=.14,wspace=.15,hspace=.32)
    finish(fig,out,"seasonal_birth_exchange_interactions")

NOTES = """季節変動に関する追加分析：修論掲載候補図

本文の推奨図（2枚）
1. seasonal_exploration_and_outcomes (6.5節)
   「探索傾向の季節内推移と出生時の探索傾向による生存・繁殖成績の差分」
   (a)(b) 最終年の日別平均探索傾向。青はランダム環境、緑は4パッチ環境、破線は一定供給条件、実線は季節変動条件。冬（1～2月、12月）を灰青色、夏（6～8月）を淡黄色で示す。上段2図の縦軸範囲は異なる。(c)(d) 出生後200ステップ時点の生存率の差分（pp）、(e)(f) 出生後400ステップ以内の平均子個体数の差分。差分は探索傾向0.05の出生個体の成績から0の出生個体の成績を引いた値であり、負の値は0.05の群の平均成績が低いことを示す。出生後成績は2～4年目の出生を対象とし、400ステップ追跡可能な共通コホートを使用する。各乱数シード内で遺伝子交換5条件の値を等しい重みで平均し、その10シード間の平均値と標準偏差を表示する（上段は帯、下2段はエラーバー）。四季は暦上の区分であり、冬は各年の1～2月と12月をまとめたものである。

2. seasonal_diversity_interactions (6.6節)
   「季節変動条件と一定供給条件における遺伝子交換に伴う行動形質の多様性の差分比較」
   (a)(b) 行動形質関連遺伝子座の多様性、(c)(d) 出生個体の4つの行動形質の組合せの多様性（pp）。各乱数シード・暦上の季節・空間分布について、遺伝子交換有効条件と交換なし条件の差分を求め、季節変動条件の差分から一定供給条件の差分を引いた値を示す。正の値は交換なし条件に対する差分が季節変動条件でより大きいことを示すが、季節変動条件内で遺伝子交換有効条件の多様性が交換なし条件を上回ること自体を意味するものではない。2～4年目の10シード平均と標準偏差。初期交換形質をランダムに設定した3条件のみを対象とする。進化可能（初期値0）条件は対応する初期値0の交換なし追加対照データが今回の出力に含まれないため対象外。出生形質組合せの多様性は、同一試行・出生年・季節内から異なる出生個体2個体を無作為に抽出したとき、4行動形質の組合せが異なる確率（ゲノム多様性ではない）。年ごとの値を各シード内で等重みで集計。季節間の差分は因果的な効果とはみなさない。

補助図（付録B.3への追加候補・本文重複のため掲載必須ではない）
3. seasonal_behavior_daily_all_traits
   4形質すべての最終年の日別推移。図の視認性を優先して平均線のみを描画、標準偏差およびサンプル数は元集計 daily_overview_equal_exchange_modes.csv を使用する。各パネルの縦軸範囲は異なる。
4. seasonal_exploration_recurrence
   2～5年目の探索傾向について（季節変動条件の夏－冬）－（一定供給条件の夏－冬）を示す。色線は遺伝子交換条件別10シード平均、黒線・エラーバーは各シード内で5交換条件を平均した10シード平均±SD。初期過渡変化が大きい1年目は図では省略、CSVには含む。
5. seasonal_birth_exchange_interactions
   出生群間の成績差（実効交換出生群－交換なし出生群）について季節変動条件から一定供給条件を引いた差分。上段はH200生存率（pp）、下段はH400子個体数。出生年2～4年、追跡可能な共通H400コホート。各条件・季節・シードで各出生群30個体以上。10シードの平均とSD。これは同一試行内部の出生群間比較であり、初期値0条件を含めても異なる初期交換形質の対照比較にはならない。ただし出生群はランダム割付ではないため、遺伝子交換の因果作用とは解釈できない。

※ 日別および形質値別成績の集計は、遺伝子交換条件間で出生個体数が異なる場合でも各交換条件を等重みとする。各シード内で出生個体数を分母とする原集計を利用する。SDは信頼区間ではない。
※ H200とH400の共通コホートは2～4年目の出生について観察打ち切りなし。分析は探索的であり、形質間の相関や複数世代先の成績を統制／追跡したものではない。
※ figures/ にはPNG（300 dpi）とPDF、tables/ には本図の集計元CSVを保存。
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,help="seasonal_traits_analysis folder, data directory, or zip")
    p.add_argument("--output-dir",type=Path,default=ROOT/"results"/"thesis_figures"/"seasonal_followup")
    args=p.parse_args()
    if args.input is None:
        paths=[ROOT/"data"/"thesis_inputs"/(PROJ+".zip"),ROOT/"results"/PROJ,ROOT/(PROJ+".zip"),ROOT/"results"/PROJ/(PROJ+".zip")]
        matches=[v for v in paths if (v.is_file() or (v/"data"/"lineage_validation.csv").is_file())]
        require(matches,"No input found. Specify --input PATH_TO_seasonal_traits_analysis.zip")
        inp=matches[0]
    else:inp=args.input
    require(inp.exists(),f"Missing input: {inp}")
    dest=args.output_dir.resolve()
    if inp.is_dir():
        require(dest!=inp.resolve() and inp.resolve() not in dest.parents and dest not in inp.resolve().parents,
                "Output overlaps input")
    figures=dest/"figures";tables=dest/"tables"
    figures.mkdir(parents=True,exist_ok=True);tables.mkdir(parents=True,exist_ok=True)
    setup()
    with input_reader(inp) as read:
        val=read("lineage_validation")
        check_keys(val,KEY,[(s,t,e,i) for s in SPATIAL for t in TIME for e in MODES for i in SEEDS],"validation")
        require(val.status.eq("OK").all(),"Lineage validation failed")
        print("Validation: 200/200 trials OK",flush=True)
        day=read("daily_overview_equal_exchange_modes",["spatial","season","year","day_of_year"]+
                 [m+"_"+a for m in TRAITS for a in ["mean","std","n"]])
        day=day[day.year==5].copy()
        check_keys(day,["spatial","season","year","day_of_year"],
                   [(s,t,5,d) for s in SPATIAL for t in TIME for d in range(1,366)],"day overview")
        delta,g,summary=read_exploration(read)
        save_csv(day,tables,"seasonal_daily_final_year_mean_sd")
        save_csv(delta,tables,"exploration_value_005_minus_000_by_trial")
        save_csv(g,tables,"exploration_value_005_minus_000_by_seed_mode_mean")
        save_csv(summary,tables,"exploration_value_005_minus_000_summary")
        main_behavior(day,summary,figures); print("Main behavior figure OK",flush=True)
        diversity(read,figures,tables); print("Main diversity figure OK",flush=True)
        all_traits(day,figures); recurrence(read,figures,tables); exchange_birth(read,figures,tables)
        print("Supplementary figures OK",flush=True)
    (dest/"README.txt").write_text(NOTES,encoding="utf-8")
    zpath=dest/"seasonal_thesis_figures.zip"
    with zipfile.ZipFile(zpath.with_suffix(".tmp"),"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        z.write(dest/"README.txt","README.txt")
        for directory in [figures,tables]:
            for f in sorted(directory.glob("*")):
                if f.is_file():z.write(f,directory.name+"/"+f.name)
    zpath.with_suffix(".tmp").replace(zpath)
    print("Completed:",zpath)

if __name__=="__main__":
    main()
