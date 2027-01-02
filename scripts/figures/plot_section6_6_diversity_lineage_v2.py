"""Section 6.6: five candidate figures and reproducible descriptive tables.
Run at repository root: python scripts/figures/plot_section6_6_diversity_lineage_v2.py
Input: section6_6_data.zip. No model changes or reruns. Only named outputs are replaced.
All SDs are sample SDs across trials; pooled environments include exchange settings.
"""
from pathlib import Path
from itertools import product
import argparse, zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[2]
# Use the released data directory when installed. Existing root-level data
# remain usable until the data migration is complete.
DATA_ROOT = ROOT / "data" / "thesis_inputs"
if not DATA_ROOT.is_dir():
    DATA_ROOT = ROOT
MAIN='main_experiment_20'; ZERO='zero_initial_exchange_disabled'
EX=['none','fixed_100_50','fixed_50_25','evolvable_zero','evolvable_random']; ENABLED=EX[1:]
ALL=EX+[ZERO]
SHORT={'none':'None','fixed_100_50':'Fixed high','fixed_50_25':'Fixed mid','evolvable_zero':'Evol. zero','evolvable_random':'Evol. random',ZERO:'None zero'}
ENV=list(product(['random','patch4'],['constant','seasonal'])); EL=['R-C','R-S','P-C','P-S']
K=['spatial','season','exchange','seed']; C=K[:3]; E=K[:2]
COL={'random':'#397DB8','patch4':'#40834E'}; LS={'constant':'--','seasonal':'-'}; MK={'random':'o','patch4':'^'}
EC=['#397DB8','#397DB8','#B6D4B0','#B6D4B0']; HATCH=['//','','//','']
DIV=['genetic_diversity_all','genetic_diversity_behavior','genetic_diversity_exchange']; GEN=['genotype_diversity','unique_genotype_ratio']; LIN=['active_lineage_count','largest_lineage_share']; STATES=DIV+GEN+LIN+['population_size','average_generation','max_generation','std_generation']
FLOW={'births':'birth_count','exchange_events':'gene_exchange_event_count','effective_exchanges':'gene_exchange_effective_count','selected_loci_total':'gene_exchange_selected_loci_count','changed_bits_total':'gene_exchange_changed_bit_count'}
CROSS=['cross_founder_events','cross_founder_effective_exchanges']; EDGE=list(FLOW)[1:]

def require(x,msg):
    if not x: raise ValueError(msg)

def ratio(n,d): return n/d.where(d>0)

def equal(a,b,msg):
    require(a.index.equals(b.index) and np.allclose(a,b,rtol=1e-9,atol=1e-10,equal_nan=True),msg)

