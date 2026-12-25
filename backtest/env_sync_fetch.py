"""엔벨로프 반등 종목 화면용: 미국 종목·지수의 최근 두 달 일봉만 받아 results_band 일봉 뒤에 이어 붙인다.
- results_env_sync/us_tail.parquet : tk,t,Open,High,Low,Close,Volume (수정주가)
- results_env_sync/idx_tail.csv    : 지수 4개"""
import glob
from pathlib import Path
import pandas as pd
import yfinance as yf

B = Path(__file__).parent
OUT = B / "results_env_sync"; OUT.mkdir(exist_ok=True)
tk = set()
for f in glob.glob(str(B / "results_band/d_*.parquet")):
    x = pd.read_parquet(f, columns=["tk", "t"]).groupby("tk", observed=True).t.max()
    tk |= set(x[x >= "2026-12-14"].index.astype(str))
tk |= {t for t in pd.read_csv(B / "results_env/px_US.csv.gz", usecols=["tk"]).tk.unique() if not t.startswith("^")}
tk = sorted(tk)


def grab(tks):
    fr = []
    for i in range(0, len(tks), 80):
        p = tks[i:i + 80]
        d = yf.download(p, group_by="ticker", threads=4, progress=False, period="2mo", interval="1d", auto_adjust=True)
        for t in p:
            try:
                y = d[t].dropna(subset=["Close"])[["Open", "High", "Low", "Close", "Volume"]].reset_index()
            except KeyError:
                continue
            if len(y):
                y.columns = ["t", "Open", "High", "Low", "Close", "Volume"]; y.insert(0, "tk", t); fr.append(y)
    return pd.concat(fr, ignore_index=True)


a = grab(tk)
miss = sorted(set(tk) - set(a.tk))
if miss:
    a = pd.concat([a, grab(miss)], ignore_index=True)
a["t"] = pd.to_datetime(a.t).dt.tz_localize(None)
a.to_parquet(OUT / "us_tail.parquet", index=False)
grab(["^GSPC", "^IXIC", "^KS11", "^KQ11"]).to_csv(OUT / "idx_tail.csv", index=False)
print(len(tk), a.tk.nunique(), a.t.max(), sorted(set(tk) - set(a.tk)))
