import sys,gc,numpy as np,pandas as pd
from pathlib import Path
R=Path(__file__).resolve().parents[4];sys.path.insert(0,str(R))
D=R/'data/nse_full';O=R/'data/h2'
p=pd.read_pickle(D/'panel.pkl')
dates=p['close'].index
val=p['value'];med=val.rolling(60,min_periods=40).median()
elig_d=(med>2e7)&(p['raw']>10)&~p['be']&val.notna()
wk=pd.Series(np.arange(len(dates)),index=dates).groupby(dates.to_period('W')).last().values
wk=wk[wk>=260]
E_=elig_d.values[wk];keep=E_.any(0);syms=p['close'].columns[keep];E_=E_[:,keep]
W,S=E_.shape;print(W,S,E_.sum())
g=lambda k:p[k].values[:,keep].astype('float32')
C,O_,H,L,RAW,V=(g(k) for k in ('close','open','high','low','raw','value'))
del p,med,elig_d;gc.collect()
traded=~np.isnan(C)
df=lambda a:pd.DataFrame(a)
Cf=df(C).ffill().values.astype('float32')
r=np.full_like(C,np.nan);r[1:]=Cf[1:]/Cf[:-1]-1;r[~traded]=np.nan;r=np.clip(r,-.5,1)
on=np.full_like(C,np.nan);on[1:]=O_[1:]/Cf[:-1]-1;on=np.clip(on,-.3,.3);intr=np.clip(C/O_-1,-.3,.5)
med60=df(V).rolling(60,min_periods=40).median().values.astype('float32')
# market = equal-weight eligible return
el=np.zeros(C.shape,bool);el[1:]=(np.nan_to_num(med60[:-1])>2e7)
mkt=np.nanmean(np.where(el,r,np.nan),1);mkt=np.nan_to_num(mkt).astype('float32')
F={};S_=lambda a:a[wk].astype('float32')
def roll(a,n,f='mean',mp=None):
    return getattr(df(a).rolling(n,min_periods=mp or max(2,n//2)),f)()
for n in (1,2,5,10,21,63,126,252):
    x=np.full_like(C,np.nan);x[n:]=Cf[n:]/Cf[:-n]-1;F[f'ret{n}']=S_(x)
x=np.full_like(C,np.nan);x[252:]=Cf[231:-21]/Cf[:-252]-1;F['mom12_1']=S_(x)
x=np.full_like(C,np.nan);x[126:]=Cf[105:-21]/Cf[:-126]-1;F['mom6_1']=S_(x)
for n in (21,63,252): F[f'vol{n}']=S_(roll(r,n,'std').values)
M=df(np.repeat(mkt[:,None],S,1));rr=df(r)
for n in (63,252):
    cov=rr.rolling(n,min_periods=n//2).cov(df(mkt)[0].rename(None),pairwise=False) if False else None
    mm=M.where(rr.notna())
    mx=(rr*mm).rolling(n,min_periods=n//2).mean()-rr.rolling(n,min_periods=n//2).mean()*mm.rolling(n,min_periods=n//2).mean()
    vm=mm.rolling(n,min_periods=n//2).var(ddof=0);b=(mx/vm)
    F[f'beta{n}']=S_(b.values)
    vs=rr.rolling(n,min_periods=n//2).var(ddof=0);F[f'ivol{n}']=S_(np.sqrt(np.maximum((vs-b*b*vm).values,0)))
    del mm,mx,vm,b,vs;gc.collect()
del M
F['skew63']=S_(roll(r,63,'skew').values);F['skew252']=S_(roll(r,252,'skew').values)
F['max21']=S_(roll(r,21,'max').values);F['min21']=S_(roll(r,21,'min').values);F['max63']=S_(roll(r,63,'max').values)
v5=roll(V,5).values;v21=roll(V,21).values;v250=roll(V,250).values
F['vshock5']=S_(v5/med60);F['vshock21']=S_(v21/v250);F['lvalue']=S_(np.log(med60));F['lprice']=S_(np.log(RAW));del v5,v21,v250
am=np.abs(r)/np.where(V>0,V,np.nan)*1e7
F['amihud21']=S_(roll(am,21).values);F['amihud250']=S_(roll(am,250).values);del am
F['hi52']=S_(C/roll(np.where(traded,H,np.nan),252,'max').values);F['lo52']=S_(C/roll(np.where(traded,L,np.nan),252,'min').values)
F['range21']=S_(roll((H-L)/C,21).values);F['upfrac63']=S_(roll(np.where(traded,(r>0).astype('float32'),np.nan),63).values)
for n in (5,21,252):
    F[f'on{n}']=S_(roll(on,n,'sum').values);F[f'intra{n}']=S_(roll(intr,n,'sum').values)
# seasonality: mean of the following-21d return at the same calendar point in past 1..5 years
fw=np.full_like(C,np.nan);fw[:-21]=Cf[21:]/Cf[:-21]-1;fw=np.clip(fw,-.8,2)
acc=np.zeros((W,S),'float32');cnt=acc.copy();one=None
for y in range(1,6):
    j=np.searchsorted(dates,dates[wk]-pd.DateOffset(years=y));ok=(j>0)&(j+21<=wk)
    a=np.where(ok[:,None],fw[j],np.nan);acc+=np.nan_to_num(a);cnt+=~np.isnan(a)
    if y==1: F['season1']=a.astype('float32')
F['season5']=acc/np.where(cnt>0,cnt,np.nan);del fw
# regimes
m=pd.Series(mkt,dates);lvl=(1+m).cumprod()
sma=roll(Cf,200).values
breadth=np.array([np.mean(Cf[i][E_[k]]>sma[i][E_[k]]) if E_[k].any() else .5 for k,i in enumerate(wk)])
idx=pd.concat([pd.read_parquet(f) for f in sorted(D.glob('idx_*.parquet'))]);idx['index']=idx['index'].str.strip().str.lower()
def ix(*names):
    s=idx[idx['index'].isin([n.lower() for n in names])].drop_duplicates('date').set_index('date')['close'];return s.reindex(dates).ffill()
vix=ix('india vix');n500=ix('nifty 500','cnx 500','s&p cnx 500');nif=ix('nifty 50','cnx nifty','s&p cnx nifty')
G=pd.DataFrame({'breadth':breadth,'mkt63':(lvl/lvl.shift(63)-1).values[wk],'mktvol':m.rolling(21).std().values[wk],
 'mkt_ma':(lvl/lvl.rolling(200,min_periods=100).mean()-1).values[wk],'vix':vix.values[wk]},index=dates[wk])
# execution arrays
nxt=np.minimum(wk+1,len(dates)-1)
Of=np.where(traded,O_,np.nan);Of=df(Of).bfill(limit=5).values;Of=np.where(np.isnan(Of),Cf,Of).astype('float32')
last=np.array([np.max(np.nonzero(traded[:,s])[0]) for s in range(S)])
dead=last<len(dates)-60
for h in (1,5,20,60):
    e=np.minimum(nxt+h,len(dates)-1);y=Of[e]/Of[nxt]-1
    y=np.where((dead[None,:])&(e[:,None]>last[None,:]),(1+y)*.7-1,y)
    y[(nxt+h>len(dates)-1)]=np.nan;F[f'_fwd{h}']=np.clip(y,-.9,3).astype('float32')
# period return between consecutive weekly executions
per=np.zeros((W,S),'float32');per[:-1]=Of[nxt[1:]]/Of[nxt[:-1]]-1
per[:-1]=np.where(dead[None,:]&(last[None,:]>=nxt[:-1,None])&(last[None,:]<nxt[1:,None]),.7*(1+per[:-1])-1,per[:-1])
per=np.nan_to_num(np.clip(per,-.9,3)).astype('float32')
locked=traded[nxt]&(H[nxt]==L[nxt])&(O_[nxt]>Cf[wk]*1.015)
canbuy=traded[nxt]&~locked
# clusters ("sectors") per year from past-year weekly residual returns
from sklearn.cluster import KMeans
yrs=dates[wk].year;cl=np.zeros((W,S),'int16')
weekret=df(Cf[wk]).pct_change(fill_method=None).values
for y in sorted(set(yrs)):
    ws=np.where(yrs==y)[0];a=max(0,ws[0]-104)
    X=weekret[a:ws[0]+1];X=np.nan_to_num(np.clip(X,-.4,.4));X=X-np.nanmean(np.where(E_[a:ws[0]+1],X,np.nan),1,keepdims=True);X=np.nan_to_num(X)
    X=X/(np.linalg.norm(X,axis=0,keepdims=True)+1e-9)
    U,s,Vt=np.linalg.svd(X,full_matrices=False);Z=(Vt[:15]*s[:15,None]).T
    cl[ws]=KMeans(20,n_init=3,random_state=0).fit_predict(Z)[None,:]
# calendar/instrument
np.savez(O/'base.npz',E=E_,per=per,canbuy=canbuy,cl=cl,med=med60[wk],wk=wk,
  beta=np.nan_to_num(F['beta252'],nan=1.0),vol=F['vol63'],syms=np.array(syms,str),dates=dates[wk].values,exdates=dates[nxt].values)
G['nifty_ex']=nif.values[nxt];G['n500_ex']=n500.values[nxt]
G.to_pickle(O/'regime.pkl')
pd.to_pickle(F,O/'F_raw.pkl');print('done',len(F))
