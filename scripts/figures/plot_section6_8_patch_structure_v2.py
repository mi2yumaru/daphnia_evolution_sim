"""Section 6.8: read existing exports only, validate, aggregate per seed, plot.
Run from repository root. Requires numpy, pandas, matplotlib.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
import argparse, zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

K=['spatial','season','exchange','seed']; G=K[:3]
SP=['random','patch4','patch16']; SE=['constant','seasonal']
EX=['none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random']; EN=EX[1:]
COL=dict(zip(SP,['#397DB8','#40834E','#805D9F'])); LAB=dict(zip(SP,['Random','4P','16P']))
# Color-independent spatial coding; season is encoded by line and fill.
SP_MARKER=dict(zip(SP,['o','^','D']))
XL=['High','Mid','Evol. 0','Evol. R']; COUNTS=['birth_count','death_count','gene_exchange_eligible_count','gene_exchange_event_count','gene_exchange_effective_count','gene_exchange_selected_loci_count','gene_exchange_changed_bit_count']
STATE=['population_size','food_count','average_gene_exchange_probability','average_gene_exchange_fraction','std_gene_exchange_probability','std_gene_exchange_fraction','genetic_diversity_all','genetic_diversity_behavior','genetic_diversity_exchange','unique_genotype_ratio','genotype_diversity','active_lineage_count','largest_lineage_share','average_generation','std_generation','max_generation']
BEH=['move_rate','total_eat_rate','average_energy','average_exploration_tendency','average_reproduction_timing','mean_consumers_per_shared_food_when_shared','shared_food_consumer_ratio']

def require(ok,msg):
    if not bool(ok): raise ValueError(msg)
def ratio(a,b): return a/b.where(b!=0)
def readzip(root,v,name,**kw):
    with zipfile.ZipFile(root/f'section6_{v}_data.zip') as z:
        with z.open(f'section6_{v}_{name}.csv') as f:return pd.read_csv(f,**kw)
def both(root,name):
    return pd.concat([readzip(root,6,name).query('group == "main_experiment_20"'),readzip(root,8,name)],ignore_index=True)
def equal(a,b,msg):
    require(np.allclose(a,b,rtol=1e-8,atol=1e-8,equal_nan=True),msg)
def summary(df,keys,metrics):
    out=df.groupby(keys,observed=True)[metrics].agg(['mean','std','count']);out.columns=[f'{m}_{s}' for m,s in out.columns];return out.reset_index()
def ratios(d):
    for name,n,den in [('eligible','gene_exchange_eligible_count','birth_count'),('event','gene_exchange_event_count','birth_count'),('effective','gene_exchange_effective_count','birth_count'),('changed_fraction','gene_exchange_changed_bit_count','gene_exchange_selected_loci_count'),('changed_per_birth','gene_exchange_changed_bit_count','birth_count')]:d[name]=ratio(d[n],d[den])
    return d

def load(root):
    d=both(root,'daily_by_seed'); keep=K+['period','alive_steps','population_end','period_steps','food_respawn_rate']+STATE+COUNTS
    # Use Section 6.5's matching daily data for behavior metrics not exported in 6.6.
    main=pd.read_csv(root/'section6_5_daily_by_seed.csv.gz',usecols=K+['period']+BEH)
    d0=d.loc[d.spatial!='patch16',keep].merge(main,on=K+['period'],validate='one_to_one');d1=d.loc[d.spatial=='patch16',keep+BEH];d=pd.concat([d0,d1],ignore_index=True).sort_values(K+['period']);
    require(len(d)==547500 and not d.duplicated(K+['period']).any(),'daily row/duplicate mismatch');require(d.groupby(K).period.agg(list).map(lambda a:a==list(range(1825))).all(),'daily coverage mismatch');require(d.alive_steps.eq(10).all() and d.period_steps.eq(10).all(),'incomplete/extinct days');
    require(d[[c for c in STATE+COUNTS+BEH if c!='mean_consumers_per_shared_food_when_shared']].notna().all().all(),'missing core daily values');equal(d.genetic_diversity_all,(2*d.genetic_diversity_behavior+d.genetic_diversity_exchange)/3,'diversity weighting');require(((d.gene_exchange_effective_count<=d.gene_exchange_event_count)&(d.gene_exchange_event_count<=d.gene_exchange_eligible_count)&(d.gene_exchange_eligible_count<=d.birth_count)&(d.gene_exchange_changed_bit_count<=d.gene_exchange_selected_loci_count)).all(),'count ordering');
    d['year']=d.period//365+1
    require(np.allclose(d.groupby(K+['year']).food_respawn_rate.mean(),.02,atol=1e-9),'annual supply rate')
    annual=d.groupby(K+['year'])[STATE+BEH].mean().join(d.groupby(K+['year'])[COUNTS].sum()).reset_index();annual=ratios(annual)
    y=readzip(root,8,'yearly_by_seed');y['year']=y.period+1; cols=STATE+COUNTS+[c for c in BEH if c not in ('mean_consumers_per_shared_food_when_shared','shared_food_consumer_ratio')]
    chk=annual.query('spatial=="patch16"').merge(y,on=K+['year'],suffixes=('_new','_old'),validate='one_to_one');require(len(chk)==500,'annual rows');
    for c in cols:equal(chk[c+'_new'],chk[c+'_old'],'annual mismatch '+c)
    gf=both(root,'gene_flow_by_seed'); win=both(root,'gene_flow_windows_by_seed'); w=both(root,'within_cross_by_seed'); f=both(root,'lineage_founders_by_seed'); edges=both(root,'gene_flow_edges_by_seed'); founders=both(root,'gene_flow_founders_by_seed'); yw=readzip(root,8,'within_cross_yearly_by_seed'); val=readzip(root,8,'validation');
    require(len(val)==100 and val.status.eq('ok').all(),'16P validation status');require(len(gf)==300 and not gf.duplicated(K).any(),'gene flow runs');require(len(win)==54900 and not win.duplicated(K+['window_start']).any(),'windows');require(win.groupby(K).window_start.agg(list).map(lambda a:sorted(a)==list(range(0,18250,100))).all(),'window coverage');require(len(w)==600 and not w.duplicated(K+['cross_founder']).any(),'within/cross coverage');require(len(f)==30000 and not f.duplicated(K+['founder_id']).any(),'founder coverage');require(len(founders)==30000 and not founders.duplicated(K+['founder_id']).any(),'flow founder coverage');require(len(yw)==1000 and not yw.duplicated(K+['year','cross_founder']).any(),'annual within/cross coverage')
    gg=gf.set_index(K).sort_index(); dg=d.groupby(K)[COUNTS].sum().sort_index(); wg=win.groupby(K).sum(numeric_only=True).sort_index();
    for gc,wc,dc in [('total_births','births','birth_count'),('exchange_events','exchange_events','gene_exchange_event_count'),('effective_exchanges','effective_exchanges','gene_exchange_effective_count'),('selected_loci_total','selected_loci_total','gene_exchange_selected_loci_count'),('changed_bits_total','changed_bits_total','gene_exchange_changed_bit_count')]:
        equal(gg[gc],dg[dc],gc+' daily');equal(gg[gc],wg[wc],gc+' windows')
    for c in ['cross_founder_events','cross_founder_effective_exchanges']:equal(gg[c],wg[c],c+' windows')
    flowcols=['exchange_events','effective_exchanges','selected_loci_total','changed_bits_total']; e=edges.groupby(K+['cross_founder'])[flowcols].sum().reindex(w.set_index(K+['cross_founder']).index,fill_value=0);equal(e,w.set_index(K+['cross_founder'])[flowcols],'edges vs within/cross')
    equal(w.groupby(K)[flowcols].sum().sort_index(),gg[flowcols],'within/cross vs full');equal(yw.groupby(K+['cross_founder'])[flowcols].sum().sort_index(),w.query('spatial=="patch16"').set_index(K+['cross_founder'])[flowcols].sort_index(),'yearly within/cross vs full')
    equal(f.groupby(K).final_alive_count.sum().sort_index(),d.query('period==1824').set_index(K).population_end.sort_index(),'final population');
    last=win.query('window_start>=14600').groupby(K)[['births','effective_exchanges','cross_founder_effective_exchanges']].sum().reset_index();last['cross_last']=ratio(last.cross_founder_effective_exchanges,last.effective_exchanges);last['cross_birth_last']=ratio(last.cross_founder_effective_exchanges,last.births);flow=gf.merge(last[K+['cross_last','cross_birth_last']],on=K,validate='one_to_one');flow=flow[flow.exchange!='none']
    q=w.query('exchange!="none"').pivot(index=K,columns='cross_founder',values=['selected_loci_total','changed_bits_total']);q.columns=[f'{m}_{"c" if c else "s"}' for m,c in q.columns];q['qs']=ratio(q.changed_bits_total_s,q.selected_loci_total_s);q['qc']=ratio(q.changed_bits_total_c,q.selected_loci_total_c);q['w']=ratio(q.selected_loci_total_c,q.selected_loci_total_s+q.selected_loci_total_c);q['Q']=ratio(q.changed_bits_total_c+q.changed_bits_total_s,q.selected_loci_total_c+q.selected_loci_total_s);require(q[['qs','qc','w','Q']].notna().all().all(),'undefined full-period q');equal(q.Q,(1-q.w)*q.qs+q.w*q.qc,'weighted q');q=q.reset_index();a=q.query('spatial=="patch4"').set_index(K[1:]).sort_index();b=q.query('spatial=="patch16"').set_index(K[1:]).sort_index();de=pd.DataFrame({'gap':a.Q-b.Q,'comp':(a.w-b.w)*((a.qc-a.qs)+(b.qc-b.qs))/2,'rate':(1-(a.w+b.w)/2)*(a.qs-b.qs)+(a.w+b.w)/2*(a.qc-b.qc)}).reset_index();equal(de.gap,de.comp+de.rate,'decomposition')
    o=pd.concat([pd.read_csv(root/'section6_5_offspring_by_seed.csv.gz'),readzip(root,8,'offspring_by_seed')],ignore_index=True); ref=readzip(root,8,'offspring_reference_by_seed');full=o.query('spatial=="patch16" and cohort=="full_horizon" and stratum=="all" and horizon_steps==200'); kk=K+['birth_exchange_group'];m=full.merge(ref,on=kk,suffixes=('_new','_old'),validate='one_to_one');require(len(m)==300,'offspring reference size');
    for c in ['n_observed','survival_rate','reproduction_rate','mean_offspring']:equal(m[c+'_new'],m[c+'_old'],'offspring reference '+c)
    common=o.query('cohort=="common_400" and stratum=="all"').copy();require(len(common)==2700 and not common.duplicated(kk+['horizon_steps']).any(),'common cohort rows');require(common.groupby(kk).n_observed.nunique().eq(1).all(),'cohort differs by horizon');require(common.query('horizon_steps==400').n_survived.eq(0).all(),'400 survival');
    metrics=['survival_rate','reproduction_rate','mean_offspring','mean_offspring_among_reproduced'];p=common.query('exchange!="none"').pivot(index=K+['horizon_steps'],columns='birth_exchange_group',values=metrics);diff=pd.DataFrame({c:p[c].effective_exchange-p[c].no_exchange for c in metrics});diff['offspring_vs_no_change']=p.mean_offspring.effective_exchange-p.mean_offspring.exchange_no_change;diff=diff.reset_index();require(len(diff)==720 and diff.notna().all().all(),'offspring difference coverage')
    return d,annual,flow,q,de,diff,yw,common

def style():
    plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','Liberation Serif','DejaVu Serif'],'font.size':11,'axes.titlesize':12,'axes.labelsize':11,'legend.fontsize':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':300,'axes.grid':True,'grid.linestyle':'--','grid.alpha':.25,'axes.axisbelow':True})
def axprep(ax,title,ylabel):ax.set_title(title,loc='left',fontweight='normal');ax.set_ylabel(ylabel)
def handles(points=False):return [Line2D([0],[0],color=COL[s],ls='None' if points else ('--' if t=='constant' else '-'),marker=SP_MARKER[s],markerfacecolor='white' if t=='constant' else COL[s],label=f'{LAB[s]}-{"C" if t=="constant" else "S"}') for s in SP for t in SE]
def save(fig,out,name,legend=True,points=False):
    if legend:fig.legend(handles=handles(points),loc='lower center',ncol=6,frameon=False,bbox_to_anchor=(.5,.01));fig.tight_layout(rect=(0,.055,1,1))
    else:fig.tight_layout()
    fig.savefig(out/name,bbox_inches='tight',dpi=300);plt.close(fig);print(name,flush=True)
def timeplot(ax,df,metric,x='year',scale=1,band=False):
    for s in SP:
        for t in SE:
            g=df[(df.spatial==s)&(df.season==t)].groupby(x)[metric].agg(['mean','std']); xx=g.index.to_numpy(); yy=g['mean'].to_numpy()*scale; sd=g['std'].to_numpy()*scale;ls='--' if t=='constant' else '-';mark=SP_MARKER[s]
            if band:ax.plot(xx,yy,color=COL[s],ls=ls,lw=1.5,marker=mark,mfc='white' if t=='constant' else COL[s],ms=3.5,markevery=(SP.index(s)*2+SE.index(t),max(6,len(xx)//8)));ax.fill_between(xx,yy-sd,yy+sd,color=COL[s],alpha=.09)
            else:ax.errorbar(xx,yy,yerr=sd,color=COL[s],ls=ls,marker=mark,mfc='white' if t=='constant' else COL[s],capsize=2,ms=4,lw=1.3)
    ax.set_xlabel('Elapsed years' if x=='elapsed' else 'Year');
    if x=='year':ax.set_xticks(range(1,6))
    if x=='horizon_steps':ax.set_xlabel('Observation horizon (steps)');ax.set_xticks([100,200,400])
def condplot(ax,df,metric,scale=1):
    width=.115;xx=np.arange(4)
    for i,(s,t) in enumerate((s,t) for s in SP for t in SE):
        g=df[(df.spatial==s)&(df.season==t)].groupby('exchange')[metric].agg(['mean','std']).reindex(EN); ax.errorbar(xx+(i-2.5)*width,g['mean']*scale,yerr=g['std']*scale,fmt=SP_MARKER[s],color=COL[s],mfc='white' if t=='constant' else COL[s],ms=4,capsize=2,lw=1.1)
    ax.set_xticks(xx,XL);ax.set_xlabel('Gene-exchange condition')

def plots(d,a,flow,q,de,diff,out):
    style();last=a.query('year==5');enabled=last.query('exchange!="none"')
    # 30-day non-overlapping bins (last 25 days); ratios formed from counts per seed.
    d['bin']=d.period//30; b=d.groupby(K+['bin'])[['population_size','food_count']].mean().join(d.groupby(K+['bin'])[['birth_count','gene_exchange_eligible_count']].sum()).reset_index();b['eligible']=ratio(b.gene_exchange_eligible_count,b.birth_count);b['elapsed']=(b.bin*30+np.minimum((b.bin+1)*30,1825))/2/365
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.2));
    for ax,(m,ttl,yl,scale) in zip(axs.flat,[('population_size','(a) Population size','Individuals',1),('food_count','(b) Food abundance','Food items',1),('eligible','(c) Exchange eligibility','Eligible births (%)',100)]):axprep(ax,ttl,yl);timeplot(ax,b,m,'elapsed',scale,True)
    axprep(axs[1,1],'(d) Shared food','Consumers per shared food');timeplot(axs[1,1],a,'mean_consumers_per_shared_food_when_shared');save(fig,out,'patch_structure_population_encounter.png')
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.0));
    for ax,(m,ttl,yl,scale) in zip(axs.flat,[('event','(a) Exchange events','Births (%)',100),('effective','(b) Effective exchanges','Births (%)',100),('changed_fraction','(c) Changed loci','Selected loci changed (%)',100),('changed_per_birth','(d) Changes per birth','Changed loci / birth',1)]):axprep(ax,ttl,yl);condplot(ax,enabled,m,scale)
    axs[0,0].set_ylim(0,100);axs[0,1].set_ylim(0,100)
    save(fig,out,'patch_structure_exchange_realization.png',points=True)
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.0));
    for i,e in enumerate(EN[2:]):
        for j,(m,yl) in enumerate([('average_gene_exchange_probability','Exchange probability (%)'),('average_gene_exchange_fraction','Exchange fraction (%)')]):
            ax=axs[i,j];axprep(ax,f'({chr(97+i*2+j)}) '+('Zero initial' if i==0 else 'Random initial')+' - '+('probability' if j==0 else 'fraction'),yl);timeplot(ax,a[a.exchange==e],m,scale=100);ax.set_ylim(bottom=0)
    save(fig,out,'patch_structure_exchange_traits.png')
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.0));
    for ax,(m,ttl,yl,sc) in zip(axs.flat,[('genetic_diversity_all','(a) All loci','Genetic diversity',1),('genetic_diversity_behavior','(b) Behavior loci','Genetic diversity',1),('active_lineage_count','(c) Active lineages','Lineages',1),('largest_lineage_share','(d) Largest lineage','Population share (%)',100)]):axprep(ax,ttl,yl);timeplot(ax,a,m,scale=sc)
    for ax in axs[0]: ax.set_ylim(0,.55)
    axs[1,0].set_ylim(bottom=0); axs[1,1].set_ylim(0,100)
    save(fig,out,'patch_structure_diversity_lineages.png')
    fig,axs=plt.subplots(2,2,figsize=(11.8,7.8));
    for ax,m,t in [(axs[0,0],'cross_founder_share_of_effective','(a) Full five years'),(axs[0,1],'cross_last','(b) Final year')]:axprep(ax,t,'Cross-lineage / effective (%)');condplot(ax,flow,m,100)
    low=min(-5,*(ax.get_ylim()[0] for ax in axs[0]))
    for ax in axs[0]: ax.set_ylim(low,100)
    ax=axs[1,0];axprep(ax,'(c) Changes by lineage type','Selected loci changed (%)');xx=np.arange(6);labels=[]
    for i,(s,t) in enumerate((s,t) for s in SP for t in SE):
        g=q[(q.spatial==s)&(q.season==t)];labels.append(LAB[s]+'-'+t[0].upper());
        for j,m in enumerate(['qs','qc']):ax.bar(i+(j-.5)*.34,g[m].mean()*100,.32,yerr=g[m].std()*100,color=COL[s],edgecolor=COL[s],hatch='///' if j==0 else '',alpha=.65 if j==0 else 1,capsize=2)
    ax.set_xticks(xx,labels);ax.legend(handles=[plt.Rectangle((0,0),1,1,facecolor='white',edgecolor='gray',hatch='///',label='Same'),plt.Rectangle((0,0),1,1,facecolor='gray',label='Cross')],frameon=False,ncol=2,loc='upper left')
    ax=axs[1,1];axprep(ax,'(d) 4P - 16P gap decomposition','Difference (pp)');xx=np.arange(8);g=de.groupby(['exchange','season'])[['gap','comp','rate']].agg(['mean','std']).reindex(pd.MultiIndex.from_product([EN,SE],names=['exchange','season']));
    for i,(m,c,l) in enumerate([('gap','#555555','Total'),('comp','#E5C991','Composition'),('rate','#A68CB9','Within-type rate')]):ax.bar(xx+(i-1)*.25,g[(m,'mean')]*100,.24,yerr=g[(m,'std')]*100,color=c,edgecolor='#444444',linewidth=.5,capsize=2,label=l)
    ax.axhline(0,color='k',lw=.7);ax.set_xticks(xx,[f'{l}\n{t[0].upper()}' for l in XL for t in SE],fontsize=9);ax.legend(frameon=False,fontsize=9,ncol=2)
    save(fig,out,'patch_structure_gene_flow_decomposition.png',points=True)
    fig,axs=plt.subplots(2,2,figsize=(10.8,7.3));
    for ax,(m,ttl,yl,sc) in zip(axs.flat[:3],[('survival_rate','(a) Survival','Difference (pp)',100),('reproduction_rate','(b) Reproduction experience','Difference (pp)',100),('mean_offspring','(c) Mean offspring','Difference (offspring)',1)]):axprep(ax,ttl,yl);timeplot(ax,diff,m,'horizon_steps',sc);ax.axhline(0,color='k',lw=.8)
    axprep(axs[1,1],'(d) Lifetime offspring by condition','Difference (offspring)');condplot(axs[1,1],diff.query('horizon_steps==400'),'mean_offspring');axs[1,1].axhline(0,color='k',lw=.8);save(fig,out,'patch_structure_offspring_outcomes.png')

def main():
    p=argparse.ArgumentParser();p.add_argument('--input-dir',type=Path,default=DATA_ROOT);p.add_argument('--output-dir',type=Path,default=ROOT/'results/thesis_figures');args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=True)
    d,a,f,q,de,diff,yw,common=load(args.input_dir);print('Validated 300 runs and 547,500 daily rows',flush=True)
    last=a.query('year==5'); metrics=STATE+BEH+['eligible','event','effective','changed_fraction','changed_per_birth']
    summary(last,['spatial','season'],STATE+BEH+['eligible']).to_csv(out/'section6_8_table1_environment.csv',index=False)
    summary(last,G,metrics).to_csv(out/'section6_8_conditions.csv',index=False)
    summary(a,G+['year'],metrics).to_csv(out/'section6_8_annual.csv',index=False)
    summary(f,G,['cross_founder_effective_per_birth','cross_founder_share_of_effective','cross_birth_last','cross_last']).to_csv(out/'section6_8_gene_flow.csv',index=False)
    summary(q,G,['qs','qc','w','Q']).to_csv(out/'section6_8_lineage_changes.csv',index=False)
    summary(de,['exchange','season'],['gap','comp','rate']).to_csv(out/'section6_8_table2_decomposition.csv',index=False)
    summary(diff,G+['horizon_steps'],['survival_rate','reproduction_rate','mean_offspring','mean_offspring_among_reproduced','offspring_vs_no_change']).to_csv(out/'section6_8_table3_offspring.csv',index=False)
    summary(yw,['season','exchange','year','cross_founder'],['changed_per_selected_locus','effective_per_event']).to_csv(out/'section6_8_16p_yearly_lineage.csv',index=False)
    a4=last.query('spatial=="patch4"').set_index(K[1:]).sort_index();a16=last.query('spatial=="patch16"').set_index(K[1:]).sort_index();paired=(a16[metrics]-a4[metrics]).reset_index();paired.to_csv(out/'section6_8_paired_by_seed.csv',index=False);summary(paired,['season','exchange'],metrics).to_csv(out/'section6_8_paired_summary.csv',index=False)
    plots(d,a,f,q,de,diff,out)
    print('Done. All outputs have patch_structure_ or section6_8_ prefixes.',flush=True)
if __name__=='__main__':main()
