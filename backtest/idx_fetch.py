"""지수·비트코인 전체 일봉 (yfinance) → results_idx/idx_daily.csv"""
from pathlib import Path
import pandas as pd
import yfinance as yf
out = Path(__file__).parent / "results_idx"; out.mkdir(exist_ok=True)
fr = []
for t in ["^IXIC", "^NDX", "^GSPC", "^SOX", "BTC-USD", "^KS11", "^KQ11"]:
    x = yf.Ticker(t).history(period="max", auto_adjust=False).reset_index()
    x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
    x["tk"] = t
    fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
    print(t, len(x), x.date.min(), x.date.max())
pd.concat(fr).to_csv(out / "idx_daily.csv", index=False)