def load(path):
    with zipfile.ZipFile(path) as z:
        def read(n,cols=None):
            with z.open('section6_6_'+n+'_by_seed.csv') as f: return pd.read_csv(f,usecols=cols)
        d=read('daily',K+['group','period','year','simulation_day','start_step','end_step','alive_steps','population_end','food_respawn_rate']+STATES+list(FLOW.values()))
        s,w,ed,gf,lf,r=[read(n) for n in ['gene_flow','gene_flow_windows','gene_flow_edges','gene_flow_founders','lineage_founders','within_cross']]
    expected=set(product(['random','patch4'],['constant','seasonal'],ALL,range(10)))
    require(set(d.groupby(K).size().index)==expected and d.groupby(K).size().eq(1825).all(),'Missing daily trial/day')
    require(not d.duplicated(K+['period']).any() and d.period.between(0,1824).all() and d.alive_steps.eq(10).all(),'Invalid daily rows')
    require(d.start_step.eq(d.period*10).all() and d.end_step.eq(d.start_step+9).all() and d.year.eq(d.period//365+1).all(),'Invalid period bounds')
    require(np.isfinite(d[STATES]).all().all() and np.allclose(d[DIV[0]],(2*d[DIV[1]]+d[DIV[2]])/3),'Invalid diversity states')
    require(d[DIV].ge(0).all().all() and d[DIV].le(.5+1e-10).all().all(),'Diversity outside range')
    require(set(s.set_index(K).index)==expected and not s.duplicated(K).any(),'Invalid full-run summary')
    require(set(w.groupby(K).size().index)==expected and w.groupby(K).size().eq(183).all() and not w.duplicated(K+['window_start']).any(),'Invalid windows')
    require(w.window_start.mod(100).eq(0).all() and w.window_start.between(0,18200).all() and w.window_end.eq(np.minimum(w.window_start+99,18249)).all(),'Invalid window bounds')
    dw=d.assign(window_start=d.start_step//100*100).groupby(K+['window_start'])[list(FLOW.values())].sum().rename(columns={v:k for k,v in FLOW.items()})
    equal(dw,w.set_index(K+['window_start'])[list(FLOW)].sort_index(),'Daily/window totals differ')
    si=s.set_index(K).sort_index(); sw=w.groupby(K)[list(FLOW)+CROSS].sum().rename(columns={'births':'total_births'})
    equal(sw,si[sw.columns],'Window/full-run totals differ')
    require(not ed.duplicated(K+['donor_founder_id','recipient_founder_id']).any() and ed.cross_founder.eq(ed.donor_founder_id.ne(ed.recipient_founder_id)).all(),'Invalid edges')
    ri=r.set_index(K+['cross_founder']).sort_index(); require(len(ri)==480 and ri.index.is_unique and set(ri.index.droplevel(-1))==expected,'Invalid within/cross table')
    equal(ed.groupby(K+['cross_founder'])[EDGE].sum().reindex(ri.index,fill_value=0),ri[EDGE],'Edge/relation totals differ')
    equal(r.groupby(K)[EDGE].sum(),si[EDGE],'Edge/full-run totals differ')
    equal(r[r.cross_founder].set_index(K)[['exchange_events','effective_exchanges']].sort_index().rename(columns=dict(zip(['exchange_events','effective_exchanges'],CROSS))),si[CROSS],'Cross-founder counts differ')
    for f in [gf,lf]: require(set(f.groupby(K).size().index)==expected and f.groupby(K).size().eq(100).all() and not f.duplicated(K+['founder_id']).any(),'Invalid founder rows')
    equal(lf.groupby(K).final_alive_count.sum(),d[d.period.eq(1824)].set_index(K).population_end.sort_index(),'Final population differs')
    equal(gf.groupby(K).lineage_births.sum(),si.total_births,'Founder births differ')
    for col,n,den in [('effective_per_event','effective_exchanges','exchange_events'),('changed_per_selected_locus','changed_bits_total','selected_loci_total'),('changed_per_event','changed_bits_total','exchange_events'),('changed_per_effective','changed_bits_total','effective_exchanges')]:
        require(np.allclose(r[col],ratio(r[n],r[den]),equal_nan=True),'Invalid '+col)
    print(f'Validated {len(d):,} daily rows, {len(w):,} windows, {len(ed):,} edges, {len(lf):,} founders.')
    return d,s,w,ed,gf,lf,r

def style():
    plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','Liberation Serif','DejaVu Serif'],'font.size':11,'axes.labelsize':11,'axes.titlesize':11.5,'xtick.labelsize':10,'ytick.labelsize':10,'legend.fontsize':10,'axes.linewidth':.8,'savefig.facecolor':'white'})

def axstyle(ax,title,ylabel,zero=False):
    ax.set_title(title,loc='left',pad=7); ax.set_ylabel(ylabel); ax.grid(axis='y',ls='--',alpha=.28); ax.set_axisbelow(True); ax.spines[['top','right']].set_visible(False)
    if zero: ax.axhline(0,color='#444444',lw=.9)

def env_handles(bars=False):
    if bars: return [Patch(facecolor=c,edgecolor='#333333',hatch=h,label=l) for c,h,l in zip(EC,HATCH,EL)]
    return [Line2D([0],[0],color=COL[s],ls=LS[t],marker=MK[s],markerfacecolor='white' if t=='constant' else COL[s],ms=4,label=l) for (s,t),l in zip(ENV,EL)]

def save(fig,out,name,handles,ncol=4,bottom=.12,top=.95,hspace=.39,wspace=.35,left=.10,right=.98):
    if handles: fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.012),ncol=ncol,frameon=False,columnspacing=1.3,handlelength=2.4)
    fig.subplots_adjust(left=left,right=right,top=top,bottom=bottom,hspace=hspace,wspace=wspace)
    p=out/name; fig.savefig(p,dpi=300,bbox_inches='tight',pad_inches=.12); plt.close(fig); print('Saved',p)

def lines(ax,frame,x,m,band=False,scale=1):
    for i,(s,t) in enumerate(ENV):
        g=frame[(frame.spatial==s)&(frame.season==t)].groupby(x)[m].agg(['mean','std']).sort_index(); xx=g.index.to_numpy(dtype=float); yy=g['mean'].to_numpy()*scale; sd=g['std'].to_numpy()*scale
        if band:
            step=max(1,len(xx)//10)
            ax.plot(xx,yy,color=COL[s],ls=LS[t],lw=1.4,marker=MK[s],markerfacecolor='white' if t=='constant' else COL[s],markevery=(i*step//4,step),ms=3.5); ax.fill_between(xx,yy-sd,yy+sd,color=COL[s],alpha=.10,linewidth=0)
        else: ax.errorbar(xx,yy,yerr=sd,color=COL[s],ls=LS[t],marker=MK[s],markerfacecolor='white' if t=='constant' else COL[s],ms=4,capsize=2,lw=1.35)

def bars(ax,frame,m,exs,scale=1):
    x=np.arange(len(exs)); width=.19
    for i,((s,t),col,hatch) in enumerate(zip(ENV,EC,HATCH)):
        g=frame[(frame.spatial==s)&(frame.season==t)].groupby('exchange')[m].agg(['mean','std']).reindex(exs)
        ax.bar(x+(i-1.5)*width,g['mean']*scale,width,yerr=g['std']*scale,capsize=2,color=col,edgecolor='#333333',hatch=hatch,linewidth=.5,error_kw={'elinewidth':.8})
    ax.set_xticks(x,[SHORT[e] for e in exs],rotation=24,ha='right')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',type=Path,default=DATA_ROOT/'section6_6_data.zip'); p.add_argument('--output-dir',type=Path,default=ROOT/'results'/'thesis_figures'); args=p.parse_args(); out=args.output_dir; out.mkdir(parents=True,exist_ok=True); style()
    d,s,w,ed,gf,lf,r=load(args.input); dm=d[d.group==MAIN]; y=d.groupby(K+['year'])[STATES].mean().reset_index(); ym=y[y.exchange!=ZERO]; last=y[y.year.eq(5)].copy(); lm=last[last.exchange!=ZERO]
    # 1: annual diversity, environment-level (50 runs per environment).
    fig,axs=plt.subplots(2,2,figsize=(9,6.5))
    for i,(ax,m,lab) in enumerate(zip(axs.flat,DIV+['unique_genotype_ratio'],['All loci','Behavior loci','Exchange loci','Unique genotype ratio (%)'])):
        axstyle(ax,f'({chr(97+i)}) {lab}', 'Genetic diversity' if i<3 else 'Genotype ratio (%)'); lines(ax,ym,'year',m,scale=100 if i==3 else 1); ax.set_xticks(range(1,6)); ax.set_xlabel('Year'); ax.set_ylim(0,100 if i==3 else .55)
        if i<3: ax.set_yticks(np.arange(0,.51,.1))
    save(fig,out,'genetic_diversity_5years.png',env_handles())
    # 2: paired differences vs same initialization (zero vs zero disabled).
    pv=last.set_index(K)[DIV+GEN+LIN].unstack('exchange'); dif=[]
    for ex in ENABLED:
        base=ZERO if ex=='evolvable_zero' else 'none'; a=pd.DataFrame({m:pv[m][ex]-pv[m][base] for m in DIV+GEN+LIN}).reset_index(); a['exchange']=ex; dif.append(a)
    dif=pd.concat(dif,ignore_index=True)
    fig,axs=plt.subplots(2,2,figsize=(9.6,7.6))
    for i,(ax,m,lab) in enumerate(zip(axs.flat,DIV+['unique_genotype_ratio'],['All loci','Behavior loci','Exchange loci','Unique genotype ratio'])):
        axstyle(ax,f'({chr(97+i)}) {lab}','Difference (pp)' if i==3 else 'Difference in diversity',True); bars(ax,dif,m,ENABLED,100 if i==3 else 1)
    save(fig,out,'genetic_diversity_paired_controls.png',env_handles(True),bottom=.16,hspace=.58)
    # 3: daily pooled structure and final-year condition-specific structure.
    fig,axs=plt.subplots(2,2,figsize=(10,7.5))
    for i,(m,lab,sc) in enumerate(zip(LIN,['Active founder lineages','Largest lineage share (%)'],[1,100])):
        ax=axs[0,i]; axstyle(ax,f'({chr(97+i)}) {lab}: daily','Lineages' if i==0 else 'Share (%)'); lines(ax,dm,'simulation_day',m,True,sc); ax.set_xlim(1,1825); ax.set_xticks([1,365,730,1095,1460,1825],[0,1,2,3,4,5]); ax.set_xlabel('Elapsed years (daily data)'); ax.set_ylim(bottom=0); ax.set_ylim(top=105 if i==0 else 100)
        ax=axs[1,i]; axstyle(ax,f'({chr(99+i)}) {lab}: final year','Lineages' if i==0 else 'Share (%)'); bars(ax,last,m,ALL,sc); ax.set_ylim(bottom=0)
    # combined legend: line styles and bars use same environment mapping
    line_legend=env_handles(); bar_legend=env_handles(True)
    for h in line_legend: h.set_label(h.get_label()+' (a,b)')
    for h in bar_legend: h.set_label(h.get_label()+' (c,d)')
    save(fig,out,'lineage_structure_5years.png',line_legend+bar_legend,bottom=.20,hspace=.43)
    # 4: 500-step (~50-day) nonoverlapping blocks, last block 250 steps.
    wb=w[w.exchange.isin(ENABLED)].copy(); wb['block']=wb.window_start//500
    counts=['births','effective_exchanges','cross_founder_effective_exchanges']; b=wb.groupby(K+['block'])[counts].sum().reset_index(); b['mid_day']=(b.block*500+np.minimum((b.block+1)*500,18250))/20
    b['cross_birth']=ratio(b.cross_founder_effective_exchanges,b.births); b['cross_effective']=ratio(b.cross_founder_effective_exchanges,b.effective_exchanges)
    print('Undefined block cross/effective:',b.cross_effective.isna().sum(),'of',len(b))
    fig,axs=plt.subplots(4,2,figsize=(9.5,10.3),sharex=True)
    for i,ex in enumerate(ENABLED):
        for j,(m,lab) in enumerate([('cross_birth','Cross-effective / births (%)'),('cross_effective','Cross-effective / effective (%)')]):
            ax=axs[i,j]; axstyle(ax,f'({chr(97+2*i+j)}) {SHORT[ex]}',lab); lines(ax,b[b.exchange==ex],'mid_day',m,True,100); ax.set_xlim(0,1825); ax.set_ylim(0,100);
            if j==0 and ex=='evolvable_zero':
                lim=b[b.exchange.eq(ex)].groupby(E+['block'])[m].agg(['mean','std']); ax.set_ylim(0,max(1,np.ceil(((lim['mean']+lim['std'])*100).max())))
            ax.set_xticks([0,365,730,1095,1460,1825],[0,1,2,3,4,5]);
            if i==3: ax.set_xlabel('Elapsed years')
    save(fig,out,'cross_lineage_exchange_timecourse.png',env_handles(),bottom=.075,hspace=.38,left=.12)
    # 5: within vs cross rates, cross-locus share, exact symmetric decomposition.
    v=r[r.exchange.isin(ENABLED)]; p2=v.pivot(index=K,columns='cross_founder',values=['selected_loci_total','changed_bits_total','changed_per_selected_locus'])
    rel=pd.DataFrame({'w':ratio(p2.selected_loci_total[True],p2.selected_loci_total.sum(axis=1)),'same':p2.changed_per_selected_locus[False],'cross':p2.changed_per_selected_locus[True],'total':ratio(p2.changed_bits_total.sum(axis=1),p2.selected_loci_total.sum(axis=1))})
    A=rel.xs('random',level='spatial'); B=rel.xs('patch4',level='spatial'); avgw=(A.w+B.w)/2
    dec=pd.DataFrame({'gap':A.total-B.total,'composition':(A.w-B.w)*(A.cross-A.same+B.cross-B.same)/2,'within_type_rate':(1-avgw)*(A.same-B.same)+avgw*(A.cross-B.cross)}).reset_index()
    require(np.allclose(dec.gap,dec.composition+dec.within_type_rate),'Decomposition mismatch')
    print('Cross > same change per locus:',(rel.cross>rel.same).sum(),'/',len(rel)); print('Random > patch total:',(dec.gap>0).sum(),'/',len(dec)); print('Positive decomposition components:',(dec[['composition','within_type_rate']]>0).sum().to_dict())
    fig,axs=plt.subplots(2,2,figsize=(11,8.0))
    for i,t in enumerate(['constant','seasonal']):
        ax=axs[0,i]; axstyle(ax,f'({chr(97+i)}) {t.capitalize()}: change per selected locus','Changed / selected (%)'); x=np.arange(8); width=.34
        for j,(typ,offset) in enumerate([(False,-width/2),(True,width/2)]):
            g=v[(v.season==t)&(v.cross_founder==typ)].groupby(['exchange','spatial']).changed_per_selected_locus.agg(['mean','std']).reindex(list(product(ENABLED,['random','patch4'])))
            ax.bar(x+offset,g['mean']*100,width,yerr=g['std']*100,color=[EC[0],EC[2]]*4,edgecolor='#333333',hatch='//' if not typ else '',linewidth=.55,capsize=2,error_kw={'elinewidth':.8})
        ax.set_xticks(x,[f'{label}\n{l}' for label in ['High','Mid','Evol. 0','Evol. R'] for l in ['R','P']],rotation=0,ha='center',fontsize=9); ax.set_ylim(0,50)
    ax=axs[1,0]; axstyle(ax,'(c) Cross-lineage share of selected loci','Cross selected / all selected (%)'); bars(ax,rel.reset_index(),'w',ENABLED,100); ax.set_ylim(0,100)
    ax=axs[1,1]; axstyle(ax,'(d) Decomposition of random minus 4-patch','Difference (pp)',True); x=np.arange(8); width=.25; g=dec.groupby(['exchange','season'])[['gap','composition','within_type_rate']].agg(['mean','std']).reindex(list(product(ENABLED,['constant','seasonal'])))
    colors=['#555555','#E5C991','#A68CB9']
    for i,(m,c) in enumerate(zip(['gap','composition','within_type_rate'],colors)):
        ax.bar(x+(i-1)*width,g[(m,'mean')]*100,width,yerr=g[(m,'std')]*100,color=c,edgecolor='#444444',linewidth=.5,capsize=2,error_kw={'elinewidth':.8})
    ax.set_xticks(x,[f'{label}\n{l}' for label in ['High','Mid','Evol. 0','Evol. R'] for l in ['C','S']],rotation=0,ha='center',fontsize=9)
    handles=[Patch(facecolor=c,edgecolor='#333333',hatch=h,label=l+' (c)') for c,h,l in zip(EC,HATCH,EL)]+[Patch(facecolor='white',edgecolor='#444444',hatch='//',label='Same founder (a,b)'),Patch(facecolor='#777777',label='Different founders (a,b)')]+[Patch(facecolor=c,edgecolor='#444444',linewidth=.5,label=l) for c,l in zip(colors,['Total gap','Composition','Within-type rate'])]
    save(fig,out,'within_cross_lineage_genetic_change.png',handles,ncol=3,bottom=.19,hspace=.50,left=.09)
    # Supporting CSVs for table construction: sample SD, n and mean, no rounding.
    # Exact final-year flow: year 5 starts at 14600, a 100-step boundary.
    fy=w[w.window_start.ge(14600)].groupby(K)[counts].sum(); fy['cross_per_birth']=ratio(fy.cross_founder_effective_exchanges,fy.births); fy['cross_per_effective']=ratio(fy.cross_founder_effective_exchanges,fy.effective_exchanges)
    ss=s.set_index(K); ff=pd.DataFrame({'full_cross_per_birth':ratio(ss.cross_founder_effective_exchanges,ss.total_births),'full_cross_per_effective':ratio(ss.cross_founder_effective_exchanges,ss.effective_exchanges),'final_cross_per_birth':fy.cross_per_birth,'final_cross_per_effective':fy.cross_per_effective}).join(rel)
    founders=lf.assign(final_survivor=lf.final_alive_count.gt(0),extinct_by_1000=lf.extinction_step.le(1000),extinct_before_3650=lf.extinction_step.lt(3650)).groupby(K)[['final_survivor','extinct_by_1000','extinct_before_3650']].sum()
    def table(frame,group,metrics,name):
        t=frame.groupby(group)[metrics].agg(['mean','std','count']); t.columns=['_'.join(c) for c in t.columns]; t.reset_index().to_csv(out/name,index=False,encoding='utf-8-sig')
    table(lm,E,STATES,'section6_6_table1_environment.csv')
    table(last.set_index(K).join(founders).reset_index(),C,DIV+GEN+LIN+['final_survivor','extinct_by_1000','extinct_before_3650'],'section6_6_table2_conditions.csv')
    table(ff.reset_index()[lambda x:x.exchange.isin(ENABLED)],C,list(ff.columns),'section6_6_table3_gene_flow.csv')
    table(dec,['exchange','season'],['gap','composition','within_type_rate'],'section6_6_decomposition.csv')
    table(dif,C,DIV+GEN+LIN,'section6_6_paired_controls.csv')
    print('Done. Five figures and five supporting CSVs written to',out)

if __name__=='__main__': main()
