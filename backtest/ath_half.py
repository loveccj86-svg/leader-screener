"""역사적 신고가 갱신 종목이 고점 대비 -50% 이상 빠졌을 때 어디서 반등하나 — 국장 전종목 2015~2026 (yfinance 수정주가).

사이클: 역사적 신고가(상장 후 최고가) 첫 갱신일 → 이후 최고점(peak) → 저가가 peak×0.5 이하로 처음 내려간 날 = 이벤트.
         이벤트 후에는 다시 역사적 신고가가 나와야 재무장.
거래대금: 신고가 첫 갱신 전 60일 평균 대비, 갱신일~고점 사이 평균·최대 (억, 거래량×평균가 근사)
반등 위치: 이벤트 후 250일 안 최저점(바닥)의 고점 대비 위치, 바닥 후 60일 최대 반등
레벨 매수: 고점 대비 -50/-55/-60/-65/-70/-75% 첫 터치 시 그 가격 매수 → +20% 익절 / -15% 종가 손절 / 60일 종가
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import ema  # noqa: E402

R = Path(__file__).parent / "results_b4"
LV = (0.50, 0.55, 0.60, 0.65, 0.70, 0.75)
COST = 0.0023


def trade(o, h, l, c, j, ent, tp=0.20, sl=0.15, hold=60):
    n = len(c)
    for i in range(j + 1, min(n, j + 1 + hold)):
        if c[i] <= ent * (1 - sl):
            return c[i] / ent - 1 - COST, i - j, "SL"
        if h[i] >= ent * (1 + tp):
            return max(o[i], ent * (1 + tp)) / ent - 1 - COST, i - j, "TP"
    i = min(n - 1, j + hold)
    if i <= j:
        return None
    return c[i] / ent - 1 - COST, i - j, "TIME" if i < n - 1 else "OPEN"


def main():
    px = pd.concat([pd.read_parquet(R / f"pxL_{j}.parquet") for j in range(10)]).sort_values(["code", "date"])
    meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
    meta = meta[~meta.name.str.contains(r"우$|우B$|우\(|스팩|리츠", regex=True, na=False)]
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    mk = dict(zip(meta.code, meta.market))
    names = dict(zip(meta.code, meta.name))
    ix = pd.read_parquet(R / "idx.parquet")
    IX = {}
    for tk, x in ix.groupby("tk"):
        s = x.sort_values("date").set_index("date").Close
        IX[tk] = pd.DataFrame({"a60": s > s.ewm(span=60, adjust=False).mean(), "dd": s / s.rolling(250, min_periods=200).max() - 1})
    px = px[px.code.isin(first)]
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    ev, tr = [], []
    for code, x in px.groupby("code", sort=False):
        if len(x) < 300:
            continue
        o, h, l, c, amt, athp = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "amt", "athp"])
        d = x.date.to_numpy()
        n = len(c)
        kj = (pd.Series(h).rolling(120, 120).max() + pd.Series(l).rolling(120, 120).min()).to_numpy() / 2
        e240 = ema(c, 240)
        e60 = ema(c, 60)
        lo250 = pd.Series(l).rolling(250, 120).min().to_numpy()
        a60 = pd.Series(amt).rolling(60, 20).mean().to_numpy()
        a20 = pd.Series(amt).rolling(20, 10).mean().to_numpy()
        tk = "^KS11" if mk.get(code) == "KOSPI" else "^KQ11"
        cyc = None
        i = 1
        while i < n:
            dt = pd.Timestamp(d[i])
            if cyc is None:
                if h[i] >= athp[i] and np.isfinite(athp[i]) and dt.year >= 2015 and dt - first[code] >= pd.Timedelta(days=365):
                    cyc = dict(s=i, pk=h[i], pi=i)
            else:
                if h[i] > cyc["pk"]:
                    cyc["pk"], cyc["pi"] = h[i], i
                elif l[i] <= cyc["pk"] * 0.5:
                    s, pk, pi, t = cyc["s"], cyc["pk"], cyc["pi"], i
                    pre = a60[s - 1] if s > 0 else np.nan
                    dur = amt[s:pi + 1]
                    end = min(n, t + 250)
                    tb = t + int(np.argmin(l[t:end]))
                    trough = l[tb] / pk - 1
                    reb = h[tb:min(n, tb + 61)].max() / l[tb] - 1
                    g = IX[tk].asof(dt)
                    e = dict(code=code, name=names.get(code), mkt=mk.get(code), ath_date=str(d[s])[:10], peak_date=str(d[pi])[:10],
                             hit_date=str(d[t])[:10], yr=dt.year, days_s2p=pi - s, days_p2h=t - pi,
                             runup=pk / lo250[s] if lo250[s] > 0 else np.nan,
                             amt_pre=pre, amt_dur=dur.mean(), amt_max=dur.max(), amt_ratio=dur.mean() / pre if pre > 0 else np.nan,
                             amt_hit20=a20[t] / dur.mean() if dur.mean() > 0 else np.nan,
                             trough_dd=trough, trough_days=tb - t, reb60=reb, closed=end - t >= 250,
                             kj_hit=kj[t] / pk - 1 if np.isfinite(kj[t]) else np.nan,
                             e240_hit=e240[t] / pk - 1 if np.isfinite(e240[t]) else np.nan,
                             ix_a60=bool(g.a60) if g is not None else None, ix_dd=float(g.dd) if g is not None else np.nan)
                    ev.append(e)
                    # 레벨별 매수
                    for L in LV:
                        lv = pk * (1 - L)
                        for j in range(t, min(n, t + 250)):
                            if h[j] > pk:  # 신고가 재갱신 시 중단
                                break
                            if l[j] <= lv:
                                ent = min(o[j], lv)
                                r = trade(o, h, l, c, j, ent)
                                if r:
                                    near_kj = bool(np.isfinite(kj[j - 1]) and abs(ent / kj[j - 1] - 1) <= 0.05)
                                    tr.append(dict(code=code, hit_date=e["hit_date"], yr=e["yr"], L=L, ret=r[0], days=r[1], last=r[2],
                                                   kj_rel=ent / kj[j - 1] - 1 if np.isfinite(kj[j - 1]) else np.nan, near_kj=near_kj,
                                                   e240_rel=ent / e240[j - 1] - 1 if np.isfinite(e240[j - 1]) else np.nan,
                                                   e60_rel=ent / e60[j - 1] - 1 if np.isfinite(e60[j - 1]) else np.nan,
                                                   vdry=a20[j - 1] / e["amt_dur"] if e["amt_dur"] > 0 else np.nan,
                                                   days_from_peak=j - pi, mae=l[j:min(n, j + 61)].min() / ent - 1))
                                break
                    cyc = None
            i += 1
    E = pd.DataFrame(ev)
    T = pd.DataFrame(tr).merge(E[["code", "hit_date", "runup", "amt_ratio", "amt_dur", "days_p2h", "days_s2p", "ix_a60", "ix_dd", "mkt"]], on=["code", "hit_date"])
    E.to_csv(R / "ath_half_events.csv", index=False)
    T.to_csv(R / "ath_half_trades.csv", index=False)
    print(len(E), len(T))


if __name__ == "__main__":
    main()
