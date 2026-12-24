import itertools,sys,time,csv,numpy as np,pandas as pd,warnings
from pathlib import Path
warnings.filterwarnings('ignore')
H=Path(__file__).resolve().parent;R=H.parents[3];O=R/'data/h2';CAP=2.1e6
b=np.load(O/'base.npz');E=b['E'];per=b['per'];canbuy=b['canbuy'];med=b['med'];beta=np.clip(b['beta'],0,2.5);vol=np.nan_to_num(b['vol'],nan=.03)
dates=pd.DatetimeIndex(b['dates']);ex=pd.DatetimeIndex(b['exdates']);W,S=E.shape;ww,ss=np.nonzero(E)
G=pd.read_pickle(O/'regime.pkl');fo=np.load(O/'fo.npz');fret=fo['fret'];nret=fo['nret'];flot=fo['flot']
isf=np.nan_to_num(pd.read_pickle(O/'F_fo.pkl')['isfno'])>0
tags=sorted(f.stem for f in (O/'pred').glob('*.npy'))
def dense(t):
    a=np.full((W,S),np.nan,'float32');a[ww,ss]=np.load(O/'pred'/f'{t}.npy');return a
def xrank(a):
    return pd.DataFrame(a).rank(axis=1,pct=True).values.astype('float32')
# ensemble of all full-feature models
acc=0;n=0
for t in tags:
    if t.split('-')[0] in('ridge','enet','lgb','rank','mlp','icw','eqw'): acc=acc+np.nan_to_num(xrank(dense(t)),nan=.5);n+=1
for name,hs in (('ens-0-all',None),):
    a=np.full((W,S),np.nan,'float32');ok=~np.isnan(dense('lgb-5-raw'));a[ok]=(acc/n)[ok];np.save(O/'pred'/f'{name}.npy',a[ww,ss])
tags=sorted(f.stem for f in (O/'pred').glob('*.npy'))
SEL=(ex>='2011-01-01')&(ex<'2023-07-01');TST=(ex>='2023-07-01')&(np.arange(W)<W-1)
USE=SEL|TST
# costs per side by liquidity tier
slip=np.select([med>1e9,med>2.5e8,med>5e7],[5e-4,1e-3,2e-3],35e-4).astype('float32')
cbuy=.001+.00015+.000036+slip;csell=.001+.000036+slip
large=np.zeros((W,S),bool)
for w in range(W):
    i=np.nonzero(E[w])[0];large[w,i[np.argsort(-med[w,i])[:100]]]=True
UNI={'all':E,'large':E&large,'midsmall':E&~large,'fno':E&isf}
Ns=(10,20,50);BANDS=(1,2,4);FREQ=(1,2,4,13);WT=('eq','iv');UK=list(UNI)
def orders(sc,u):
    m=UNI[u]&~np.isnan(sc);out=[]
    for w in range(W):
        i=np.nonzero(m[w])[0];out.append(i[np.argsort(-sc[w,i],kind='stable')])
    return out
