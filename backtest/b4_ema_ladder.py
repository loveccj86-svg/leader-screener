"""기준봉 이후 EMA3/5/10 터치 분할매수 + EMA10 이탈 손절(장중/종가) — 신고가 유형별 비교.

매수: 전일 EMA3 → EMA5 → EMA10 값에 지정가 1:1:1 (순서대로, 갭하락이면 시가 체결), 첫 체결은 기준봉 후 20일 이내
손절: intraday = 장중 저가가 (전일 EMA10 × (1-buf)) 아래 → 그 가격(갭이면 시가) / close = 종가 < 당일 EMA10 → 종가
익절: 평단 +TP 지정가 (체결 다음날부터) / 첫 체결 후 20거래일 종가
같은 날 매수와 손절이 겹치면 매수 후 손절까지 반영(보수적)
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import load, ema, COST  # noqa: E402
from b4_engine import stats  # noqa: E402

R = Path(__file__).parent / "results_b4"
WIN, HOLD = 20, 20


def sim(o, h, l, c, e, b, mode, buf, tp, levels=(3, 5, 10), stop_p=10):
    n = len(c)
    qty = cost = 0.0
    k = 0
    first = None
    last_fill = -1
    for i in range(b + 1, n):
        if first is None and i - b > WIN:
            return None
        if qty > 0 and tp and last_fill < i:
            avg = cost / qty
            lv = e[stop_p][i - 1] * (1 - buf)
            stopped_open = mode == "intraday" and o[i] < lv
            if not stopped_open and h[i] >= avg * (1 + tp):
                return dict(ret=max(o[i], avg * (1 + tp)) / avg - 1 - COST, n=k, last="TP", first=first, i=i)
        while k < len(levels):
            lim = e[levels[k]][i - 1]
            if not np.isfinite(lim) or l[i] > lim:
                break
            px = min(o[i], lim)
            qty += 1 / px
            cost += 1
            k += 1
            first = i if first is None else first
            last_fill = i
        if qty > 0:
            avg = cost / qty
            if mode == "intraday":
                lv = e[stop_p][i - 1] * (1 - buf)
                if l[i] < lv:
                    return dict(ret=min(o[i], lv) / avg - 1 - COST, n=k, last="SL", first=first, i=i)
            else:
                if c[i] < e[stop_p][i] * (1 - buf):
                    return dict(ret=c[i] / avg - 1 - COST, n=k, last="SL", first=first, i=i)
            if i - first >= HOLD:
                return dict(ret=c[i] / avg - 1 - COST, n=k, last="TIME", first=first, i=i)
    return None


def main():
    px, meta = load()
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    V = [(m, b_, tp) for m, b_ in [("intraday", 0.0), ("intraday", 0.02), ("close", 0.0)] for tp in (0.05, 0.10, 0.15, None)]
    rows = []
    for code, x in px.groupby("code", sort=False):
        if len(x) < 200:
            continue
        o, h, l, c, amt = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "amt"])
        athp = x.athp.to_numpy(float)
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy()
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= 500)
        e = {p: ema(c, p) for p in (3, 5, 10, 20)}
        hi250 = pd.Series(h).shift(1).rolling(250, min_periods=200).max().to_numpy()
        last_b = -99
        for b in np.where(base)[0]:
            if b < 130 or b + 2 >= len(c) or b - last_b <= 5:
                last_b = b if b - last_b <= 5 else last_b
                continue
            if code in first and pd.Timestamp(d[b]) - first[code] < pd.Timedelta(days=180):
                continue
            last_b = b
            typ = "역사적 신고가" if h[b] >= athp[b] else ("52주 신고가" if h[b] >= hi250[b] else "신고가 아님")
            for m, bf, tp in V:
                r = sim(o, h, l, c, e, b, m, bf, tp)
                if r:
                    rows.append(dict(code=code, date=d[b], yr=d[b][:4], typ=typ, mode=m, buf=bf, tp=tp if tp else 0,
                                     ret=r["ret"], n=r["n"], last=r["last"], hold=r["i"] - r["first"]))
    T = pd.DataFrame(rows)
    T.to_csv(R / "ema_ladder.csv.gz", index=False)
    print(len(T))


if __name__ == "__main__":
    main()
