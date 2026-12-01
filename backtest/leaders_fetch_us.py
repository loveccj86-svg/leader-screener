"""미국 주도주(스캔 통과) 종목 전체 일봉 + S&P500/나스닥 지수 저장."""
from pathlib import Path
import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_leaders"
ok = pd.read_csv(OUT / "us_scan_leaders.csv")
ok = ok[(ok.months >= 6) & (ok.bad_days == 0)]
ticks = sorted(set(ok.ticker))
frames = []
for i in range(0, len(ticks), 100):
    chunk = ticks[i:i + 100]
    d = yf.download(chunk, period="max", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    for t in chunk:
        try:
            x = d[t].dropna(subset=["Close"]).reset_index()
        except KeyError:
            continue
        x = x.rename(columns={x.columns[0]: "Date"})[["Date", "Open", "High", "Low", "Close", "Volume"]]
        x["ticker"] = t
        frames.append(x)
    print(i + len(chunk), len(ticks))
for t in ["^GSPC", "^IXIC"]:
    x = yf.Ticker(t).history(period="max", auto_adjust=True).reset_index()
    x["Date"] = x["Date"].dt.tz_localize(None)
    x["ticker"] = t
    frames.append(x[["Date", "Open", "High", "Low", "Close", "Volume", "ticker"]])
px = pd.concat(frames)
px["Date"] = pd.to_datetime(px["Date"]).dt.tz_localize(None) if hasattr(pd.to_datetime(px["Date"]).dt, "tz") and pd.to_datetime(px["Date"]).dt.tz is not None else pd.to_datetime(px["Date"])
px = px[px.Date >= "2005-01-01"]
px.to_csv(OUT / "us_leaders_px.csv.gz", index=False)
ok.to_csv(OUT / "us_leaders_set.csv", index=False, encoding="utf-8-sig")
print("saved", px.ticker.nunique())