def longbt(od,N,band,freq,wt):
    g=np.zeros(W);c=np.zeros(W);x=np.zeros(W);bt=np.zeros(W);sold=lt=0.0
    wv=np.zeros(S);age=np.zeros(S);held=np.zeros(0,int);rank=np.full(S,10**6);dp=15.93/(CAP/N);first=np.argmax(SEL)
    for w in range(first,W-1):
        if (w-first)%freq==0 and len(od[w]):
            o=od[w];rank[:]=10**6;rank[o]=np.arange(len(o))
            keep=held[rank[held]<N*band];keep=keep[np.argsort(rank[keep])][:N]
            need=N-len(keep);cand=o[:N+len(keep)+40];cand=cand[(wv[cand]==0)&canbuy[w,cand]][:need]
            new=np.zeros(S);new[keep]=np.minimum(wv[keep],2.0/N)
            free=max(0,1-new[keep].sum())
            if len(cand):
                p=np.ones(len(cand)) if wt=='eq' else 1/np.maximum(vol[w,cand],.01)
                new[cand]=np.minimum(free*p/p.sum(),1.5/N if wt=='iv' else 1.0/N)
            idx=np.union1d(held,cand);d=new[idx]-wv[idx];se=d<-.002
            c[w]=(np.maximum(d,0)*cbuy[w,idx]).sum()+(np.maximum(-d,0)*csell[w,idx]).sum()+dp*se.sum()
            sv=np.maximum(-d,0);sold+=sv.sum();lt+=sv[age[idx]>52].sum()
            wv[idx]=new[idx];age[cand]=0;held=idx[new[idx]>0]
        r=per[w,held];gg=(wv[held]*r).sum();g[w]=gg;x[w]=wv[held].sum();bt[w]=(wv[held]*beta[w,held]).sum()
        wv[held]*=(1+r)/(1+gg);age[held]+=1
    return g,c,x,bt,lt/max(sold,1e-9)
def lsbt(od,n,gross,freq,band):
    g=np.zeros(W);c=np.zeros(W);x=np.zeros(W);bt=np.zeros(W);wv=np.zeros(S);first=np.argmax(SEL);tgt=gross/(2*n)
    lw=np.where(np.isfinite(flot),flot/CAP,np.inf);lots=np.maximum(np.round(tgt/np.where(lw>0,lw,np.inf)),0)
    pos=np.where((lw<=1.5*tgt),np.maximum(lots,1)*np.nan_to_num(lw,posinf=0),0)
    for w in range(first,W-1):
        if (w-first)%freq==0:
            o=od[w];o=o[(pos[o]>0)&np.isfinite(fret[w,o])]
            new=np.zeros(S)
            if len(o)>=4*n:
                for side,lst in ((1,o),(-1,o[::-1])):
                    rk={s:i for i,s in enumerate(lst[:n*band])}
                    keep=[s for s in lst[:n*band] if wv[s]*side>0][:n]
                    keep+=[s for s in lst if s not in keep and wv[s]*side<=0][:n-len(keep)]
                    for s in keep:new[s]=side*pos[s]
            d=new-wv;nz=d!=0
            c[w]=np.maximum(d,0).sum()*3.4e-4+np.maximum(-d,0).sum()*8.2e-4+nz.sum()*23.6/CAP;wv=new
        h=np.nonzero(wv)[0];r=np.nan_to_num(fret[w,h]);g[w]=(wv[h]*r).sum();x[w]=np.abs(wv[h]).sum();bt[w]=(wv[h]*beta[w,h]).sum()
        c[w]+=x[w]*11.6e-4/4.33
    return g,c,x,bt,0.0
# gold, benchmarks, regimes
gd=pd.concat([pd.read_parquet(f,columns=['date','symbol','open']) for f in sorted((R/'data/nse_full').glob('cm_*.parquet'))]) if not (O/'gold.pkl').exists() else None
if gd is not None:
    gd[gd.symbol.astype(str).str.strip()=='GOLDBEES'].drop_duplicates('date').set_index('date').open.to_pickle(O/'gold.pkl')
gp=pd.read_pickle(O/'gold.pkl').sort_index().reindex(ex,method='ffill').values
gold=np.zeros(W);gold[:-1]=gp[1:]/gp[:-1]-1;gold=np.nan_to_num(gold);gold[np.abs(gold)>.2]=0
def fwdr(v):
    o=np.zeros(W);o[:-1]=v[1:]/v[:-1]-1;return o
