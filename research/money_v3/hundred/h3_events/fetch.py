"""Polite (<=3 req/s), resumable downloader of public NSE / niftyindices files into data/events/. 404 -> <file>.404 marker."""
import re, sys, time, datetime as dt
from pathlib import Path
import pandas as pd, requests
R = Path(__file__).resolve().parents[4] / "data/events"; A = "https://nsearchives.nseindia.com/"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
days = list(pd.read_pickle(R.parent / "nse_full/panel.pkl")["close"].index)
def jobs():
    D = lambda y: [d for d in days if d.year >= y]
    for d in D(2012): yield "poi", f"{d:%Y%m%d}.csv", A + f"content/nsccl/fao_participant_oi_{d:%d%m%Y}.csv"
    for d in D(2011): yield "ban", f"{d:%Y%m%d}.csv", A + f"archives/fo/sec_ban/fo_secban_{d:%d%m%Y}.csv"
    t = S.get("https://niftyindices.com/press-release", timeout=60).text
    for l in sorted(set(re.findall(r'href=["\'](/Press_Release/ind_prs[^"\']*\.pdf)', t, re.I))): yield "prs", l.split("/")[-1], "https://niftyindices.com" + l
    for d in D(2008): yield "mto", f"{d:%Y%m%d}.dat", A + f"archives/equities/mto/MTO_{d:%d%m%Y}.DAT"
    for d in D(2010): yield "pr", f"{d:%Y%m%d}.zip", A + f"archives/equities/bhavcopy/pr/PR{d:%d%m%y}.zip"
    for d in D(2013): yield "band", f"{d:%Y%m%d}.csv", A + f"content/equities/eq_band_changes_{d:%d%m%Y}.csv"
    for d in D(2024): yield "reg1", f"{d:%Y%m%d}.csv", A + f"content/cm/REG1_IND{d:%d%m%y}.csv"
last = 0; n = 0; bad = {}
for k, name, u in jobs():
    f = R / k / name
    if f.exists() or f.with_suffix(f.suffix + ".404").exists(): continue
    for i in range(3):
        time.sleep(max(0, last + 0.34 - time.time())); last = time.time()
        try:
            r = S.get(u, timeout=60)
            if r.status_code == 200: f.write_bytes(r.content); break
            if r.status_code == 404: f.with_suffix(f.suffix + ".404").touch(); break
            if r.status_code in (401, 403, 429):
                bad[k] = bad.get(k, 0) + 1; print("refused", r.status_code, u, flush=True)
                if bad[k] > 5: print("STOP: source refuses", k); sys.exit(1)
                break
        except requests.RequestException as e: print("err", u, repr(e)[:80], flush=True); time.sleep(2 ** i)
    n += 1
    if n % 500 == 0: print(n, k, name, flush=True)
print("DONE", n)
