import numpy as np,pandas as pd,gc
from pathlib import Path
R=Path(__file__).resolve().parents[4];D=R/'data/nse_full';O=R/'data/h2'
b=np.load(O/'base.npz');syms=b['syms'];dates=pd.DatetimeIndex(b['dates']);ex=pd.DatetimeIndex(b['exdates']);W,S=b['E'].shape
x=pd.concat([pd.read_parquet(f,columns=['symbol','isin','date']) for f in sorted(D.glob('cm_*.parquet'))]).dropna()
x['symbol']=x.symbol.str.strip();last=x.sort_values('date').drop_duplicates('isin',keep='last').set_index('isin').symbol
mp=x.sort_values('date').groupby('symbol').isin.last().map(last).to_dict();del x
sidx={s:i for i,s in enumerate(syms)}
col=lambda s: sidx.get(s,sidx.get(mp.get(s),-1))
f=pd.read_parquet(D/'v5_fut.parquet');print(f.inst.value_counts().to_dict(),f.groupby('date').expiry.nunique().median())
f['s']=f.symbol.map({s:col(s) for s in f.symbol.unique()});f['nif']=(f.symbol=='NIFTY')&(f.inst=='FUTIDX')
allf=f
f=f[(f.inst=='FUTSTK')&(f.s>=0)]
raw=pd.read_pickle(D/'panel.pkl')['raw'].reindex(columns=syms)
oi=f.groupby(['date','s']).oi.sum().unstack().reindex(index=raw.index,columns=range(S))
oi5=(oi/oi.shift(5)-1).reindex(dates).values;oi21=(oi/oi.shift(21)-1).reindex(dates).values
F={k:np.full((W,S),np.nan,'float32') for k in 'basis oi5 oi21 iv ivrv skew pcr isfno'.split()}
F['oi5'][:]=np.clip(oi5,-1,3);F['oi21'][:]=np.clip(oi21,-1,5)
fret=np.full((W,S),np.nan,'float32');nret=np.zeros(W,'float32');flot=np.full(S,np.nan)
byd={d:g for d,g in f[f.date.isin(dates.union(ex))].groupby('date')}
nb={d:g for d,g in allf[allf.nif&allf.date.isin(ex)].groupby('date')}
px=lambda g:np.where((g.open>0)&(g.contracts>0),g.open,g.settle)
for w in range(W):
    d=dates[w];g=byd.get(d)
    if g is not None:
        g=g[(g.expiry-d).dt.days>=5].sort_values('expiry').drop_duplicates('s');s=g.s.values.astype(int)
        bas=g.settle.values/raw.loc[d].values[s]-1;T=(g.expiry-d).dt.days.values
        F['basis'][w,s]=np.clip(bas*365/T,-1,1);F['isfno'][w,s]=1
    if w+1<W:
        for tab,isn in ((byd,False),(nb,True)):
            a=tab.get(ex[w]);z=tab.get(ex[w+1])
            if a is None or z is None: continue
            a=a[a.expiry>=ex[w+1]].sort_values('expiry').drop_duplicates('symbol')
            a=a.assign(p0=px(a));z=z.assign(p1=px(z))
            m=a.merge(z[['symbol','expiry','p1']],on=['symbol','expiry'])
            m=m[(m.p0>0)&(m.p1>0)];v=m.p1/m.p0-1
            if isn: nret[w]=v.iloc[0] if len(v) else 0
            else:
                ok=v.abs()<.5;fret[w,m.s.values[ok].astype(int)]=v.values[ok]
# lot values today
lf=f[f.date>=f.date.max()-pd.Timedelta(days=20)].dropna(subset=['lot'])
lf=lf[lf.lot>0].sort_values('date').drop_duplicates('s',keep='last')
flot[lf.s.values.astype(int)]=lf.lot.values*lf.settle.values
del f,allf,byd,nb,oi;gc.collect()
for y in range(2016,2027):
    o=pd.read_parquet(D/f'so_{y}.parquet',columns=['date','symbol','expiry','strike','type','close','oi'])
    o=o[o.date.isin(dates)]
    o['s']=o.symbol.map({s:col(s) for s in o.symbol.unique()});o=o[o.s>=0]
    T=(o.expiry-o.date).dt.days;o=o[T>=7];o=o[o.expiry==o.groupby(['date','s']).expiry.transform('min')]
    wmap=pd.Series(np.arange(W),index=dates);o['w']=wmap.reindex(o.date).values
    o['S']=raw.values[raw.index.get_indexer(o.date),o.s.values.astype(int)];o['m']=o.strike/o.S;o=o[(o.m>.85)&(o.m<1.15)]
    o['T']=(o.expiry-o.date).dt.days/365
    io=o.groupby(['w','s','type']).oi.sum().unstack()
    def near(t,target):
        q=o[o.type==t];q=q.assign(dist=(q.m-target).abs()).sort_values('dist').drop_duplicates(['w','s'])
        return q[q.dist<.035].set_index(['w','s'])
    c0,p0,c5,p5=near('CE',1),near('PE',1),near('CE',1.05),near('PE',.95)
    a=c0[['close','S','T','strike']].join(p0[['close','strike']],rsuffix='_p').dropna()
    a=a[a.strike==a.strike_p]
    iv=(a.close+a.close_p)/(0.7979*a.S*np.sqrt(a['T']))
    sk=((p5.close/p5.S)-(c5.close/c5.S)).dropna()/np.sqrt(p5['T'])
    for name,ser in (('iv',iv.clip(0,3)),('skew',sk.dropna().clip(-.3,.3)),('pcr',(io.PE/io.CE).dropna().clip(0,10))):
        i=ser.index;F[name][i.get_level_values(0).astype(int),i.get_level_values(1).astype(int)]=ser.values
    del o;gc.collect();print(y,len(iv),flush=True)
vol=b['vol'];F['ivrv']=(F['iv']/(vol*15.6)).astype('float32')
np.savez(O/'fo.npz',fret=fret,nret=nret,flot=flot)
pd.to_pickle(F,O/'F_fo.pkl');print('nfno per wk',np.isfinite(F['isfno']).sum(1)[::52],'fret cov',np.isfinite(fret).sum(1)[::52])
