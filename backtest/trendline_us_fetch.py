"""장기 추세선 하단 종목 찾기용 미국 주가 수집 (GitHub Actions 전용).

- 대상: 시가총액 100억 달러 이상 미국 상장 보통주·ADR(공개 저장소 US-Stock-Symbols) + 지금과 예전의 S&P 500 구성 종목
- results_trend_us/universe.csv : 종목, 이름, 시가총액(달러), 업종
- results_trend_us/w.parquet    : 주봉(금요일 마감 기준, 상장 이후 전체)
- results_trend_us/d.parquet    : 일봉(2021-01-01부터)
- results_trend_us/m.parquet    : 월봉(상장 이후 전체)
가격은 액면분할만 반영하고 배당은 반영하지 않는다(auto_adjust=False).
"""
import io
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf

OUT = Path(__file__).parent / "results_trend_us"
OUT.mkdir(exist_ok=True)
BAD = re.compile(r"preferred|depositary shares? (?:each )?repres|warrant|\bunits?\b|\brights?\b|notes? due|debenture|\bETF\b|\bfund\b|acquisition corp", re.I)


def universe():
    a = pd.concat([pd.DataFrame(requests.get(          # 나스닥 스크리너 목록을 매일 올리는 공개 저장소
        f"https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/{x}/{x}_full_tickers.json", timeout=60).json())
        for x in ("nasdaq", "nyse", "amex")])[["symbol", "name", "marketCap", "sector"]].drop_duplicates("symbol")
    a["mc"] = pd.to_numeric(a.marketCap, errors="coerce")
    a["symbol"] = a.symbol.str.strip().str.replace("/", "-").str.replace(".", "-")
    a = a[~a.symbol.str.contains(r"\^")]
    sp = pd.read_csv(io.StringIO(requests.get(
        "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text))
    sp = set(sp.Symbol.str.replace(".", "-"))
    q = a[((a.mc >= 1e10) & ~a.name.str.contains(BAD)) | a.symbol.isin(sp)].copy()
    q["sp"] = q.symbol.isin(sp)
    print("전체", len(a), "대상", len(q), "S&P500", q.sp.sum(), "빠진 S&P500", sorted(sp - set(q.symbol)))
    h = pd.read_csv(Path(__file__).parent / "results_band/sp500_hist.csv")      # 예전 S&P 500 구성 종목(백테스트 생존편향 줄이기)
    old = {re.sub(r"-\d{6}$", "", k).replace(".", "-") for t in h.tickers for k in t.split(",")} - set(q.symbol)
    o = a[a.symbol.isin(old)].assign(sp=False)
    q = pd.concat([q, o, pd.DataFrame(dict(symbol=sorted(old - set(o.symbol))))])
    print("예전 S&P500 더함", len(old))
    return q[["symbol", "name", "mc", "sector", "sp"]].sort_values("mc", ascending=False)


def grab(syms, W, D, M, pause):
    miss = []
    for i in range(0, len(syms), 40):
        part = syms[i:i + 40]
        try:
            d = yf.download(part, period="max", auto_adjust=False, group_by="ticker", threads=2, progress=False)
        except Exception as e:  # noqa: BLE001
            print("실패", i, e)
            d = pd.DataFrame()
        for t in part:
            try:
                x = d[t].dropna(subset=["Close"])
            except KeyError:
                x = pd.DataFrame()
            if x.empty:
                miss.append(t)
                continue
            x = x[["Open", "High", "Low", "Close", "Volume"]].copy()
            if x.index.tz is not None:
                x.index = x.index.tz_localize(None)
            for k in ("Open", "High", "Low"):           # 옛 자료의 0 값은 종가로 채움
                x[k] = x[k].where(x[k] > 0, x.Close)
            x["High"] = x[["Open", "High", "Close"]].max(axis=1)
            x["Low"] = x[["Open", "Low", "Close"]].min(axis=1)
            x["Amount"] = x.Close * x.Volume
            how = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Amount": "sum"}
            w = x.resample("W-FRI").agg(how).dropna()
            M[t] = x.resample("ME").agg(how).dropna()
            W[t], D[t] = w, x[x.index >= "2021-01-01"].drop(columns="Amount")
        print(i, len(W), "못 받음", len(miss), flush=True)
        time.sleep(pause)
    return miss


def dump(P, f):
    a = pd.concat([v.astype("float32").rename_axis("d").reset_index().assign(t=k) for k, v in P.items()], ignore_index=True)
    a["t"] = a.t.astype("category")
    a.to_parquet(OUT / f, compression="zstd", index=False)
    print(f, a.t.nunique(), len(a), a.d.min(), a.d.max(), round((OUT / f).stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    U = universe()
    U.to_csv(OUT / "universe.csv", index=False)
    W, D, M = {}, {}, {}
    miss = grab(list(U.symbol), W, D, M, 8)
    for _ in range(3):                                  # 접속 제한에 걸린 종목은 쉬었다가 다시
        if not miss:
            break
        time.sleep(90)
        miss = grab(miss, W, D, M, 20)
    dump(W, "w.parquet")
    dump(D, "d.parquet")
    dump(M, "m.parquet")
    print("못 받은 종목", miss)
    sys.exit(0 if len(W) > 500 else 1)
