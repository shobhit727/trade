"""Fetch extra Indian ETFs via yfinance into data/ (paced, retry on 429)."""
import os, sys, time
import yfinance as yf
T = ["BANKBEES.NS","JUNIORBEES.NS","MON100.NS","MAFANG.NS","SILVERBEES.NS","ITBEES.NS","CPSEETF.NS","PSUBNKBEES.NS"]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
for t in T:
    p = f"{out}/{t.split('.')[0].lower()}_1d.csv"
    if os.path.exists(p): continue
    for a in range(5):
        try:
            df = yf.Ticker(t).history(period="max", auto_adjust=False)
            break
        except Exception as e:
            print(t, "retry", e); time.sleep(3*(a+2)); df=None
    if df is None or df.empty: print(t, "EMPTY"); continue
    df.index = df.index.tz_localize(None).normalize()
    df[["Open","High","Low","Close","Volume"]].to_csv(p, index_label="date")
    print(t, df.index[0].date(), df.index[-1].date(), len(df))
    time.sleep(3)
