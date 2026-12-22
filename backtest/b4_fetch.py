# 12/22 재수집(엔벨 역사적 신고가 백테스트용)
"""봇4 장기 백테스트용: 국장 전종목 상장 이후 일봉(yfinance, 수정주가) + 이전 역사적 고가.

출력 (backtest/results_b4/):
  px_0..3.parquet  code,date,o,h,l,c,v,athp(전일까지 상장 이후 최고가), 2009-01-01 이후 (pxL_0..9)
  meta.csv         code,name,market,first_date(데이터 시작일)
  idx.parquet      KOSPI/KOSDAQ 지수
"""
from pathlib import Path
import time
import pandas as pd
import yfinance as yf
import FinanceDataReader as fdr

OUT = Path(__file__).parent / "results_b4"
OUT.mkdir(exist_ok=True)
START = "2009-01-01"  # 2010년 이후 기준봉 + EMA·52주 워밍업
NF = 10

k = fdr.StockListing("KRX")
print(k.columns.tolist())
col = "Code" if "Code" in k.columns else "Symbol"
k = k[k["Market"].isin(["KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"])].copy()
k["code"] = k[col].astype(str).str.zfill(6)
k = k[k.code.str.isdigit()]
k["sfx"] = k.Market.map(lambda m: ".KS" if m == "KOSPI" else ".KQ")
k["tk"] = k.code + k.sfx
print("listing", len(k))

frames, first = [], {}


def grab(chunk):
    got = []
    d = yf.download(chunk, period="max", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    for t in chunk:
        try:
            x = d[t].dropna(subset=["Close"]).reset_index()
        except KeyError:
            continue
        if x.empty:
            continue
        x = x.rename(columns={x.columns[0]: "date"})
        x = x[x.Volume > 0]
        if x.empty:
            continue
        x["date"] = pd.to_datetime(x["date"]).dt.tz_localize(None).dt.normalize()
        x = x.sort_values("date")
        x["athp"] = x.High.cummax().shift(1)
        first[t[:6]] = str(x.date.iloc[0].date())
        x = x[x.date >= START]
        out = pd.DataFrame({"code": t[:6], "date": x.date, "o": x.Open, "h": x.High, "l": x.Low,
                            "c": x.Close, "v": x.Volume, "athp": x.athp})
        frames.append(out)
        got.append(t)
    return got


tks = k.tk.tolist()
for i in range(0, len(tks), 100):
    chunk = tks[i:i + 100]
    got = grab(chunk)
    miss = [t for t in chunk if t not in got]
    if miss:
        time.sleep(3)
        got2 = grab(miss)
        miss = [t for t in miss if t not in got2]
    print(i + len(chunk), len(tks), "miss", len(miss), flush=True)

px = pd.concat(frames, ignore_index=True)
for c in ["o", "h", "l", "c", "v", "athp"]:
    px[c] = px[c].astype("float32")
codes = sorted(px.code.unique())
for j in range(NF):
    sub = set(codes[j::NF])
    px[px.code.isin(sub)].to_parquet(OUT / f"pxL_{j}.parquet", index=False)
k["first_date"] = k.code.map(first)
k[["code", "Name", "Market", "first_date"]].rename(columns={"Name": "name", "Market": "market"}).to_csv(
    OUT / "meta.csv", index=False)
ix = []
for t in ["^KS11", "^KQ11"]:
    x = yf.Ticker(t).history(period="max", auto_adjust=True).reset_index()
    x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.normalize()
    x["tk"] = t
    ix.append(x[["tk", "date", "Open", "High", "Low", "Close"]])
pd.concat(ix).to_parquet(OUT / "idx.parquet", index=False)
print("saved", px.code.nunique(), len(px), px.date.min(), px.date.max())
