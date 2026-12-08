"""기준봉 이후 5일선(SMA5) 연속 지지 → 진입, 장중 손절 / 수익 전환 후 추세 홀딩 — 결과값만.

진입: 기준봉 다음날(D+1)부터 N일 연속 종가 ≥ SMA5 이면 D+N 종가 매수 (연속이 깨지면 그 기준봉은 패스)
1단계 손절(장중, 다음날부터): ma5 = 전일 SMA5 이탈 / wlow = 지지 구간 최저가 이탈 / elow = 매수일 저가 이탈
2단계 전환: 종가가 매수가 +X% 이상이면 장중 손절 해제, 이후 홀딩 규칙으로만 청산
홀딩 규칙: c5 = 종가 SMA5 이탈 / c10 = 종가 EMA10 이탈 / c20 = 종가 EMA20 이탈 / tr15·tr25 = 최고 종가 대비 -15·-25% 종가
최대 보유 120거래일, 비용 0.23%
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import ema, COST  # noqa: E402
from b4_engine import stats  # noqa: E402

R = Path(__file__).parent / "results_b4"
MAXH = 120


def sim(o, h, l, c, s5, e10, e20, b, N, stop, X, hold):
    n = len(c)
    j = b + N
    if j >= n - 1:
        return None
    for k in range(b + 1, j + 1):
        if not c[k] >= s5[k]:
            return None
    ent = c[j]
    wlow = l[b + 1:j + 1].min()
    elow = l[j]
    phase2 = X is None
    peak = ent
    for i in range(j + 1, min(n, j + 1 + MAXH)):
        if not phase2:
            lv = {"ma5": s5[i - 1], "wlow": wlow, "elow": elow}[stop]
            if l[i] < lv:
                return min(o[i], lv) / ent - 1 - COST, i - j, "SL", peak / ent - 1
        peak = max(peak, c[i])
        if not phase2 and c[i] >= ent * (1 + X):
            phase2 = True
            continue
        if phase2:
            ex = (hold == "c5" and c[i] < s5[i]) or (hold == "c10" and c[i] < e10[i]) or (hold == "c20" and c[i] < e20[i]) \
                or (hold == "tr15" and c[i] <= peak * 0.85) or (hold == "tr25" and c[i] <= peak * 0.75)
            if ex:
                return c[i] / ent - 1 - COST, i - j, "EXIT", peak / ent - 1
    i = min(n - 1, j + MAXH)
    return c[i] / ent - 1 - COST, i - j, "TIME" if i < n - 1 else "OPEN", peak / ent - 1


def main(stage):
    px = pd.concat([pd.read_parquet(R / f"pxL_{j}.parquet") for j in range(10)]).sort_values(["code", "date"])
    meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    if stage == 1:
        V = [(N, st, X, "c5") for N in (1, 2, 3, 4, 5, 7) for st in ("ma5", "wlow", "elow") for X in (0.10,)]
    else:
        V = [(N, st, X, hd) for N in (3,) for st in ("ma5", "wlow") for X in (None, 0.05, 0.10, 0.20, 0.30)
             for hd in ("c5", "c10", "c20", "tr15", "tr25")]
        V += [(N, "wlow", 0.10, hd) for N in (2, 4, 5) for hd in ("c10", "c20", "tr25")]
    rows = []
    for code, x in px.groupby("code", sort=False):
        if len(x) < 200:
            continue
        o, h, l, c, amt = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "amt"])
        athp = x.athp.to_numpy(float)
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy()
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= 500)
        s5 = pd.Series(c).rolling(5).mean().to_numpy()
        e10, e20 = ema(c, 10), ema(c, 20)
        last_b = -99
        for b in np.where(base)[0]:
            if b < 130 or b - last_b <= 5:
                last_b = b if b - last_b <= 5 else last_b
                continue
            if code in first and pd.Timestamp(d[b]) - first[code] < pd.Timedelta(days=180):
                continue
            last_b = b
            ath = bool(h[b] >= athp[b])
            for N, st, X, hd in V:
                r = sim(o, h, l, c, s5, e10, e20, b, N, st, X, hd)
                if r:
                    rows.append((code, d[b], d[b][:4], ath, amt[b], N, st, -1 if X is None else X, hd, *r))
    T = pd.DataFrame(rows, columns=["code", "date", "yr", "ath", "amt", "N", "stop", "X", "hold", "ret", "days", "last", "mfe"])
    T.to_csv(R / f"ma5_stage{stage}.csv.gz", index=False)
    return T


def summ(T, keys):
    def S(y):
        s = stats(y.ret)
        r = y.ret.sort_values(ascending=False)
        top = r.head(max(1, len(r) // 10)).sum() / r[r > 0].sum() if (r > 0).any() else np.nan
        yp = y.groupby("yr").ret.apply(lambda q: q[q > 0].sum() / max(-q[q <= 0].sum(), 1e-9))
        return pd.Series(dict(n=s["n"], win=s["win"], avg=s["avg"], med=s["med"], aw=s["aw"], al=s["al"], pf=s["pf"],
                              p30=(y.ret >= .3).mean(), p50=(y.ret >= .5).mean(), p100=(y.ret >= 1).mean(), mx=y.ret.max(),
                              top10=top, days=y.days.mean(), yrs=(yp > 1).sum()))
    return T.groupby(keys).apply(S)


if __name__ == "__main__":
    st = int(sys.argv[1])
    T = main(st)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    print(summ(T, ["N", "stop", "X", "hold"]).round(3).to_string())
