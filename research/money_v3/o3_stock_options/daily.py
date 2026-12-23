from research.money_v3.o3_stock_options.run import *
GG = G*0.84   # 48L notional: -10% gap <= 15% of capital
i = BYK[5]; r = pair(i,3,1); ok=np.isfinite(r); j=i[ok]; r=r[ok]
o=np.lexsort((-VOL[j],MI[j])); j,r=j[o],r[o]; m=MI[j]; sel=np.arange(len(m))-np.searchsorted(m,m)<7; j,r,m=j[sel],r[sel],m[sel]
n=np.bincount(m,minlength=NM); pnl=r*GG/n[m]
cal=load()["close"].index; ex=cal[cal.get_indexer(T.date.iloc[j])+4]
d=pd.Series(pnl,index=ex).groupby(level=0).sum().round(0); d.rename_axis("date").rename("pnl_rs").to_csv(H/"daily.csv")
x=pd.Series(pnl,index=MON[m]).groupby(level=0).sum().reindex(MON,fill_value=0)
for lab,z in (("all",x),("2020-26",x[x.index.year>=2020]),("2016-19",x[x.index.year<2020])):
    yr=z.groupby(z.index.year).sum(); ny=len(z)/12; eq=z.cumsum()
    print(lab,"pre %d flat %d noinc %d t %.2f DD %d worstm %d"%(z.sum()/ny,(z.sum()-sum(fo_tax(yr)))/ny,(z.sum()-sum(fo_tax(yr,0)))/ny,tstat(z.values),(eq-eq.cummax().clip(lower=0)).min(),z.min()))
