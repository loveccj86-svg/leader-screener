"""아이폰 이후 vs 챗GPT 이후 비교용 일봉 (yfinance, 수정주가) → results_era/era_daily.csv"""
from pathlib import Path
import pandas as pd
import yfinance as yf
out = Path(__file__).parent / "results_era"; out.mkdir(exist_ok=True)
fr = []
for t in ["NVDA", "AAPL", "MSFT", "^NDX", "^SOX", "^GSPC", "^IXIC"]:
    x = yf.Ticker(t).history(start="2004-01-01", auto_adjust=True).reset_index()
    x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
    x["tk"] = t
    fr.append(x[["tk", "date", "Close"]])
    print(t, len(x), x.date.min(), x.date.max())
pd.concat(fr).to_csv(out / "era_daily.csv", index=False)
