"""PR zips -> board meetings (Bm), corporate actions (Bc), announcements (An). Then E05 E06 E09 E10 E20."""
import io, re, zipfile, pickle
import numpy as np, pandas as pd
from b_flow import *
def parse():
    c = EV / "pr.pkl"
    if c.exists(): return pd.read_pickle(c)
    bm, bc, an = [], [], []; bad = 0
    KW = re.compile(r"bagg|award|order[s]? (worth|valu|for)|secur\w+ .{0,30}order|upgrad|downgrad|pledg|resign|auditor|acquisi|acquire|qip|preferential|rais\w+ (of )?funds|fund rais|default|fraud|forensic|raid|search|buy[ -]?back|bonus|split|sub-division|dividend|open offer|delisting|merger|amalgamat|demerger|capacity|expansion|usfda|patent|joint venture|stake", re.I)
    for f in sorted((EV / "pr").glob("*.zip")):
        i = day_i.get(f.stem)
        if i is None: continue
        try:
            z = zipfile.ZipFile(f)
            for n in z.namelist():
                l = n.lower()
                if l.startswith("bm") and l.endswith(".txt"):
                    for s in z.read(n).decode("latin1").split("\n"):
                        m_ = re.search(r"\s([A-Z0-9&\-]+)\s*:\s*(\d{2}-[A-Za-z]{3}-\d{4})\s*:\s*(.*)", s)
                        if m_: bm.append((i, m_[1], m_[2], m_[3][:120]))
                elif l.startswith("bc") and l.endswith(".csv"):
                    x = pd.read_csv(io.BytesIO(z.read(n)), encoding="latin1", on_bad_lines="skip", skipinitialspace=True); x.columns = [c_.strip().upper() for c_ in x.columns]
                    bc.append(x[[c_ for c_ in ("SERIES", "SYMBOL", "EX_DT", "PURPOSE") if c_ in x]].assign(i=i))
                elif l.startswith("an") and l.endswith(".txt"):
                    for s in z.read(n).decode("latin1").split("\n"):
                        m_ = re.search(r"\s([A-Z0-9&\-]{2,})\s*:\s*(.*)", s[:600])
                        if m_ and KW.search(m_[2]) and J(m_[1]) is not None: an.append((i, m_[1], m_[2][:400].lower()))
        except Exception: bad += 1
    out = (pd.DataFrame(bm, columns=["i", "symbol", "mdate", "purpose"]), pd.concat(bc, ignore_index=True), pd.DataFrame(an, columns=["i", "symbol", "text"]))
    print("parsed zips; bad", bad, "bm", len(out[0]), "bc", len(out[1]), "an", len(out[2]))
    pd.to_pickle(out, c); return out
BM, BC, AN = parse()
def rows(x):
    x = x.assign(s=x.symbol.astype(str).str.strip().map(J)).dropna(subset=["s"]); return x.assign(s=x.s.astype(int))

def uniq(t, s, gap=60):
    """first occurrence per stock within gap trading days"""
    o = np.lexsort((t, s)); t, s = t[o], s[o]; keep = np.ones(len(t), bool); last_s = -1; last_t = -999
    for k in range(len(t)):
        if s[k] == last_s and t[k] - last_t < gap: keep[k] = False
        else: last_s, last_t = s[k], t[k]
    return t[keep], s[keep]

def E05():
    x = rows(AN); tx = x.text
    cats = {"order": r"bagg|award.{0,30}(order|contract)|order[s]? (worth|valu)|secur\w+ .{0,30}order", "upgrade": r"upgrad", "downgrade": r"downgrad", "pledge_create": r"creation of pledge|pledge\w* .{0,20}creat|shares pledged",
            "pledge_release": r"releas\w+ .{0,30}pledg|pledg\w+ .{0,30}releas|revocation", "auditor_resign": r"auditor.{0,40}resign|resign.{0,40}auditor", "officer_resign": r"(managing director|ceo|cfo|chief).{0,40}resign|resign.{0,40}(managing director|ceo|cfo|chief)",
            "acquire": r"acquisi|acquire", "fundraise": r"qip|preferential|fund rais|rais\w+ (of )?funds", "distress": r"default|fraud|forensic|raid", "openoffer": r"open offer|delisting", "merger": r"merger|amalgamat|demerger", "usfda": r"usfda", "capex": r"capacity|expansion", "jv": r"joint venture"}
    E = {}
    for n, p in cats.items():
        y = x[tx.str.contains(p, regex=True)]; t, s = uniq(y.i.to_numpy(), y.s.to_numpy(), 20); E[n] = (t, s); print(n, len(t), end="; ")
    print()
    V = {}
    for (n, (t, s)), side, off, h, cond in itertools.product(E.items(), (1, -1), (0, 2), (1, 3, 5, 10, 20, 60), ("any", "up", "down")):
        tt = t + off; k = tt < T - 1
        if cond != "any": k &= (R1[t, s] > .02) if cond == "up" else (R1[t, s] < -.02)
        V[f"{n} side{side} off{off} h{h} {cond}"] = ((tt[k], s[k], np.full(k.sum(), side), ADV[tt[k], s[k]]), h, "o")
    evaluate("E05", V, "2011-01-01", note="replaces bulk deals: history not openly served (only current bulk.csv); BSE 403")

