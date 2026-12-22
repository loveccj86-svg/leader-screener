"""미국 연도별 주도주(2010~) + 신규상장주 −85% 후보 일봉 수집 (GitHub Actions 전용).

확정 타점(엔벨 20-20 / 고점 −50%·−55% 분할 / 신규상장 −85% 5분할)을 미국에서 국내와 같은 틀로 재보기 위한 자료.
- 대상 후보: 지금 상장된 미국 보통주(results_us_ipo/symbols.csv) + 2009년 이후 S&P500 구성 종목(야후에 남은 것)
- usl_yr.csv.gz : 종목×연도 저점→고점 상승률, 20일 평균 거래대금 최고, 하루 최대 변동
- usl_px.parquet: 연도별 상승률 상위 후보 일봉 전체
- usl_ipo.csv / usl_ipo_px.parquet: 첫 봉이 2008-07 이후이고 250봉 안에 고점 −50%를 찍은 뒤 −85%까지 간 종목
한계: 야후에는 상장폐지 종목이 거의 없어 국내 자료(상장폐지 포함)보다 결과가 좋게 나올 수 있다.
"""
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

B = Path(__file__).parent
OUT = B / "results_usl"
OUT.mkdir(exist_ok=True)

S = pd.read_csv(B / "results_us_ipo/symbols.csv", dtype=str, keep_default_na=False)
hist = pd.read_csv(B / "results_band/sp500_hist.csv")
sp = set()
for t in hist[hist.date >= "2009-01-01"].tickers:
    sp |= {re.sub(r"-\d{6}$", "", k).replace(".", "-") for k in t.split(",")}
spac = set(S[S.name.str.contains(r"Acquisition|SPAC|Merger Corp|Blank Check", case=False)].symbol)
syms = sorted((set(S.symbol) | sp) - spac)
print("대상", len(syms), "스팩 제외", len(spac))
# 2차: 첫 실행에서 야후 접속 제한에 걸린 종목만, 한 실행기에서 천천히(40개마다 25초 쉼) 다시 받는다
OLD = pd.read_csv(OUT / "usl_yr.csv.gz")
have = set(OLD.t)
syms = [t for t in (OUT / "missing.txt").read_text().split() if t not in have]
print("다시 받을 종목", len(syms))

yr, px, ipo, ipx = [], {}, [], {}
fail = []


def work(t, x):
    x = x[(x.Close > 0) & (x.Open > 0) & (x.Volume > 0)]
    if len(x) < 25:
        return
    ix = x.index.tz_localize(None) if x.index.tz is not None else x.index
    o, h, l, c, v = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume"))
    h = np.maximum.reduce([h, o, c]); l = np.minimum.reduce([l, o, c])
    amt = c * v
    y = ix.year.to_numpy()
    m20 = pd.Series(amt).rolling(20, min_periods=10).mean().to_numpy()
    for Y in range(2010, 2027):
        i = np.where(y == Y)[0]
        if len(i) < 20:
            continue
        s = max(0, i[0] - 1)
        z = c[s:i[-1] + 1]
        r = z / np.minimum.accumulate(z)
        k = int(r.argmax())
        yr.append((Y, t, r[k] - 1, str(ix[s + int(z[:k + 1].argmin())].date()), str(ix[s + k].date()), z[-1] / z[0] - 1,
                   np.nanmax(m20[i]) / 1e6 if np.isfinite(m20[i]).any() else 0, np.max(z[1:] / z[:-1]), i[0] == 0))
    fr = pd.DataFrame(dict(d=ix, o=o, h=h, l=l, c=c, v=v)).astype({k: "float32" for k in "ohlcv"})
    px[t] = fr
    if ix[0] >= pd.Timestamp("2008-07-01"):          # 신규상장(또는 분사·스팩 합병) 후보
        pk, ipk, hit = h[0], 0, None
        for i in range(1, min(len(c), 250)):
            if l[i] <= pk * 0.5:
                hit = i
                break
            if h[i] > pk:
                pk, ipk = h[i], i
        if hit is None:
            return
        for j in range(hit, len(c)):
            if h[j] > pk:
                return
            if l[j] <= pk * 0.15:
                ipo.append((t, str(ix[0].date()), str(ix[ipk].date()), str(ix[hit].date()), str(ix[j].date())))
                ipx[t] = fr
                return


for i in range(0, len(syms), 40):
    part = syms[i:i + 40]
    d = None
    for k in range(3):
        try:
            d = yf.download(part, start="2008-01-01", auto_adjust=True, group_by="ticker", threads=2, progress=False)
            break
        except Exception as e:  # noqa: BLE001
            print("실패", i, e); time.sleep(10)
    if d is None:
        fail += part
        continue
    for t in part:
        try:
            x = d[t].dropna(subset=["Close"])
        except KeyError:
            x = pd.DataFrame()
        if x.empty:
            fail.append(t)
            continue
        work(t, x)
    print(i, len(px), "못 받음", len(fail), flush=True)
    time.sleep(25)

Y = pd.DataFrame(yr, columns="Y t run lo hi ret amt mx new".split())
Y = pd.concat([OLD, Y], ignore_index=True)
Y.to_csv(OUT / "usl_yr.csv.gz", index=False)
Y["ark"] = Y.groupby("Y").amt.rank(ascending=False)
Y["N"] = Y.groupby("Y").t.transform("count")
q = Y[Y.ark <= .3 * Y.N]
keep = set()
for _, g in q.groupby("Y"):
    keep |= set(g[g.ark <= 200].nlargest(25, "run").t) | set(g[g.ark > 200].nlargest(45, "run").t)
keep |= {"SPY", "QQQ"} & set(px)


def dump(P, f):
    a = pd.concat([v.assign(t=k) for k, v in P.items()], ignore_index=True)
    a["t"] = a.t.astype("category")
    a.to_parquet(OUT / f, compression="zstd", index=False)
    print(f, a.t.nunique(), len(a), round((OUT / f).stat().st_size / 1e6, 1), "MB")


dump({k: px[k] for k in sorted(keep & set(px))}, "usl_px2.parquet")
pd.DataFrame(ipo, columns="t first peak hit50 hit85".split()).to_csv(OUT / "usl_ipo2.csv", index=False)
dump(ipx, "usl_ipo_px2.parquet")
print("못 받은 종목", len(fail), " ".join(fail))
sys.exit(0 if len(px) > 500 else 1)
