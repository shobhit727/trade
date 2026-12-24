from pathlib import Path
import pandas as pd
import fcntl
F = Path(__file__).parent / "results.csv"
COLS = "id,variant,n_variants,t_train,t_test,net_bps,Rs_per_yr_on_21L_pre_tax,Rs_after_tax,x2cost_Rs,maxDD,gap_loss,corr_with_NIFTY,verdict,note".split(",")
def rec(rows):
    """upsert rows (dicts) keyed on (id, variant)."""
    lock = open(F.parent / "data/results.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    t = pd.read_csv(F) if F.exists() else pd.DataFrame(columns=COLS)
    n = pd.DataFrame(rows).reindex(columns=COLS)
    t = pd.concat([t.astype(object), n.astype(object)]).drop_duplicates(["id", "variant"], keep="last").sort_values(["id", "variant"], kind="stable")
    t.to_csv(F, index=False)
