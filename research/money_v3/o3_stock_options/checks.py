from research.money_v3.o3_stock_options.run import *
DIST=(0,.5,1,1.5,2,2.5,3,3.5,4.5)
i = BYK[5]; r = pair(i, 3, 1); ok = np.isfinite(r); j = i[ok]
prem = (c("eCE3")[j]+c("ePE3")[j])/S[j]; exv=(c("x1CE3")[j]+c("x1PE3")[j])/S[j]
print("legs rows", len(j), "names", T.symbol.iloc[j].nunique(), "prem bps", prem.mean()*1e4, "exit bps", exv.mean()*1e4, "net bps", r[ok].mean()*1e4, "untraded exit share", np.nanmean(np.nan_to_num(c("u1CE3")[j])), np.nanmean(np.nan_to_num(c("u1PE3")[j])))
# how many entry-eligible trades were dropped for events / missing exit
el = i[(c("nCE3")[i]>=100)&(c("nPE3")[i]>=100)]; print("eligible", len(el), "dropped", len(el)-len(j))
lot_not = (LOT*S)[j][T.date.dt.year.iloc[j].values>=2025]; print("lot notional 2025-26 median", np.median(lot_not))
def show(lab, rr):
    x=rr[0]; yr=pd.Series(x*G,index=MON).groupby(YEAR).sum().round(-3)
    print(lab, "all t %.2f sh %.2f Rs/yr %d trades/m %.1f worstm %d"%(tstat(x), sh(x), x.sum()*G/(NM/12), rr[1][rr[1]>0].mean(), x.min()*G), "\n  yearly", {int(a):int(b) for a,b in yr.items()})
for top in (None, 7):
    for cm in ("idx","head","x2"):
        COST[0]=cm; show(f"RULE top={top} {cm}", monthly(i, pair(i,3,1), top)); COST[0]="head"
    for h in (.05,.10):
        rr = r - h*prem.mean()*0 ; e=(c("eCE3")[i]+c("ePE3")[i])/S[i]; show(f"RULE top={top} entry premium haircut {h}", monthly(i, pair(i,3,1)-h*e, top))
# entry-day / distance robustness, 7 names, all years (t)
print(pd.DataFrame({k:{DIST[m]: round(tstat(monthly(BYK[k],pair(BYK[k],m,1),7)[0]),1) for m in range(1,6)} for k in (3,4,5,6,7,8,10,12,15)}))
print(pd.DataFrame({k:{DIST[m]: round(monthly(BYK[k],pair(BYK[k],m,1),7)[0].min()*G/1e3) for m in range(1,6)} for k in (3,4,5,6,7,8,10,12,15)}))
# months
for top in (None,7):
    x = pd.Series(monthly(i, pair(i,3,1), top)[0]*G, index=MON)
    print("top",top,"Mar20",x[pd.Period("2020-03","M")].round(),"Jun24",x[pd.Period("2024-06","M")].round(), "worst5", {str(a):int(b) for a,b in x.nsmallest(5).items()})
# worst single trades and named episodes (1 lot-slot = G/7 notional)
t = T.iloc[j].assign(rs=r[ok]*G/7, ret=r[ok]*1e4)
print(t.nsmallest(8,"rs")[["symbol","date","S","S1","rs","rank"]].to_string())
for s_, a, b in (("YESBANK","2020-02","2020-04"),("ADANIENT","2023-01","2023-02"),("ADANIPORTS","2023-01","2023-02"),("INDUSINDBK","2025-03","2025-03")):
    for k in (5,15):
        z = BYK[k][(T.symbol.iloc[BYK[k]]==s_).values]; z=z[(T.mi.iloc[z]>=MON.get_loc(pd.Period(a,"M"))).values&(T.mi.iloc[z]<=MON.get_loc(pd.Period(b,"M"))).values]
        rr = pair(z,3,1); 
        print(s_, "E-%d"%k, [(str(T.month.iloc[q]), None if not np.isfinite(v) else int(v*G/7), int(c("rank")[q])) for q,v in zip(z,rr)])
# gap stress of rule book: reprice at entry with spot shocked, IV x1.5
def bsv(S_,K,v,t,call):
    s=np.maximum(v*np.sqrt(t),1e-4); d=np.log(S_/K)/s+s/2; N=np.vectorize(lambda z:.5*(1+erf(z/2**.5)))
    C=S_*N(d)-K*N(d-s); return C if call else C-S_+K
tau=c("tau")[j]; v=c("iv")[j]; Kc=c("KCE3")[j]; Kp=c("KPE3")[j]
for g_ in (-.10,.07):
    loss=(bsv(S[j]*(1+g_),Kc,v*1.5,tau,True)+bsv(S[j]*(1+g_),Kp,v*1.5,tau,False))/S[j]-prem
    z=pd.DataFrame({"m":MI[j],"l":loss,"v":VOL[j]}); 
    for top in (None,7):
        zz=z if top is None else z.sort_values("v",ascending=False).groupby("m").head(7)
        q=zz.groupby("m").l.mean()*G/CAPITAL; print("gap",g_,"top",top,"median %.3f p95 %.3f max %.3f (frac of 21L)"%(q.median(),q.quantile(.95),q.max()))
# correlation with v6 index strangle
sys.path.insert(0,"research/money_v2/v6_strangle")
from sim import daily
V = pd.read_pickle("data/nse_full/v6_paths.pkl"); n,sx = daily(V["NIFTY"],"naked"), daily(V["SENSEX"],"naked")
v6 = n.add(sx,fill_value=0)/2; v6m = v6.groupby(v6.index.to_period("M")).sum()
for top in (None,7):
    x = pd.Series(monthly(i, pair(i,3,1), top)[0], index=MON); y=pd.concat([x,v6m],axis=1,join="inner").loc["2019-03":]
    print("corr v6 top",top, round(y.corr().iloc[0,1],2), "stock months when v6 worst5:", (y.nsmallest(5,1)[0]*G).round(-3).astype(int).to_dict())
# per-name multiple testing (monthly P&L of names with >=36 months)
ps=[]
for s_,g in t.groupby("symbol"):
    if len(g)>=36:
        x=g.groupby("mi").ret.sum(); tt=tstat(x.values); ps.append((s_, tt, .5*erfc(tt/2**.5)))
ps.sort(key=lambda a:a[2]); m_=len(ps); q=max([k+1 for k,a in enumerate(ps) if a[2]<=.05*(k+1)/m_], default=0)
print("names tested",m_,"FDR q<.05 pass",q,"raw p<.05",sum(a[2]<.05 for a in ps),"chance",round(.05*m_,1),"positive",sum(a[1]>0 for a in ps))
