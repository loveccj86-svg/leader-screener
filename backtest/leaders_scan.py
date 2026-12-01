"""전종목(현재 상장) 2009년 이후 — 2년 안에 5배 이상 & 지수 대비 4배 이상 오른 구간 스캔.

- 주봉(금요일) 기준으로 저점 후보마다 이후 104주 안 최고가를 찾아 배수 계산, 겹치지 않는 구간을 큰 것부터 최대 3개
- 같은 기간 지수(코스피 .KS / 코스닥 .KQ) 배수로 나눈 상대배수
- 고점 직전 20거래일 거래대금 중위수 >= MIN_AMT (잡주 제외)
- 구간 안에 가격제한폭(2015.6 전 15%, 후 30%) 초과 일간 변동이 있으면 데이터 오류 의심으로 제외 (상장 첫 5일 제외)
"""
import io
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, str(Path(__file__).parent))
OUT = Path(__file__).parent / "results_leaders"
OUT.mkdir(exist_ok=True)
MULT, REL, WEEKS, MIN_AMT = 5.0, 4.0, 104, 100e8
LIMIT_FN = None   # None이면 한국 가격제한폭, 함수면 날짜 배열 → 한도


def universe():
    import FinanceDataReader as fdr
    rows = []
    for mkt, suf in [("KOSPI", ".KS"), ("KOSDAQ", ".KQ")]:
        t = fdr.StockListing(mkt)
        col = "Code" if "Code" in t.columns else "Symbol"
        rows += [(c, n, suf) for c, n in zip(t[col], t["Name"])]
    u = pd.DataFrame(rows, columns=["code", "name", "suf"]).drop_duplicates("code")
    u = u[u.code.str.fullmatch(r"\d{5}0")]                       # 보통주만
    u = u[~u.name.str.contains("스팩|SPAC|리츠|ETN|KODEX|TIGER", regex=True)]
    return u


def episodes(d, bench):
    w = d.resample("W-FRI").agg({"Low": "min", "High": "max"}).dropna()
    if len(w) < 30:
        return []
    lo, hi = w.Low.to_numpy(), w.High.to_numpy()
    n = len(w)
    used = np.zeros(n, bool)
    out = []
    for _ in range(3):
        best, bi, bj = 0, None, None
        for i in range(n):
            if used[i] or lo[i] <= 0:
                continue
            j_end = min(n, i + WEEKS + 1)
            seg = hi[i + 1:j_end]
            if not len(seg):
                continue
            k = int(np.argmax(seg))
            j = i + 1 + k
            if used[i:j + 1].any():
                # 겹치면 겹치기 전까지만
                stop = i + 1 + int(np.argmax(used[i + 1:j_end])) if used[i + 1:j_end].any() else j_end
                seg = hi[i + 1:stop]
                if not len(seg):
                    continue
                k = int(np.argmax(seg)); j = i + 1 + k
            m = hi[j] / lo[i]
            if m > best:
                best, bi, bj = m, i, j
        if bi is None or best < MULT:
            break
        used[bi:bj + 1] = True
        t0, t1 = w.index[bi], w.index[bj]
        dd = d[(d.index >= t0 - pd.Timedelta(days=6)) & (d.index <= t1)]
        tr_day, pk_day = dd.Low.idxmin(), dd.High.idxmax()
        b = bench.Close
        bm = b.asof(pk_day) / b.asof(tr_day)
        amt = (d.Close * d.Volume)
        pre = amt[(amt.index <= pk_day)].tail(20).median()
        seg = d[(d.index >= tr_day) & (d.index <= pk_day)]
        ret = seg.Close.pct_change().abs()
        lim = LIMIT_FN(seg.index) if LIMIT_FN else np.where(seg.index < "2015-06-15", 0.155, 0.305)
        first = d.index[min(5, len(d) - 1)]
        bad = int(((ret > lim) & (seg.index > first)).sum())
        out.append(dict(trough=str(tr_day.date()), peak=str(pk_day.date()),
                        months=round((pk_day - tr_day).days / 30.4, 1),
                        mult=round(float(best), 2), bench_mult=round(float(bm), 2), rel=round(float(best / bm), 2),
                        amt_eok=round(float(pre) / 1e8), bad_days=bad))
    return out


def main():
    u = universe()
    print("universe", len(u))
    bench = {s: yf.Ticker(t).history(start="2008-06-01", auto_adjust=True) for s, t in [(".KS", "^KS11"), (".KQ", "^KQ11")]}
    for v in bench.values():
        v.index = v.index.tz_localize(None)
    syms = [c + s for c, s in zip(u.code, u.suf)]
    names = dict(zip(syms, u.name))
    rows = []
    for i in range(0, len(syms), 100):
        chunk = syms[i:i + 100]
        for attempt in range(3):
            try:
                data = yf.download(chunk, start="2009-01-01", auto_adjust=True, group_by="ticker",
                                   threads=True, progress=False)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", e); time.sleep(5)
        for s in chunk:
            try:
                d = data[s].dropna(subset=["Close"])
            except KeyError:
                continue
            d = d[(d.Open > 0) & (d.Volume > 0)]
            if len(d) < 150:
                continue
            d.index = pd.to_datetime(d.index).tz_localize(None)
            for ep in episodes(d, bench[s[-3:]]):
                rows.append(dict(ticker=s, name=names[s], **ep))
        print(f"{i + len(chunk)}/{len(syms)} episodes {len(rows)}")
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "scan_all.csv", index=False, encoding="utf-8-sig")
    ok = df[(df.rel >= REL) & (df.amt_eok >= MIN_AMT / 1e8) & (df.bad_days == 0)].sort_values("trough")
    ok.to_csv(OUT / "scan_leaders.csv", index=False, encoding="utf-8-sig")
    print("passed", len(ok))


if __name__ == "__main__":
    main()
