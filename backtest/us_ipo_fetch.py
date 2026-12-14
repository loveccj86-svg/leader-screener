"""미국 신규 상장주 데이터 수집 (GitHub Actions에서 실행).

1. Nasdaq IPO 캘린더(월별 priced) 2015-06 ~ 현재 → results_us_ipo/ipo_calendar.csv (실패해도 계속)
2. 현재 상장 종목 목록 (nasdaqtrader 심볼 디렉터리, ETF·테스트 종목 제외) → symbols.csv
3. yfinance 일봉 (2015-06-01~, 수정주가) — 첫 봉이 2015-06-15 이후인 종목만, 상장 후 300봉까지만 저장
   → px.parquet (code,date,o,h,l,c,v)
"""
import io
import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

OUT = Path(__file__).parent / "results_us_ipo"
OUT.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
      "Accept": "application/json, text/plain, */*", "Origin": "https://www.nasdaq.com", "Referer": "https://www.nasdaq.com/"}

# 1) IPO 캘린더
rows = []
for m in pd.period_range("2015-06", pd.Timestamp.today().strftime("%Y-%m"), freq="M"):
    try:
        r = requests.get(f"https://api.nasdaq.com/api/ipo/calendar?date={m}", headers=UA, timeout=20)
        d = (r.json().get("data") or {}).get("priced") or {}
        for x in d.get("rows") or []:
            rows.append({"symbol": x.get("proposedTickerSymbol"), "name": x.get("companyName"), "exchange": x.get("proposedExchange"),
                         "ipo_price": x.get("proposedSharePrice"), "priced_date": x.get("pricedDate"), "deal": x.get("dealStatus")})
    except Exception as e:  # noqa: BLE001
        print("calendar fail", m, e)
    time.sleep(0.3)
cal = pd.DataFrame(rows)
cal.to_csv(OUT / "ipo_calendar.csv", index=False)
print("calendar rows", len(cal))

# 2) 심볼 디렉터리
def sym_dir(url, sym_col):
    t = requests.get(url, headers=UA, timeout=30).text
    df = pd.read_csv(io.StringIO(t), sep="|")
    df = df[~df[sym_col].astype(str).str.startswith("File Creation")]
    return df.rename(columns={sym_col: "symbol", "Security Name": "name"})

a = sym_dir("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt", "Symbol")
a["exchange"] = "NASDAQ"
b = sym_dir("https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt", "ACT Symbol")
b["exchange"] = b["Exchange"].map({"N": "NYSE", "A": "NYSE American", "P": "NYSE Arca", "Z": "BATS", "V": "IEX"})
S = pd.concat([a[["symbol", "name", "exchange", "ETF", "Test Issue"]], b[["symbol", "name", "exchange", "ETF", "Test Issue"]]])
S = S[(S.ETF != "Y") & (S["Test Issue"] != "Y")]
S = S[S.symbol.astype(str).str.fullmatch(r"[A-Z]{1,5}")]
bad = S.name.str.contains(r"Warrant|Unit|Right|Preferred|Depositary Shares? Representing|Notes due|% ", case=False, regex=True)
S = S[~bad].drop_duplicates("symbol")
S.to_csv(OUT / "symbols.csv", index=False)
print("symbols", len(S))

# 3) 일봉
syms = sorted(set(S.symbol))
fr = []
for i in range(0, len(syms), 100):
    chunk = syms[i:i + 100]
    for k in range(3):
        try:
            d = yf.download(chunk, start="2015-06-01", auto_adjust=True, group_by="ticker", threads=True, progress=False)
            break
        except Exception as e:  # noqa: BLE001
            print("dl fail", i, e)
            time.sleep(5)
    else:
        continue
    for s in chunk:
        try:
            x = d[s].dropna(subset=["Close"])
        except Exception:  # noqa: BLE001
            continue
        if not len(x) or x.index[0] < pd.Timestamp("2015-06-15"):
            continue
        x = x.iloc[:300].reset_index()
        x = x.rename(columns={"Date": "date", "Open": "o", "High": "h", "Low": "l", "Close": "c", "Volume": "v"})
        x["code"] = s
        fr.append(x[["code", "date", "o", "h", "l", "c", "v"]])
    print(i, len(fr), flush=True)
    time.sleep(1)
px = pd.concat(fr)
px["date"] = pd.to_datetime(px.date).dt.tz_localize(None)
px.to_parquet(OUT / "px.parquet", index=False)
print("px", px.code.nunique(), len(px))
