"""Cache NIFTY/BANKNIFTY futures+options to one parquet."""
import pandas as pd
ROOT = "/home/user/trade/data/nse_full"
C = ["date", "inst", "symbol", "expiry", "strike", "type", "open", "close", "settle"]
d = pd.concat([pd.read_parquet(f"{ROOT}/fo_{y}.parquet", columns=C, filters=[("symbol", "in", ["NIFTY", "BANKNIFTY"])])
               for y in range(2008, 2027)], ignore_index=True)
d.to_parquet(f"{ROOT}/v2_idxopt.parquet", index=False)
print(d.shape)
