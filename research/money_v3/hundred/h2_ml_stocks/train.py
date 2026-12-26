import sys,time,numpy as np,pandas as pd,warnings,lightgbm as lgb
from pathlib import Path
from sklearn.linear_model import ElasticNet
from sklearn.neural_network import MLPRegressor
warnings.filterwarnings('ignore')
O=Path(__file__).resolve().parents[4]/'data/h2';(O/'pred').mkdir(exist_ok=True)
MODE=sys.argv[1] if len(sys.argv)>1 else 'real'
b=np.load(O/'base.npz');E=b['E'];cl=b['cl'];vol=b['vol'];dates=pd.DatetimeIndex(b['dates']);W,S=E.shape
ww,ss=np.nonzero(E);N=len(ww);start=np.searchsorted(ww,np.arange(W+1))
def rank(v):
    r=pd.Series(v).groupby(ww).rank(pct=True).values-.5;return np.nan_to_num(r).astype('float32')
def assemble():
    F=pd.read_pickle(O/'F_raw.pkl');Fo=pd.read_pickle(O/'F_fo.pkl')
    X={k:rank(v[ww,ss]) for k,v in F.items() if not k.startswith('_')}
    key=ww*100+cl[ww,ss]
    for k in ('ret5','ret21','mom12_1','vol63','ivol63','vshock21','hi52'):
        v=pd.Series(F[k][ww,ss]);X[k+'_sn']=rank((v-v.groupby(key).transform('mean')).values)
    for k,v in Fo.items(): X['fo_'+k]=rank(v[ww,ss]) if k!='isfno' else np.nan_to_num(v[ww,ss]).astype('float32')
    G=pd.read_pickle(O/'regime.pkl')
    for k in ('breadth','mkt63','mktvol','mkt_ma','vix'): X['rg_'+k]=G[k].values[ww].astype('float32')
    names=list(X);M=np.stack([X[k] for k in names],1);del X
    fwd={h:F[f'_fwd{h}'][ww,ss] for h in (1,5,20,60)}
    np.save(O/'X.npy',M);np.savez(O/'y.npz',**{str(h):v for h,v in fwd.items()});pd.to_pickle(names,O/'names.pkl')
if not (O/'X.npy').exists(): assemble()
X=np.nan_to_num(np.load(O/'X.npy'));names=pd.read_pickle(O/'names.pkl');Y=dict(np.load(O/'y.npz'))
key=ww*100+cl[ww,ss];v63=vol[ww,ss]
rng=np.random.default_rng(1)
def target(h,kind):
    y=Y[str(h)].copy()
    if kind=='sn': s=pd.Series(y);y=(s-s.groupby(key).transform('mean')).values
    if kind=='ra': y=y/np.maximum(np.nan_to_num(v63,nan=.03),.008)
    r=pd.Series(y).groupby(ww).rank(pct=True).values-.5;return r.astype('float32')
COL={'all':[i for i,n in enumerate(names)],
 'price':[i for i,n in enumerate(names) if n.startswith(('ret','mom','vol6','vol2','ivol','beta','skew','max','min','hi52','lo52')) and not n.startswith('vshock')],
 'noregime':[i for i,n in enumerate(names) if not n.startswith(('rg_','fo_'))],
 'fo':[i for i,n in enumerate(names) if n.startswith('fo_')]}
