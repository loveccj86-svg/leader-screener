"""주도주 사전 포착 — 매월 말 시점 '그때 알 수 있던 특징'만으로 1년 뒤 성과를 측정 (확증편향 방지용 전종목 패널).

python leader_predict.py kr|us
출력: results_leaders/predict_{mkt}.csv.gz  (종목×월말 스냅샷)

특징 (t = 월말, 모두 t 이전 정보)
  rs6, rs12      : 6·12개월 종목수익 - 지수수익
  rs6_pct        : 그 달 유니버스 안 rs6 백분위 (0~1)
  from_52h       : 종가 / 52주 고가 - 1
  from_ath       : 종가 / 상장 후 최고가 - 1
  ath20          : 최근 20일 안 역사적 신고가 갱신 여부
  trend          : EMA20 > EMA60 > EMA120 & 종가 > EMA20
  amt20          : 20일 평균 거래대금 (원 / 달러)
  amt_ratio      : 20일 평균 거래대금 / 120일 평균 거래대금
  runup          : 종가 / 직전 250일 최저가
  idx_*          : 지수 상태 — 종가>EMA60, 종가>EMA200(일), 52주 고점 대비 낙폭, 6개월 수익
결과 (t+1 ~ t+252)
  fwd_max  최고가/종가,  fwd_ret 252일 뒤 수익,  fwd_rel 지수 대비,  fwd_mdd 최저가/종가-1
"""
import io
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf

OUT = Path(__file__).parent / "results_leaders"
OUT.mkdir(exist_ok=True)
MKT = sys.argv[1] if len(sys.argv) > 1 else "kr"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}


def universe():
    if MKT == "kr":
        import FinanceDataReader as fdr
        rows = []
        for mkt, suf in [("KOSPI", ".KS"), ("KOSDAQ", ".KQ")]:
            t = fdr.StockListing(mkt)
            col = "Code" if "Code" in t.columns else "Symbol"
            rows += [(c + suf, n) for c, n in zip(t[col], t["Name"]) if str(c).isdigit() and str(c).endswith("0")]
        rows = [(s, n) for s, n in rows if not any(w in n for w in ["스팩", "리츠", "SPAC"])]
        return dict(rows)
    u = {}
    for url in ["https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
                "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
                "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
                "https://en.wikipedia.org/wiki/Nasdaq-100"]:
        try:
            for t in pd.read_html(io.StringIO(requests.get(url, headers=UA, timeout=30).text)):
                sc = next((c for c in ["Symbol", "Ticker"] if c in t.columns), None)
                if sc:
                    nc = next((c for c in ["Security", "Company", "Name"] if c in t.columns), sc)
                    for s, n in zip(t[sc].astype(str), t[nc].astype(str)):
                        u.setdefault(s.replace(".", "-").strip(), n)
                    break
        except Exception as e:  # noqa: BLE001
            print("wiki fail", url, e)
    return u


def bench_frame(t):
    b = yf.Ticker(t).history(start="2007-01-01", auto_adjust=True)
    b.index = b.index.tz_localize(None)
    c = b.Close
    out = pd.DataFrame({"c": c, "e60": c.ewm(span=60, adjust=False).mean(), "e200": c.ewm(span=200, adjust=False).mean(),
                        "h252": c.rolling(252).max()})
    return out


def snapshots(sym, d, B):
    d = d[(d.Open > 0) & (d.Volume > 0)]
    if len(d) < 400:
        return []
    c, h, l, v = (d[k].to_numpy(float) for k in ["Close", "High", "Low", "Volume"])
    n = len(c)
    ret = np.abs(np.diff(c) / c[:-1])
    lim = 0.6 if MKT == "us" else np.where(d.index[1:] < "2015-06-15", 0.155, 0.305)
    bad = np.r_[0, (ret > lim).astype(int)]
    badc = np.cumsum(bad)
    cs = pd.Series(c)
    e20, e60, e120 = (cs.ewm(span=s, adjust=False).mean().to_numpy() for s in (20, 60, 120))
    amt = c * v
    a20 = pd.Series(amt).rolling(20).mean().to_numpy()
    a120 = pd.Series(amt).rolling(120).mean().to_numpy()
    h252 = pd.Series(h).rolling(252).max().to_numpy()
    l250 = pd.Series(l).rolling(250).min().to_numpy()
    ath = np.maximum.accumulate(h)
    ath_new = np.r_[False, h[1:] > ath[:-1]]
    ath20 = pd.Series(ath_new.astype(int)).rolling(20).sum().to_numpy() > 0
    b = B.reindex(d.index).ffill()
    bc = b.c.to_numpy()
    me = d.index.to_series().groupby(d.index.to_period("M")).idxmax()   # 월말 마지막 거래일
    pos = {ts: i for i, ts in enumerate(d.index)}
    rows = []
    for ts in me:
        i = pos[ts]
        if i < 260 or i + 252 >= n:
            continue
        if badc[min(n - 1, i + 252)] - badc[i - 260] > 0:
            continue
        rows.append(dict(
            sym=sym, date=ts.strftime("%Y-%m-%d"),
            rs6=c[i] / c[i - 126] - bc[i] / bc[i - 126], rs12=c[i] / c[i - 252] - bc[i] / bc[i - 252],
            from_52h=c[i] / h252[i] - 1, from_ath=c[i] / ath[i] - 1, ath20=bool(ath20[i]),
            trend=bool(e20[i] > e60[i] > e120[i] and c[i] > e20[i]),
            amt20=a20[i], amt_ratio=a20[i] / a120[i] if a120[i] > 0 else np.nan, runup=c[i] / l250[i],
            idx_e60=bool(bc[i] > b.e60.iloc[i]), idx_e200=bool(bc[i] > b.e200.iloc[i]),
            idx_dd=bc[i] / b.h252.iloc[i] - 1, idx_6m=bc[i] / bc[i - 126] - 1,
            fwd_max=h[i + 1:i + 253].max() / c[i], fwd_ret=c[i + 252] / c[i] - 1,
            fwd_rel=(c[i + 252] / c[i]) - (bc[i + 252] / bc[i]), fwd_mdd=l[i + 1:i + 253].min() / c[i] - 1,
        ))
    return rows


def main():
    u = universe()
    print(MKT, "universe", len(u))
    B = {"kr": {".KS": bench_frame("^KS11"), ".KQ": bench_frame("^KQ11")}, "us": {"": bench_frame("^GSPC")}}[MKT]
    syms = sorted(u)
    rows = []
    for i in range(0, len(syms), 100):
        chunk = syms[i:i + 100]
        for a in range(3):
            try:
                data = yf.download(chunk, start="2008-01-01", auto_adjust=True, group_by="ticker", threads=True, progress=False)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", e); time.sleep(5)
        for s in chunk:
            try:
                d = data[s].dropna(subset=["Close"])
            except KeyError:
                continue
            d.index = pd.to_datetime(d.index).tz_localize(None)
            bf = B[s[-3:]] if MKT == "kr" else B[""]
            rows += snapshots(s, d, bf)
        print(f"{i + len(chunk)}/{len(syms)} rows {len(rows)}")
    df = pd.DataFrame(rows)
    df["name"] = df.sym.map(u)
    df["rs6_pct"] = df.groupby("date").rs6.rank(pct=True)
    df["rs12_pct"] = df.groupby("date").rs12.rank(pct=True)
    df.to_csv(OUT / f"predict_{MKT}.csv.gz", index=False)
    print("saved", len(df))


if __name__ == "__main__":
    main()
