"""몇 종목만 60분봉(1년)·5분봉(60일)을 시간외 포함으로 받는다. 종목은 TKS 를 고치면 다시 실행된다.
results_pick_us/m60.csv.gz, m5.csv.gz, d1.csv.gz (시각은 UTC)"""
import time
from pathlib import Path
import pandas as pd
import yfinance as yf

TKS = """GOOGL MSFT NVDA TSLA MU AMD PLTR PANW INTC ANET AMAT LRCX ISRG WDC VRTX NEM REGN SNDK MNST DASH DDOG MPWR EW FAST KEYS GRMN XYZ VEEV OKTA ODFL RMD TER CPRT TWLO CTSH WST FFIV INCY RDDT SPY QQQ""".split()
OUT = Path(__file__).parent / "results_pick_us"
OUT.mkdir(exist_ok=True)
for name, kw in dict(m60=dict(period="1y", interval="60m", prepost=True),
                     m5=dict(period="60d", interval="5m", prepost=True),
                     d1=dict(period="3y", interval="1d")).items():
    fr = []
    for t in TKS:
        x = yf.Ticker(t).history(auto_adjust=False, **kw)
        if x.empty:
            print(name, t, "없음", flush=True)
            continue
        x.index = x.index.tz_convert("UTC")
        x = x[["Open", "High", "Low", "Close", "Volume"]].round(4)
        x.insert(0, "tk", t)
        fr.append(x)
        print(name, t, len(x), x.index.min(), x.index.max(), flush=True)
        time.sleep(1)
    pd.concat(fr).to_csv(OUT / f"{name}.csv.gz", index_label="t")
