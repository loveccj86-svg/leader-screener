"""휴대폰(노키아) vs 아이폰(애플) vs AI(엔비디아) 주기 비교용 일봉 (yfinance, 수정주가) → results_era2/era2_daily.csv"""
from pathlib import Path
import pandas as pd
import yfinance as yf
out = Path(__file__).parent / "results_era2"; out.mkdir(exist_ok=True)
fr = []
for t in ["NOK", "NOKIA.HE", "AAPL", "NVDA", "MSFT", "MSI", "ERIC", "^NDX", "^IXIC", "^GSPC", "^SOX"]:
    try:
        x = yf.Ticker(t).history(start="1980-01-01", auto_adjust=True).reset_index()
        x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
        x["tk"] = t
        fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
        print(t, len(x), x.date.min(), x.date.max())
    except Exception as e:
        print(t, "ERR", e)
pd.concat(fr).to_csv(out / "era2_daily.csv", index=False)