FY=list(range(2011,2027));yr=dates.year
def walk(kind,h,y,cols='all',mask=None):
    """yearly refit; training labels end before the test year (embargo h+5 trading days)"""
    out=np.full(N,np.nan,'float32');cc=COL[cols];mask=np.ones(N,bool) if mask is None else mask
    lab=~np.isnan(y)&mask
    for Yr in FY:
        ws=np.where(yr==Yr)[0]
        if not len(ws):continue
        last=ws[0]-(h//5+2)
        tr=np.nonzero(lab[:start[max(last+1,0)]])[0];te=np.arange(start[ws[0]],start[ws[-1]+1]);te=te[mask[te]]
        if len(tr)<5000 or not len(te):continue
        Xt=X[np.ix_(te,cc)]
        if kind in('lgb','rank','meta'):
            if len(tr)>200000: tr=np.sort(rng.choice(tr,200000,replace=False))
            P=dict(num_leaves=31,learning_rate=.05,min_data_in_leaf=2000 if len(cc)>10 else 500,feature_fraction=.7,bagging_fraction=.7,bagging_freq=1,lambda_l2=10,num_threads=1,verbosity=-1,seed=1,max_bin=63)
            lab_=y[tr]
            if kind=='rank':
                P|=dict(objective='lambdarank',label_gain=list(range(31)),lambdarank_truncation_level=50);grp=np.unique(ww[tr],return_counts=True)[1]
                ds=lgb.Dataset(X[np.ix_(tr,cc)],np.clip(((lab_+.5)*30).astype(int),0,30),group=grp)
            else:
                P|=dict(objective='binary' if kind=='meta' else 'regression');ds=lgb.Dataset(X[np.ix_(tr,cc)],(lab_>0).astype(int) if kind=='meta' else lab_)
            out[te]=lgb.train(P,ds,80).predict(Xt)
        elif kind=='ridge':
            A=X[np.ix_(tr,cc)];A=A.astype('float64');G=A.T@A+np.eye(len(cc))*len(tr)*.003
            out[te]=Xt@np.linalg.solve(G,A.T@y[tr]);del A
        elif kind=='enet':
            s=rng.choice(tr,min(len(tr),150000),replace=False);m=ElasticNet(alpha=3e-4,l1_ratio=.5,precompute=True,max_iter=500).fit(X[np.ix_(s,cc)],y[s]);out[te]=m.predict(Xt)
        elif kind=='mlp':
            s=rng.choice(tr,min(len(tr),80000),replace=False);mu=X[np.ix_(s,cc)].mean(0);sd=X[np.ix_(s,cc)].std(0)+1e-6
            m=MLPRegressor(hidden_layer_sizes=(16,8),alpha=1.0,batch_size=2000,max_iter=12,random_state=1).fit((X[np.ix_(s,cc)]-mu)/sd,y[s]);out[te]=m.predict((Xt-mu)/sd)
    return out
def weekic(y):
    out=np.full((W,len(names)),np.nan)
    for w in range(W):
        a,z=start[w],start[w+1];v=y[a:z];ok=~np.isnan(v)
        if ok.sum()<50:continue
        A=X[a:z][ok];A=A-A.mean(0);v=v[ok]-v[ok].mean()
        out[w]=(A*v[:,None]).sum(0)/(np.sqrt((A*A).sum(0)*(v*v).sum())+1e-12)
    return out
def composite(h,ic,weighted):
    """eqw: signs of expanding IC on 15 classic signals; icw: all features weighted by trailing 5y IC"""
    out=np.full(N,np.nan,'float32');classic=[names.index(n) for n in ('mom12_1','ret5','ret21','vol63','ivol63','max21','hi52','vshock21','amihud250','lvalue','season5','on252','intra252','beta252','skew63')]
    for Yr in FY:
        ws=np.where(yr==Yr)[0]
        if not len(ws):continue
        last=ws[0]-(h//5+2);hist=ic[max(0,last-260):last+1] if weighted else ic[:last+1]
        m=np.nan_to_num(np.nanmean(hist,0))
        if weighted: wgt=np.where(np.abs(m)>.005,m,0);wgt[[i for i,n in enumerate(names) if n.startswith('rg_')]]=0
        else: wgt=np.zeros(len(names));wgt[classic]=np.sign(m[classic])
        a,z=start[ws[0]],start[ws[-1]+1];out[a:z]=X[a:z]@wgt
    return out
def icrep(p,h=5):
    y=Y[str(h)];d=pd.DataFrame({'w':ww,'p':p,'y':y}).dropna()
    g=d.groupby('w');d['p']=g.p.rank(pct=True);d['y']=g.y.rank(pct=True);g=d.groupby('w')
    d['p']-=g.p.transform('mean');d['y']-=g.y.transform('mean');d['a']=d.p*d.y;d['b']=d.p**2;d['c']=d.y**2
    s=d.groupby('w')[['a','b','c']].sum();ic=(s.a/np.sqrt(s.b*s.c)).dropna()
    return ic.mean(),ic.mean()/ic.std()*np.sqrt(len(ic))
def save(tag,fn):
    f=O/'pred'/f'{tag}.npy'
    if f.exists():return
    t=time.time();np.save(f,fn());print(tag,round(time.time()-t),flush=True)
if MODE=='check':
    z=rng.standard_normal(N).astype('float32');X[:,names.index('ret1')]=rank(z)
    # plant: weekly forward return += k*z, k chosen so that rank IC is about 0.02
    y0=Y['5']
    def shuffle(v):
        v=v.copy()
        for w in range(W): v[start[w]:start[w+1]]=rng.permutation(v[start[w]:start[w+1]])
        return v
    y1=shuffle(y0);y2=y1+0.02*pd.Series(y1).groupby(ww).transform('std').values*z
    for tag,v in (('shuffled',y1),('planted',y2)):
        Y['5']=v;y=target(5,'raw');print(tag,'true-z IC,t',[round(float(x),4) for x in icrep(rank(z))],flush=True)
        for k in ('ridge','lgb'):
            t0=time.time();p=walk(k,5,y);print(tag,k,'OOS IC,t',[round(float(x),4) for x in icrep(p)],'sec',round(time.time()-t0),flush=True)
    sys.exit()
ICS={}
for h in (1,5,20,60):
    for t in ('raw','sn','ra'):
        y=None
        for k in ('ridge','enet','lgb','rank','mlp','eqw','icw'):
            def fn(k=k,h=h,t=t):
                y=target(h,t)
                if k in('eqw','icw'): return composite(h,weekic(y),k=='icw')
                return walk(k,h,y)
            save(f'{k}-{h}-{t}',fn)
for h in (5,20):
    for c in ('price','noregime','fo'):
        for k in ('ridge','lgb'):
            isf=X[:,names.index('fo_isfno')]>0
            save(f'abl_{c}_{k}-{h}-raw',lambda k=k,c=c,h=h:walk(k,h,target(h,'raw'),c,isf if c=='fo' else None))
mom=pd.Series(X[:,names.index('mom12_1')]).groupby(ww).rank(ascending=False).values<=150
for h in (5,20,60):
    save(f'meta_lgb-{h}-raw',lambda h=h:walk('meta',h,target(h,'raw'),'all',mom))
print('ALLDONE')
