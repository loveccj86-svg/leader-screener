"""과거 주도주 탭(past_leaders.json) 전 종목: 상장 이후 일봉 + 현재 상장주식수 + 지수."""
import json
from pathlib import Path
import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_leaders"
L = json.loads((OUT / "past_leaders.json").read_text())["leaders"]
ticks = sorted({x["tk"] for x in L})
frames, shares = [], {}
for i in range(0, len(ticks), 80):
    chunk = ticks[i:i + 80]
    d = yf.download(chunk, period="max", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    for t in chunk:
        try:
            x = d[t].dropna(subset=["Close"]).reset_index()
        except KeyError:
            print("missing", t); continue
        x = x.rename(columns={x.columns[0]: "Date"})[["Date", "Open", "High", "Low", "Close", "Volume"]]
        x["ticker"] = t
        frames.append(x)
    print(i + len(chunk), len(ticks))
for t in ["^KS11", "^KQ11", "^GSPC", "^IXIC"]:
    x = yf.Ticker(t).history(period="max", auto_adjust=True).reset_index()
    x["Date"] = x["Date"].dt.tz_localize(None); x["ticker"] = t
    frames.append(x[["Date", "Open", "High", "Low", "Close", "Volume", "ticker"]])
px = pd.concat(frames)
px["Date"] = pd.to_datetime(px["Date"], utc=True).dt.tz_localize(None).dt.normalize()
px = px[px.Date >= "2004-01-01"]
px.to_csv(OUT / "pl_px.csv.gz", index=False)
# 현재 상장주식수
try:
    import FinanceDataReader as fdr
    k = pd.concat([fdr.StockListing("KOSPI"), fdr.StockListing("KOSDAQ")])
    col = "Code" if "Code" in k.columns else "Symbol"
    sc = next(c for c in ["Stocks", "ListedShares", "Shares"] if c in k.columns)
    kr = dict(zip(k[col].astype(str), k[sc]))
except Exception as e:  # noqa: BLE001
    print("fdr fail", e); kr = {}
for t in ticks:
    if t.endswith((".KS", ".KQ")):
        if t[:6] in kr:
            shares[t] = float(kr[t[:6]]); continue
    try:
        shares[t] = float(yf.Ticker(t).fast_info["shares"])
    except Exception as e:  # noqa: BLE001
        print("shares fail", t, e)
(OUT / "pl_shares.json").write_text(json.dumps(shares))
print("saved", px.ticker.nunique(), "shares", len(shares))
