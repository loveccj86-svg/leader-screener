"""닷컴버블(1999~2005) 비교용 미국 상장 종목 일봉 수집 (GitHub Actions 전용).

- 대상: 지금 나스닥·NYSE·AMEX에 상장된 전 종목 중 1999-06-30 이전부터 거래된 종목 + 예전 S&P 500 구성 종목
- results_dotcom/px.parquet : t(종목), d(날짜), h, l, c(수정주가), v — 1998-01-01~2006-12-31
- results_dotcom/universe.csv : 종목, 이름, 거래소, 업종
한계: 상장폐지·인수된 종목은 야후에 없어 빠진다(생존편향).
"""
import io
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

OUT = Path(__file__).parent / "results_dotcom"
OUT.mkdir(exist_ok=True)
BAD = re.compile(r"preferred|warrant|\bunits?\b|\brights?\b|notes? due|debenture|\bETF\b|acquisition corp", re.I)
U = "https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/{0}/{0}_full_tickers.json"

a = pd.concat([pd.DataFrame(requests.get(U.format(x), timeout=60).json()).assign(ex=x) for x in ("nasdaq", "nyse", "amex")])
a["symbol"] = a.symbol.str.strip().str.replace("/", "-").str.replace(".", "-")
a = a[~a.symbol.str.contains(r"\^") & ~a.name.str.contains(BAD)].drop_duplicates("symbol")
h = pd.read_csv(Path(__file__).parent / "results_band/sp500_hist.csv")
h = h[(h.date >= "1999-01-01") & (h.date <= "2003-12-31")]
old = {re.sub(r"-\d{6}$", "", k).replace(".", "-") for t in h.tickers for k in t.split(",")} - set(a.symbol)
syms = sorted(a.symbol) + sorted(old)
print("대상", len(syms), "예전 S&P500 추가", len(old), flush=True)


def grab(part):
    x = yf.download(part, start="1998-01-01", end="2007-01-01", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    fr = []
    for t in part:
        try:
            q = x[t].dropna(subset=["Close"]).reset_index()
        except KeyError:
            continue
        if q.empty or str(q.iloc[0, 0])[:10] > "1999-06-30":
            continue
        q = q.rename(columns={q.columns[0]: "d", "High": "h", "Low": "l", "Close": "c", "Volume": "v"})[["d", "h", "l", "c", "v"]]
        fr.append(q.assign(t=t))
    return fr


fr = []
for i in range(0, len(syms), 100):
    try:
        fr += grab(syms[i:i + 100])
    except Exception as e:  # noqa: BLE001
        print("실패", i, e)
    if i % 1000 == 0:
        print(i, len(fr), flush=True)
    time.sleep(1)
if not fr:
    sys.exit("받은 종목 없음")
px = pd.concat(fr)
px["d"] = pd.to_datetime(px.d).dt.tz_localize(None)
for k in "hlc":
    px[k] = px[k].astype("float32")
px.to_parquet(OUT / "px.parquet", index=False)
a[a.symbol.isin(px.t)][["symbol", "name", "ex", "sector", "industry", "marketCap"]].to_csv(OUT / "universe.csv", index=False)
print("완료", px.t.nunique(), px.shape)