def E06():
    x = rows(BM[BM.purpose.str.contains("result", case=False)]); md = pd.to_datetime(x.mdate, format="%d-%b-%Y", errors="coerce")
    x = x.assign(md=md).dropna(subset=["md"]); x["r"] = dates.searchsorted(x.md)          # results day (or next trading day)
    x = x[(x.r < T - 2) & (x.r > x.i)].sort_values("i").drop_duplicates(["s", "r"])
    r, s, first = x.r.to_numpy(), x.s.to_numpy(), x.i.to_numpy(); print("E06 result events", len(r))
    V = {}
    react = CF[np.minimum(r + 1, T - 1), s] / CF[r - 1, s] - 1; vs = np.maximum(VAL[r, s], VAL[np.minimum(r + 1, T - 1), s]) / ADV[r - 1, s]
    for th, sg, vm, side, h, liq in itertools.product((0, .02, .05, .08), (1, -1), (0, 2, 4), (1, -1), (1, 5, 10, 20, 40, 60), (2e7, 2e8)):
        k = (react * sg > th) & (ADV[r, s] >= liq)
        if vm: k &= vs > vm
        t = r[k] + 1
        V[f"post react{th} sg{sg} vol{vm} side{side} h{h} adv{liq:.0e}"] = ((t, s[k], np.full(len(t), side), np.abs(react[k])), h, "o")
    for off, h, side, liq in itertools.product((-10, -5, -3, -1), (1, 3, 5, 10), (1, -1), (2e7, 2e8)):
        t = r + off; k = (t >= first) & (t >= 0) & (ADV[np.maximum(t, 0), s] >= liq); t = t[k]
        V[f"pre off{off} side{side} h{h} adv{liq:.0e}"] = ((t, s[k], np.full(len(t), side), ADV[t, s[k]]), h, "o")
    evaluate("E06", V, "2010-01-01", note="meeting dates from PR Bm notices")

def bc_events():
    x = rows(BC.dropna(subset=["PURPOSE", "SYMBOL"]).rename(columns={"SYMBOL": "symbol"})); ds = x.EX_DT.astype(str).str.strip(); x["ex"] = pd.to_datetime(ds, format="%d/%m/%Y", errors="coerce").fillna(pd.to_datetime(ds, format="%Y-%m-%d", errors="coerce")); x = x.dropna(subset=["ex"])
    x["e"] = dates.searchsorted(x.ex); x["p"] = x.PURPOSE.str.upper()
    return x[(x.e < T - 1) & (x.e > x.i)].sort_values("i").drop_duplicates(["s", "e"])     # i = first day seen

def E09():
    x = bc_events(); a = rows(AN)
    kinds = {"bonus": ("BONUS", r"bonus"), "split": (r"SPL", r"stock split|sub-division|split of"), "buyback": (r"BUY ?BACK", r"buy[ -]?back")}
    V = {}
    for n, (pb, pa) in kinds.items():
        y = x[x.p.str.contains(pb)]; z = a[a.text.str.contains(pa)]; at, as_ = uniq(z.i.to_numpy(), z.s.to_numpy(), 90)
        e, es, fi = y.e.to_numpy(), y.s.to_numpy(), y.i.to_numpy(); print(n, "announce", len(at), "ex", len(e), end="; ")
        for anchor, off, side, h in itertools.product(("ann", "preex", "postex"), (0, 1, 2), (1, -1), (1, 3, 5, 10, 20, 60)):
            if anchor == "ann": t, s = at + (0, 2, 5)[off], as_; k = t < T - 1
            elif anchor == "preex": t, s = e - (3, 8, 15)[off] - 1, es; k = (t >= fi) & (h <= (3, 8, 15)[off])      # exit before ex-date
            else: t, s = e + (0, 2, 5)[off], es; k = t < T - 1
            t, s = t[k], s[k]
            if len(t): V[f"{n} {anchor}{off} side{side} h{h}"] = ((t, s, np.full(len(t), side), ADV[t, s]), h, "o")
    print()
    evaluate("E09", V, "2011-01-01", min_tr=40, note="ex-dates PR Bc, announcements PR An")

def E10():
    x = bc_events(); y = x[x.p.str.contains("DIV")]
    amt = y.p.str.extract(r"R[SE]\.?\s*-?\s*(\d+(?:\.\d+)?)")[0].astype(float); e, s, fi = y.e.to_numpy(), y.s.to_numpy(), y.i.to_numpy()
    yld = (amt.to_numpy() / RAW[np.minimum(fi, e - 1), s]); print("E10 ex-div events", len(e), "with yield>2%", int((yld > .02).sum()))
    V = {}
    for yl, n, side, liq in itertools.product((0, .01, .02, .04), (1, 3, 5, 10, 20, 30), (1, -1), (2e7, 2e8)):
        t = e - n - 1; k = (t >= fi) & (ADV[np.maximum(t, 0), s] >= liq) & ((yld > yl) if yl else True)          # buy n days before, out at last cum close
        V[f"pre n{n} yld{yl} side{side} adv{liq:.0e}"] = ((t[k], s[k], np.full(k.sum(), side), np.nan_to_num(yld[k])), n, "o")
    for yl, off, h, side, liq in itertools.product((0, .01, .02, .04), (0, 1, 5), (1, 3, 5, 10, 20, 40), (1, -1), (2e7, 2e8)):
        t = e + off; k = (t < T - 1) & (ADV[np.minimum(t, T - 1), s] >= liq) & ((yld > yl) if yl else True)
        V[f"post off{off} h{h} yld{yl} side{side} adv{liq:.0e}"] = ((t[k], s[k], np.full(k.sum(), side), np.nan_to_num(yld[k])), h, "o")
    evaluate("E10", V, "2011-01-01", note="no holds across ex-date (panel excludes dividends)")

for n in sys.argv[1:]:
    try: globals()[n]()
    except Exception:
        import traceback; traceback.print_exc()
