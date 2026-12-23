"""Resumable downloader. python3 research/money_v2/fetch.py {cm|fo|so|idx|upidx|c1h} START_YEAR END_YEAR [workers]
One parquet per year (or per symbol for c1h). Days that failed for a reason other than 404 go to *_failed.txt."""
import io, sys, time, zipfile, datetime as dt
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import pandas as pd, requests
ROOT = Path(__file__).resolve().parents[2] / "data"; OUT = ROOT / "nse_full"
H = {"User-Agent": "Mozilla/5.0"}; B = "https://nsearchives.nseindia.com/content/"; S = requests.Session()
UD = dt.date(2024, 7, 8); IDX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY")

def get(u, tries=5):
    for i in range(tries):
        try:
            r = S.get(u, headers=H, timeout=40)
            if r.status_code == 200: return r.content
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(2 ** i)
    raise IOError(u)

def rd(b):
    z = zipfile.ZipFile(io.BytesIO(b)); return pd.read_csv(z.open(z.namelist()[0]), low_memory=False)

def day(a):
    kind, d = a; m = d.strftime("%b").upper(); s = d.strftime(f"%d{m}%Y"); y = d.strftime("%Y%m%d")
    try:
        if kind == "idx":
            b = get(f"{B}indices/ind_close_all_{d:%d%m%Y}.csv")
            if b is None: return d, None
            x = pd.read_csv(io.BytesIO(b)); x.columns = [c.strip() for c in x.columns]
            x = x.iloc[:, [0, 2, 3, 4, 5, 10, 11, 12]]; x.columns = ["index", "open", "high", "low", "close", "pe", "pb", "dy"]
            for c in x.columns[1:]: x[c] = pd.to_numeric(x[c], errors="coerce")
        elif kind == "cm":
            u = f"cm/BhavCopy_NSE_CM_0_0_0_{y}_F_0000.csv.zip" if d >= UD else f"historical/EQUITIES/{d.year}/{m}/cm{s}bhav.csv.zip"
            b = get(B + u)
            if b is None: return d, None
            x = rd(b)
            if d >= UD: x = x.rename(columns=dict(TckrSymb="SYMBOL", SctySrs="SERIES", OpnPric="OPEN", HghPric="HIGH", LwPric="LOW", ClsPric="CLOSE", PrvsClsgPric="PREVCLOSE", TtlTradgVol="TOTTRDQTY", TtlTrfVal="TOTTRDVAL"))
            if "ISIN" not in x: x["ISIN"] = None
            x = x[x.SERIES.isin(["EQ", "BE", "BZ"])][["SYMBOL", "SERIES", "ISIN", "OPEN", "HIGH", "LOW", "CLOSE", "PREVCLOSE", "TOTTRDQTY", "TOTTRDVAL"]]
            x.columns = ["symbol", "series", "isin", "open", "high", "low", "close", "prevclose", "qty", "value"]
        else:
            u = f"fo/BhavCopy_NSE_FO_0_0_0_{y}_F_0000.csv.zip" if d >= UD else f"historical/DERIVATIVES/{d.year}/{m}/fo{s}bhav.csv.zip"
            b = get(B + u)
            if b is None: return d, None
            x = rd(b)
            if d >= UD:
                x["INSTRUMENT"] = x.FinInstrmTp.map(dict(IDO="OPTIDX", IDF="FUTIDX", STF="FUTSTK", STO="OPTSTK"))
                x = x.rename(columns=dict(TckrSymb="SYMBOL", XpryDt="EXPIRY_DT", StrkPric="STRIKE_PR", OptnTp="OPTION_TYP", OpnPric="OPEN", HghPric="HIGH", LwPric="LOW", ClsPric="CLOSE", SttlmPric="SETTLE_PR", OpnIntrst="OPEN_INT", NewBrdLotQty="LOT"))
                x["CONTRACTS"] = x.TtlTradgVol                        # already in contracts
            else:
                x["LOT"] = None
                if kind == "so":                      # old files lack the lot; notional turnover / contracts / (strike + premium)
                    x["LOT"] = (x.VAL_INLAKH * 1e5 / x.CONTRACTS.where(x.CONTRACTS > 0) / (x.STRIKE_PR + x.CLOSE)).round()
            x = x.rename(columns={"OPTIONTYPE": "OPTION_TYP"})
            x["SYMBOL"] = x.SYMBOL.astype(str).str.strip()
            if kind == "so": x = x[x.INSTRUMENT.eq("OPTSTK") & (x.CONTRACTS > 0)]
            else: x = x[x.INSTRUMENT.isin(["FUTIDX", "FUTSTK"]) | (x.INSTRUMENT.eq("OPTIDX") & x.SYMBOL.isin(IDX) & (x.CONTRACTS > 0))]
            x = x[["INSTRUMENT", "SYMBOL", "EXPIRY_DT", "STRIKE_PR", "OPTION_TYP", "OPEN", "HIGH", "LOW", "CLOSE", "SETTLE_PR", "CONTRACTS", "OPEN_INT", "LOT"]]
            x.columns = ["inst", "symbol", "expiry", "strike", "type", "open", "high", "low", "close", "settle", "contracts", "oi", "lot"]
            x["expiry"] = pd.to_datetime(x.expiry, format="mixed"); x["lot"] = pd.to_numeric(x.lot)
            x["type"] = x.type.fillna("XX").astype(str).str.strip().str[:2]
            if kind == "so": x = x[(x.expiry - pd.Timestamp(d)).dt.days <= 40]
        x.insert(0, "date", pd.Timestamp(d)); return d, x
    except Exception as e: return d, repr(e)[:120]