nifty=np.nan_to_num(fwdr(G.nifty_ex.values));nifty=np.where(G.nifty_ex.isna().values,nret,nifty)
n500=fwdr(G.n500_ex.values)
ew=np.array([per[w][E[w]&canbuy[w]].mean() if (E[w]&canbuy[w]).any() else 0 for w in range(W)])
off={'none':np.zeros(W,bool),'ma200':G.mkt_ma.values<0,'breadth':G.breadth.values<.4,'vix':np.nan_to_num(G.vix.values)>22,'mom63':G.mkt63.values<0,'gold_ma':G.mkt_ma.values<0}
REG=list(off);VT=(0,1);HG=(0,1);LN=65*float(G.nifty_ex.dropna().iloc[-1])/CAP
fy=(ex.year-(ex.month<4)).values;cash=.065/52
def overlay(gm,cm,xm,bm,ltm):
    """gm..: [n,W] base books -> dict (reg,vt,hg)->(stock,fut,int,cost,expo,netbeta)"""
    out={}
    pre=gm-cm
    cs=np.cumsum(np.c_[np.zeros(len(gm)),pre],1);cs2=np.cumsum(np.c_[np.zeros(len(gm)),pre**2],1)
    sd=np.zeros_like(gm)
    mu=(cs[:,13:-1]-cs[:,:-14])/13;sd[:,13:]=np.sqrt(np.maximum((cs2[:,13:-1]-cs2[:,:-14])/13-mu**2,0))*np.sqrt(52)
    vts=np.where(sd>0,np.minimum(1,.15/np.maximum(sd,1e-6)),1)
    for reg,vt,hg in itertools.product(REG,VT,HG):
        k=np.where(off[reg],0.,1.)*(vts if vt else np.ones_like(gm))
        h=np.zeros_like(gm)
        if hg: h=np.round(bm*k/LN)*LN
        k=k/(1+.12*h/np.maximum(xm*k,1e-9)*(h>0)*(xm*k>0))
        dk=np.abs(np.diff(k,axis=1,prepend=k[:,:1]))*xm
        cost=cm*k+dk*.0035+h*11.6e-4/4.33+np.abs(np.diff(h,axis=1,prepend=h[:,:1]))*6e-4
        stock=gm*k-cm*k-dk*.0035; fut=-h*nret-(cost-cm*k-dk*.0035)
        idle=np.maximum(1-xm*k-.12*h,0); itr=idle*cash
        if reg=='gold_ma': g_=off[reg]&True; stock=stock+np.where(g_,gold*xm-.0006,0)*1.0; itr=np.where(g_,0,itr)
        out[reg,vt,hg]=(stock,fut,itr,cost,xm*k,bm*k-h)
    return out
def stats(stock,fut,itr,lt,mask):
    tot=(stock+fut+itr)[:,mask];f=fy[mask];n=tot.shape[1];yrs=n/52
    sh=tot.mean(1)/(tot.std(1)+1e-12)*np.sqrt(52);t=sh*np.sqrt(yrs)
    cf=np.zeros(len(tot));cfb=cf.copy();tax=cf.copy();rate=.208*(1-lt)+.13*lt
    for y in np.unique(f):
        m=mask&(fy==y);s=stock[:,m].sum(1);bz=(fut+itr)[:,m].sum(1)
        bz=bz+cfb;use=np.minimum(np.maximum(-bz,0),np.maximum(s,0));s=s-use;bz=bz+use     # business loss offsets capital gain
        s=s+cf;cf=np.minimum(s,0);cfb=np.minimum(bz,0);tax+=np.maximum(s,0)*rate+np.maximum(bz,0)*.312
    pre=tot.sum(1)*CAP/yrs
    cum=np.cumsum(tot,1);dd=(cum-np.maximum.accumulate(np.maximum(cum,0),1)).min(1)
    return dict(sh=sh,t=t,pre=pre,post=pre-tax*CAP/yrs,dd=dd)
