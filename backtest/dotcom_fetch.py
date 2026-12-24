"""닷컴버블(1999~2005) 비교용 미국 상장 종목 일봉 수집 (GitHub Actions 전용).

- 대상: 지금 나스닥·NYSE·AMEX에 상장된 전 종목 중 1999-06-30 이전부터 거래된 종목 + 예전 S&P 500 구성 종목
- results_dotcom/px_*.parquet : t(종목), d(날짜), h, l, c(수정주가), v — 1998-01-01~2006-12-31
- results_dotcom/universe_*.csv : 종목, 이름, 거래소, 업종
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
iy = pd.to_numeric(a.ipoyear, errors="coerce")
a = a[iy.isna() | (iy <= 1999)]                       # 상장 연도가 2000년 이후로 적힌 종목은 뺀다
PART, PARTS = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
syms = (sorted(a.symbol) + sorted(old))[PART::PARTS]
print("대상", len(syms), "예전 S&P500", len(old), "조각", PART, PARTS, flush=True)


def one(t):
    """한 종목씩 받는다. 호출 제한에 걸리면 쉬었다가 최대 4번 다시 받는다."""
    for k in range(4):
        try:
            q = yf.Ticker(t).history(start="1998-01-01", end="2007-01-01", auto_adjust=True, raise_errors=True).reset_index()
            break
        except Exception as e:  # noqa: BLE001
            if "Rate" not in type(e).__name__ and "Too Many" not in str(e):
                return None
            time.sleep(20 * (k + 1))
    else:
        limited.append(t)
        return None
    if q.empty or str(q.iloc[0, 0])[:10] > "1999-06-30":
        return None
    q = q.rename(columns={q.columns[0]: "d", "High": "h", "Low": "l", "Close": "c", "Volume": "v"})[["d", "h", "l", "c", "v"]]
    return q.dropna(subset=["c"]).assign(t=t)


fr, limited = [], []
for i, t in enumerate(syms):
    q = one(t)
    if q is not None:
        fr.append(q)
    if i % 200 == 0:
        print(i, len(fr), "제한", len(limited), flush=True)
    time.sleep(0.25)
if not fr:
    sys.exit("받은 종목 없음")
px = pd.concat(fr)
px["d"] = pd.to_datetime(px.d.astype(str).str[:10])
for k in "hlc":
    px[k] = px[k].astype("float32")
px.to_parquet(OUT / f"px_{PART}.parquet", index=False)
a[a.symbol.isin(px.t)][["symbol", "name", "ex", "sector", "industry", "marketCap"]].to_csv(OUT / f"universe_{PART}.csv", index=False)
print("완료", px.t.nunique(), px.shape, "호출 제한으로 못 받음", len(limited), limited[:40])
