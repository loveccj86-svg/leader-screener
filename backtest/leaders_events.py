"""주도주(스캔 통과 종목) — 역사적 신고가 이후 첫 이탈 이벤트 스터디.

이벤트 (신고가 갱신 후, 다음 신고가 전까지 선마다 첫 1회):
  KJ_T : 일목 기준선(120) 장중 하향이탈  — 전일 기준선을 지정가로, 체결가 min(시가, 레벨)
  KJ_C : 일목 기준선(120) 종가 이탈      — 종가 매수
  E20_C: EMA20 종가 첫 이탈              — 종가 매수
  E60_C: EMA60 종가 첫 이탈              — 종가 매수
  (E20_T, E60_T: 전일 EMA 장중 터치)
역사적 신고가 = 상장 후 최고 고가 갱신 (상장 250거래일 이후부터 인정)
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "results_leaders"
H = [5, 10, 20, 60, 120]


def load():
    px = pd.read_csv(OUT / "leaders_px.csv.gz", parse_dates=["Date"])
    st = pd.read_csv(OUT / "leaders_set.csv")
    return px, st


def prep(d, us=False):
    d = d[(d.Open > 0) & (d.Volume > 0)].sort_values("Date").reset_index(drop=True)
    d["ret"] = d.Close.pct_change()
    lim = 0.6 if us else np.where(d.Date < "2015-06-15", 0.155, 0.305)
    d["bad"] = (d.ret.abs() > lim).astype(int)
    d.loc[:5, "bad"] = 0
    d["kj"] = (d.High.rolling(120).max() + d.Low.rolling(120).min()) / 2
    d["e20"] = d.Close.ewm(span=20, adjust=False).mean()
    d["e60"] = d.Close.ewm(span=60, adjust=False).mean()
    d["vol20"] = d.Volume.rolling(20).mean()
    return d


def events(t, d, idx, episodes):
    n = len(d)
    o, h, l, c = (d[k].to_numpy(float) for k in ["Open", "High", "Low", "Close"])
    kj, e20, e60 = d.kj.to_numpy(), d.e20.to_numpy(), d.e60.to_numpy()
    bad = d.bad.to_numpy()
    dates = d.Date.to_numpy()
    ib = idx.reindex(d.Date).ffill()
    iclose, ie60 = ib.Close.to_numpy(), ib.e60.to_numpy()
    runmax = np.maximum.accumulate(h)
    out = []
    last_ath, ath_px = None, None
    done = {}
    for k in range(250, n):
        if h[k] > runmax[k - 1]:          # 신고가 갱신 → 재무장
            last_ath, ath_px = k, h[k]
            done = {}
            continue
        if last_ath is None:
            continue
        cand = {
            "KJ_T": (kj[k - 1], "touch"), "KJ_C": (kj[k], "close"),
            "E20_T": (e20[k - 1], "touch"), "E20_C": (e20[k], "close"),
            "E60_T": (e60[k - 1], "touch"), "E60_C": (e60[k], "close"),
        }
        for name, (lv, mode) in cand.items():
            if name in done or np.isnan(lv):
                continue
            hit = (l[k] < lv) if mode == "touch" else (c[k] < lv)
            if not hit:
                continue
            done[name] = k
            entry = min(o[k], lv) if mode == "touch" else c[k]
            if k + 5 >= n or bad[max(0, k - 20):k + 61].any():
                continue
            ev = dict(ticker=t, sig=name, date=str(pd.Timestamp(dates[k]).date()), k=k,
                      ath_date=str(pd.Timestamp(dates[last_ath]).date()), days_from_ath=k - last_ath,
                      dd_from_ath=entry / ath_px - 1, entry=entry,
                      below_e20=c[k] < e20[k], below_e60=c[k] < e60[k], below_kj=c[k] < kj[k],
                      vol_ratio=d.Volume.iloc[k] / d.vol20.iloc[k] if d.vol20.iloc[k] > 0 else np.nan,
                      mkt_up=bool(iclose[k] > ie60[k]) if not np.isnan(ie60[k]) else None,
                      day_ret=c[k] / c[k - 1] - 1,
                      e20_order=done.get("E20_C"), e60_order=done.get("E60_C"), kj_order=done.get("KJ_C"))
            ev["leader_phase"] = any(pd.Timestamp(a) <= pd.Timestamp(dates[last_ath]) <= pd.Timestamp(b) + pd.Timedelta(days=60)
                                     for a, b in episodes)
            s = k if mode == "touch" else k + 1
            for hz in H:
                j = min(n, k + hz + 1)
                if k + hz >= n:
                    ev[f"up{hz}"] = ev[f"c{hz}"] = ev[f"dd{hz}"] = np.nan
                    continue
                ev[f"up{hz}"] = h[k + 1:j].max() / entry - 1
                ev[f"c{hz}"] = c[k + hz] / entry - 1
                ev[f"dd{hz}"] = l[s:j].min() / entry - 1
            # 신고가 재돌파까지 일수 (120일 내)
            reb = np.where(h[k + 1:min(n, k + 121)] > ath_px)[0]
            ev["ath_again_days"] = int(reb[0] + 1) if len(reb) else np.nan
            out.append(ev)
    return out


def run(us=False):
    if us:
        px = pd.read_csv(OUT / "us_leaders_px.csv.gz", parse_dates=["Date"])
        st = pd.read_csv(OUT / "us_leaders_set.csv")
    else:
        px, st = load()
    idxs = {}
    for t in (["^GSPC"] if us else ["^KS11", "^KQ11"]):
        x = px[px.ticker == t].set_index("Date").sort_index()
        x["e60"] = x.Close.ewm(span=60, adjust=False).mean()
        idxs[t] = x[["Close", "e60"]]
    epi = {t: list(zip(g.trough, g.peak)) for t, g in st.groupby("ticker")}
    rows = []
    for t, d in px[~px.ticker.str.startswith("^")].groupby("ticker"):
        d = prep(d, us)
        if len(d) < 300:
            continue
        ix = idxs["^GSPC"] if us else idxs["^KQ11" if t.endswith(".KQ") else "^KS11"]
        rows += events(t, d, ix, epi.get(t, []))
    ev = pd.DataFrame(rows)
    names = dict(zip(st.ticker, st.name))
    ev["name"] = ev.ticker.map(names)
    ev.to_csv(OUT / ("us_ath_break_events.csv" if us else "ath_break_events.csv"), index=False, encoding="utf-8-sig")
    return ev


if __name__ == "__main__":
    import sys
    ev = run(us="us" in sys.argv)
    print(len(ev), ev.sig.value_counts().to_dict())
