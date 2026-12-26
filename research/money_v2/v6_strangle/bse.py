"""SENSEX options from the BSE UDiFF bhavcopy, 2023-05 on -> data/nse_full/bse_opt.parquet"""
import io, time, datetime as dt, requests, pandas as pd
from concurrent.futures import ThreadPoolExecutor
S = requests.Session(); H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/"}
def day(d):
    u = f"https://www.bseindia.com/download/Bhavcopy/Derivative/BhavCopy_BSE_FO_0_0_0_{d:%Y%m%d}_F_0000.CSV"
    for i in range(4):
        try:
            r = S.get(u, headers=H, timeout=30)
            if r.status_code == 200 and r.text[:6] == "TradDt":
                x = pd.read_csv(io.StringIO(r.text), low_memory=False); x = x[(x.TckrSymb == "BSX") | (x.TckrSymb == "SENSEX")]; x = x[(x.FinInstrmTp == "IDO") & (x.TtlTradgVol > 0)]
                return d, x[["TradDt", "XpryDt", "StrkPric", "OptnTp", "OpnPric", "ClsPric", "SttlmPric", "UndrlygPric", "TtlTradgVol", "NewBrdLotQty"]]
            if r.status_code in (200, 404): return d, None
        except requests.RequestException: pass
        time.sleep(2 ** i)
    return d, "fail"
if __name__ == "__main__":
    ds = [x.date() for x in pd.date_range("2023-05-15", dt.date.today() - dt.timedelta(1), freq="B")]
    with ThreadPoolExecutor(6) as ex: r = list(ex.map(day, ds))
    ok = [x for _, x in r if isinstance(x, pd.DataFrame) and len(x)]; bad = [d for d, x in r if isinstance(x, str)]
    x = pd.concat(ok); x.columns = ["date", "expiry", "strike", "type", "open", "close", "settle", "under", "contracts", "lot"]
    for c in ("date", "expiry"): x[c] = pd.to_datetime(x[c])
    x.to_parquet("data/nse_full/bse_opt.parquet"); print(len(ok), "days", x.date.min(), x.date.max(), "failed", len(bad), "missing", len(ds) - len(ok) - len(bad), len(x))
    print(x.groupby(x.date.dt.to_period("Q")).agg(vol=("contracts", "sum"), lot=("lot", "max"), days=("date", "nunique")))