def run():
    """every score x every construction x every overlay"""
    f=O/'grid.pkl'
    if f.exists(): return pd.read_pickle(f)
    rows=[];t0=time.time()
    for ti,tag in enumerate(tags):
        sc=dense(tag);cfg=[];books=[]
        uni=['fno'] if tag.startswith('abl_fo') else UK
        for u in uni:
            od=orders(sc,u)
            for N,band,freq,wt in itertools.product(Ns,BANDS,FREQ,WT):
                cfg.append(('long',u,N,band,freq,wt));books.append(longbt(od,N,band,freq,wt))
        od=orders(sc,'fno')
        for n,gr,freq,band in itertools.product((3,5,8),(1,2,3),(1,2,4),(1,2)):
            cfg.append(('ls','fno',n,band,freq,f'g{gr}'));books.append(lsbt(od,n,gr,freq,band))
        M=[np.array([bk[i] for bk in books]) for i in range(5)];nl=sum(c[0]=='long' for c in cfg)
        for part,sl in (('long',slice(0,nl)),('ls',slice(nl,None))):
            ov=overlay(*[m[sl] for m in M]) if part=='long' else {('none',0,0):(M[0][sl]-M[1][sl],np.zeros_like(M[0][sl]),(1-.12*M[2][sl])*cash*0,M[1][sl],M[2][sl],M[3][sl])}
            for key,(st,fu,it,co,xp,nb) in ov.items():
                lt=M[4][sl]
                if part=='ls': st,fu=np.zeros_like(st),st
                a=stats(st,fu,it,lt,SEL);z=stats(st,fu,it,lt,TST);z2=stats(st-co*(part=='long'),fu-co*(part=='ls'),it,lt,TST)
                for j,c in enumerate(cfg[sl]):
                    rows.append((tag,*c,*key,a['sh'][j],a['t'][j],a['post'][j],z['sh'][j],z['t'][j],z['pre'][j],z['post'][j],z2['pre'][j],z['dd'][j],
                        xp[j][TST].mean(),nb[j][TST].mean(),co[j][TST].mean()*1e4))
        print(ti,len(tags),tag,round(time.time()-t0),flush=True)
    d=pd.DataFrame(rows,columns='tag kind uni N band freq wt reg vt hg sh_sel t_sel post_sel sh_tst t_tst pre_tst post_tst x2_tst dd_tst expo netbeta cost_bps'.split())
    for c in ('tag','kind','uni','wt','reg'):d[c]=d[c].astype('category')
    d.to_pickle(f);return d
def nbmed(d):
    """neighbourhood score: median selection Sharpe over one-step neighbours in N, band, freq"""
    out=np.zeros(len(d));d=d.reset_index(drop=True)
    for kind,g in d.groupby('kind',observed=True):
        keys=['tag','uni','wt','reg','vt','hg'];ax={}
        for c in ('N','band','freq'): ax[c]=np.unique(g[c],return_inverse=True)[1]
        gid=g.groupby(keys,observed=True,sort=False).ngroup().values
        A=np.full((gid.max()+1,ax['N'].max()+1,ax['band'].max()+1,ax['freq'].max()+1),np.nan,'float32')
        ix=(gid,ax['N'],ax['band'],ax['freq']);A[ix]=g.sh_sel.values
        st=[A]
        for axis in (1,2,3):
            for s in (1,-1):
                B=np.roll(A,s,axis);sl=[slice(None)]*4;sl[axis]=0 if s==1 else -1;B[tuple(sl)]=np.nan;st.append(B)
        out[g.index.values]=np.nanmedian(np.stack(st),0)[ix]
    return out
def series(row):
    od=orders(dense(row.tag),row.uni)
    if row.kind=='long':
        bk=longbt(od,row.N,row.band,row.freq,row.wt);ov=overlay(*[np.array([bk[i]]) for i in range(5)])[row.reg,row.vt,row.hg]
        st,fu,it=ov[0][0],ov[1][0],ov[2][0]
    else:
        bk=lsbt(od,row.N,int(row.wt[1]),row.freq,row.band);st,fu,it=np.zeros(W),bk[0]-bk[1],np.zeros(W)
    return st+fu+it