def nse(kind, y0, y1, w):
    OUT.mkdir(exist_ok=True); today = dt.date.today()
    with ProcessPoolExecutor(w) as ex:
        for y in range(y0, y1 + 1):
            f = OUT / f"{kind}_{y}.parquet"
            if f.exists(): continue
            ds = [d.date() for d in pd.date_range(f"{y}-01-01", f"{y}-12-31") if d.date() < today]
            r = list(ex.map(day, [(kind, d) for d in ds], chunksize=4)); ok = [x for _, x in r if isinstance(x, pd.DataFrame)]
            bad = [(d, x) for d, x in r if isinstance(x, str)]
            if bad: open(OUT / f"{kind}_failed.txt", "a").writelines(f"{d} {x}\n" for d, x in bad)
            if ok: pd.concat(ok, ignore_index=True).to_parquet(f)
            print(kind, y, "days", len(ok), "failed", len(bad), flush=True)

def upidx():
    for n, k in (("NIFTY", "NSE_INDEX%7CNifty%2050"), ("BANKNIFTY", "NSE_INDEX%7CNifty%20Bank"), ("VIX", "NSE_INDEX%7CIndia%20VIX")):
        rows, bad = [], 0
        for m in pd.period_range("2022-01", "2026-12", freq="M"):
            e = min(m.end_time.date(), dt.date.today())
            try: rows += requests.get(f"https://api.upstox.com/v3/historical-candle/{k}/minutes/1/{e}/{m.start_time.date()}", timeout=60).json()["data"]["candles"]
            except Exception as x: bad += 1; print(n, m, repr(x)[:80])
            time.sleep(1)
        d = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "vol", "oi"]); d["ts"] = pd.to_datetime(d.ts).dt.tz_localize(None)
        d.sort_values("ts").drop_duplicates("ts").to_parquet(ROOT / "intraday" / f"{n}_1m.parquet"); print(n, len(d), "bad months", bad, flush=True)

def c1(s_lo_hi):
    s, lo, hi = s_lo_hi; f = ROOT / "crypto_1h" / f"{s}.parquet"
    if f.exists(): return s, 0, 0
    out, bad = [], 0
    for m in pd.period_range(lo, hi, freq="M"):
        try: b = get(f"https://data.binance.vision/data/futures/um/monthly/klines/{s}/1h/{s}-1h-{m}.zip")
        except IOError: bad += 1; continue
        if b is None: continue
        z = zipfile.ZipFile(io.BytesIO(b)); x = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False)
        out.append(x[pd.to_numeric(x[0], errors="coerce").notna()].iloc[:, [0, 1, 2, 3, 4, 7, 8, 10]].astype(float))
    if out:
        x = pd.concat(out); x.columns = ["ts", "open", "high", "low", "close", "qv", "n", "taker_buy_qv"]
        x["ts"] = pd.to_datetime(x.ts.astype("int64"), unit="ms"); x.astype({c: "float32" for c in x.columns[5:]}).to_parquet(f)
    return s, len(out), bad

def c1h(w):
    p = pd.read_parquet(ROOT / "crypto/perp_1d.parquet", columns=["date", "symbol", "quote_volume"]); p = p[p.quote_volume > 0]
    p["date"] = pd.to_datetime(p.date); g = p.groupby("symbol").date.agg(["min", "max"])
    jobs = [(s, r["min"].strftime("%Y-%m"), min(r["max"], pd.Timestamp("2026-11-30")).strftime("%Y-%m")) for s, r in g.iterrows()]
    with ThreadPoolExecutor(w) as ex: r = list(ex.map(c1, jobs))
    print("c1h symbols", len(r), "failed months", sum(x[2] for x in r))

if __name__ == "__main__":
    k = sys.argv[1]; a = [int(x) for x in sys.argv[2:]]
    if k == "upidx": upidx()
    elif k == "c1h": c1h(a[0])
    else: nse(k, a[0], a[1], a[2] if len(a) > 2 else 2)