def nullp(row,n=200):
    rng=np.random.default_rng(5);val=[]
    sc0=dense(row.tag)
    for i in range(n):
        sc=np.where(np.isnan(sc0),np.nan,rng.random((W,S)).astype('float32'))
        r=row.copy();od=orders(sc,row.uni)
        if row.kind=='long':
            bk=longbt(od,row.N,row.band,row.freq,row.wt);ov=overlay(*[np.array([bk[i]]) for i in range(5)])[row.reg,row.vt,row.hg];tot=ov[0][0]+ov[1][0]+ov[2][0]
        else: bk=lsbt(od,row.N,int(row.wt[1]),row.freq,row.band);tot=bk[0]-bk[1]
        val.append(tot[TST].sum()*CAP/(TST.sum()/52))
    return np.array(val)
def main():
    d=run();d['score']=nbmed(d);p=d.tag.astype(str).str.split('-',expand=True);d['model']=p[0];d['h']=p[1].astype(int);d['tt']=p[2]
    base=(d.reg=='none')&(d.vt==0)&(d.hg==0);lo=base&(d.kind=='long');full=d.model.isin(['ridge','enet','lgb','rank','mlp','eqw','icw'])
    IDEAS={'01':lo&(d.model=='rank'),'02':lo&(d.model=='lgb'),'03':lo&(d.model=='ridge'),'04':lo&(d.model=='enet'),'05':lo&(d.model=='mlp'),
     '06':lo&(d.model=='eqw'),'07':lo&(d.model=='icw'),'08':lo&full&(d.uni=='all')&(d.N==20)&(d.band==1)&(d.freq==d.h.map({1:1,5:1,20:4,60:13}))&(d.wt=='eq'),
     '09':lo&full&(d.uni=='all')&(d.N==20)&(d.band==2)&(d.freq==4)&(d.wt=='eq'),'10':lo&full&(d.uni=='all')&(d.band==1),'11':lo&full&(d.band>1),
     '12':lo&full&d.uni.isin(['large','midsmall']),'13':base&(d.kind=='ls'),'14':(d.kind=='long')&(d.hg==1)&(d.reg=='none')&(d.vt==0),
     '15':(d.kind=='long')&(d.reg!='none')&(d.vt==0)&(d.hg==0),'16':lo&(d.model=='meta_lgb'),'17':(d.kind=='long')&(d.vt==1)&(d.reg=='none')&(d.hg==0),
     '18':base&d.model.str.startswith('abl_fo'),'19':lo&d.model.str.startswith('abl_'),'20':base&(d.model=='ens'),'ALL':d.kind.notna()}
    pd.DataFrame({'ex':ex,'ew':ew,'n500':n500,'nifty':nifty}).to_pickle(O/'bench.pkl')
    yrsT=TST.sum()/52;bm=lambda v:np.nansum(v[TST])*CAP/yrsT
    print('bench test pre-tax Rs/yr: EW',round(bm(ew)),'N500',round(bm(n500)))
    out=[]
    for i,m in IDEAS.items():
        g=d[m];r=g.loc[g.score.idxmax()];tot=series(r);x=tot[TST];expo=r.expo if r.kind=='long' else 0
        exc=x-ew[TST]*min(expo,1) if r.kind=='long' else x
        t_exc=exc.mean()/exc.std()*np.sqrt(len(exc));nl=nullp(r,100);pv=(1+(nl>=r.pre_tst).sum())/101
        yy=pd.Series(x,ex[TST]).groupby(ex[TST].year).sum();conc=yy.max()/max(yy.sum(),1e-9)
        gap=-(r.netbeta*.10+(0 if r.kind=='long' else .03*r.expo))*CAP if r.kind!='long' else -max(r.netbeta,0)*.10*CAP
        ok=r.post_tst>0 and r.x2_tst>0 and pv<.05 and t_exc>1.5
        verdict='pass' if ok and r.t_tst>3 and t_exc>2 and -gap<=.15*CAP and conc<=.5 else 'shelf' if ok else 'fail'
        note=(f"{r.tag} {r.kind} {r.uni} N={r.N} band={r.band} every{r.freq}w {r.wt} reg={r.reg} vt={r.vt} hedge={r.hg}; excess_t={t_exc:.2f} vs EW; "
              f"EWsameExpo_Rs={bm(ew)*min(expo,1):.0f} N500_Rs={bm(n500)*min(expo,1):.0f}; null_p={pv:.3f}; median_variant_post={g.post_tst.median():.0f}; top_year_share={conc:.2f}; expo={r.expo:.2f}")
        out.append(dict(id='H2-'+i,n_variants=len(g),t_train=round(r.t_sel,2),t_test=round(r.t_tst,2),net_bps=round(x.mean()*1e4,1),Rs_per_yr_on_21L_pre_tax=round(r.pre_tst),
            Rs_after_tax=round(r.post_tst),x2cost_Rs=round(r.x2_tst),maxDD=round(r.dd_tst,3),gap_loss=round(gap),corr_with_NIFTY=round(float(np.corrcoef(x,nifty[TST])[0,1]),2),verdict=verdict,note=note))
        pd.DataFrame(out).to_csv(H/'results.csv',index=False)
        if verdict!='fail': pd.DataFrame({'date':ex[TST],'pnl_rs':(x*CAP).round()}).to_csv(H/f'daily_H2-{i}.csv',index=False)
        print(i,verdict,round(r.t_sel,2),round(r.t_tst,2),round(r.post_tst),round(r.x2_tst),note,flush=True)
    # signal quality per score
    y=dict(np.load(O/'y.npz'));sm=[]
    for tag in tags:
        sc=dense(tag);h=int(tag.split('-')[1]) or 5;Y=np.full((W,S),np.nan,'float32');Y[ww,ss]=y[str(h)]
        ic=np.full(W,np.nan);sp=ic.copy();cost=ic.copy();prev=[set(),set()]
        for w in np.nonzero(USE)[0]:
            i=np.nonzero(~np.isnan(sc[w])&~np.isnan(Y[w]))[0]
            if len(i)<100:continue
            a=pd.Series(sc[w,i]).rank().values;z=pd.Series(Y[w,i]).rank().values;ic[w]=np.corrcoef(a,z)[0,1]
            o=i[np.argsort(a)];k=len(i)//10;bot,top=o[:k],o[-k:];sp[w]=Y[w,top].mean()-Y[w,bot].mean()
            cost[w]=(cbuy[w,top]+csell[w,top]).mean()+(cbuy[w,bot]+csell[w,bot]).mean()
            if h<=5: pass
            else:  # turnover-scaled: fraction of names replaced over h days
                k_=h//5
                if w>=k_ and not np.isnan(sc[w-k_]).all():
                    j=np.nonzero(~np.isnan(sc[w-k_]))[0];oo=j[np.argsort(sc[w-k_,j])];n_=len(j)//10
                    cost[w]*=1-(len(set(oo[-n_:])&set(top))+len(set(oo[:n_])&set(bot)))/(len(top)+len(bot))
        f=lambda v,m:float(np.nanmean(v[m]));t=lambda v,m:float(np.nanmean(v[m])/np.nanstd(v[m])*np.sqrt((~np.isnan(v[m])).sum()/max(h/5,1)))
        sm.append((tag,f(ic,SEL),t(ic,SEL),f(ic,TST),t(ic,TST),f(sp,SEL)*1e4,f(sp,TST)*1e4,f(sp-cost,SEL)*1e4,f(sp-cost,TST)*1e4))
    pd.DataFrame(sm,columns='tag ic_sel ict_sel ic_tst ict_tst spread_sel_bps spread_tst_bps net_sel_bps net_tst_bps'.split()).round(4).to_csv(H/'signals.csv',index=False)
    print('BTDONE',len(d))
if __name__=='__main__': main()
