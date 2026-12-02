"""과거 주도주 탭 820구간 — 7가지 조건 신호와 결과.

감시: 구간(저점→고점) 안에서 52주 신고가(역사적 신고가 포함)를 갱신하면 무장. 구간 안에서 신고가를 다시 갱신하면
      모든 조건의 터치 횟수가 0으로 초기화(=다음 이탈이 다시 '첫 이탈'). 고점 이후 250거래일까지 신호 기록.
조건 (1~5는 전일 선 가격 지정가, 장중 저가가 닿으면 체결, 갭하락이면 시가 체결)
  1 ENV10  : SMA10 x 0.90   (엔벨 10-10 하단)
  2 ENV20  : SMA20 x 0.94   (엔벨 20-6 하단)
  3 KJ120  : 일목 기준선 120 = (120일 최고 + 120일 최저)/2
  4 EMA240 : EMA240
  5 EMA20  : EMA20 (신고가 갱신 후 첫 이탈)
  같은 선에 다시 닿으려면 그 사이 종가가 선 위로 회복해야 함 → n = 신고가 이후 몇 번째 터치인지
  6 DD50   : 실적주 — 신고가 이후 고점 대비 -50/-55/-60% 지정가 3분할 (1:1:1)
  7 DD55   : 테마주 — 고점 대비 -55/-57.5/-60% 지정가 3분할 (1:1:1)
결과: 진입가(6·7은 평단) 대비 5/10/20/60일 최고가·종가, 20일 최대낙폭, 20일 안 SMA/EMA 5·10·20·60·120 회복 여부,
      손절 sweep용 일별 경로는 별도 계산.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "results_leaders"
THEME_WORDS = ["테마", "코로나", "남북경협", "초전도체", "P2E", "메타버스", "비트코인", "경영권", "줄기세포",
               "트레이딩", "안철수", "백신", "치료제", "진단", "우주", "밈"]
MA_N = [5, 10, 20, 60, 120]


def load():
    L = json.loads((OUT / "past_leaders.json").read_text())["leaders"]
    px = pd.read_csv(OUT / "pl_px.csv.gz", parse_dates=["Date"])
    sh = json.loads((OUT / "pl_shares.json").read_text())
    return L, px, sh


def indicators(d, us):
    d = d[(d.Open > 0) & (d.High > 0) & (d.Volume >= 0)].sort_values("Date").drop_duplicates("Date").reset_index(drop=True)
    c = d.Close
    d["sma10"] = c.rolling(10).mean(); d["sma20"] = c.rolling(20).mean()
    d["env10"] = d.sma10 * 0.90; d["env20"] = d.sma20 * 0.94
    d["kj"] = (d.High.rolling(120).max() + d.Low.rolling(120).min()) / 2
    d["ema20"] = c.ewm(span=20, adjust=False).mean(); d["ema240"] = c.ewm(span=240, adjust=False).mean()
    for n in MA_N:
        d[f"s{n}"] = c.rolling(n).mean(); d[f"e{n}"] = c.ewm(span=n, adjust=False).mean()
    d["h250"] = d.High.rolling(250, min_periods=60).max()
    d["ath"] = d.High.cummax()
    d["vol20"] = d.Volume.rolling(20).mean()
    d["amt"] = d.Close * d.Volume
    ret = d.Close.pct_change().abs()
    lim = 0.6 if us else np.where(d.Date < "2015-06-15", 0.155, 0.305)
    d["bad"] = (ret > lim).astype(int)
    return d


def outcome(d, k, entry, start):
    """진입일 k, 진입가 entry. start = 결과 측정 시작 인덱스(장중 체결이면 k, 아니면 k+1)"""
    n = len(d); h, l, c = d.High.to_numpy(), d.Low.to_numpy(), d.Close.to_numpy()
    r = {}
    for hz in [5, 10, 20, 60, 120]:
        j = k + hz
        if j >= n:
            r[f"up{hz}"] = r[f"c{hz}"] = np.nan
            continue
        r[f"up{hz}"] = h[k + 1:j + 1].max() / entry - 1
        r[f"c{hz}"] = c[j] / entry - 1
    j = min(n - 1, k + 20)
    r["mae20"] = l[start:j + 1].min() / entry - 1 if j >= start else np.nan
    j60 = min(n - 1, k + 60)
    r["mae60"] = l[start:j60 + 1].min() / entry - 1 if j60 >= start else np.nan
    # 20일 안 이평선 회복 (고가가 그날 이평선 이상)
    for typ in ["s", "e"]:
        for m in MA_N:
            col = d[f"{typ}{m}"].to_numpy()
            seg = range(k + 1, min(n, k + 21))
            above = col[k] > entry
            r[f"abv_{typ}{m}"] = bool(above)
            r[f"rec_{typ}{m}"] = (bool(any(h[i] >= col[i] for i in seg)) if len(seg) else np.nan) if above else np.nan
    r["full20"] = k + 20 < n
    return r


def episode_signals(ep, d, cap_sh):
    us = ep["m"] == "US"
    tr, pk = pd.Timestamp(ep["trough"]), pd.Timestamp(ep["peak"])
    idx = d.index[(d.Date >= tr) & (d.Date <= pk)]
    if len(idx) < 20:
        return [], None
    i0, ip = int(idx[0]), int(idx[-1])
    end = min(len(d) - 1, ip + 250)
    o, h, l, c, v = (d[x].to_numpy(float) for x in ["Open", "High", "Low", "Close", "Volume"])
    lines = {"ENV10": d.env10.to_numpy(), "ENV20": d.env20.to_numpy(), "KJ120": d.kj.to_numpy(),
             "EMA240": d.ema240.to_numpy(), "EMA20": d.ema20.to_numpy()}
    h250, vol20, amt = d.h250.to_numpy(), d.vol20.to_numpy(), d.amt.to_numpy()
    bad = d.bad.to_numpy()
    theme_word = any(w in (ep.get("theme") or "") for w in THEME_WORDS)
    sigs = []
    armed = False
    run_peak, run_peak_i, last_high_i = None, None, None
    cnt = {}; need_recover = {}
    dd_done = {"DD50": False, "DD55": False}
    for k in range(max(i0, 1), end + 1):
        is_high = k <= ip and h[k] >= h250[k - 1] if not np.isnan(h250[k - 1]) else False
        if is_high:
            armed = True
            run_peak, run_peak_i, last_high_i = h[k], k, k
            cnt = {x: 0 for x in lines}; need_recover = {x: False for x in lines}
            dd_done = {"DD50": False, "DD55": False}
            continue
        if not armed:
            continue
        if h[k] > run_peak:
            run_peak, run_peak_i = h[k], k
        for name, ln in lines.items():
            lv = ln[k - 1]
            if np.isnan(lv):
                continue
            if need_recover[name]:
                if c[k] > ln[k]:
                    need_recover[name] = False
                continue
            if l[k] <= lv:
                cnt[name] += 1
                need_recover[name] = True
                entry = min(o[k], lv)
                sigs.append(dict(cond=name, k=k, n=cnt[name], entry=entry, start=k))
        # 고점 대비 하락 분할매수
        for name, steps in [("DD50", (-0.50, -0.55, -0.60)), ("DD55", (-0.55, -0.575, -0.60))]:
            if dd_done[name]:
                continue
            lv1 = run_peak * (1 + steps[0])
            if l[k] <= lv1:
                dd_done[name] = True
                sigs.append(dict(cond=name, k=k, n=1, entry=None, start=k, steps=steps, peak_px=run_peak))
    # 결과·특징
    rows = []
    for s in sigs:
        k = s["k"]
        if bad[max(0, k - 30):min(len(d), k + 61)].any():
            continue
        if s["cond"] in ("DD50", "DD55"):
            res = ladder(d, k, s["peak_px"], s["steps"])
            if res is None:
                continue
            s.update(res)
        else:
            s.update(outcome(d, k, s["entry"], s["start"]))
        prev_low = l[k - 1]
        s.update(
            date=d.Date[k].strftime("%Y-%m-%d"),
            dd_from_peak=s.get("entry", s.get("avg", np.nan)) / run_peak_at(h, i0, k) - 1,
            days_from_high=k - last_high_before(h, h250, i0, ip, k),
            after_peak=k > ip,
            bigdown_d0=bool(c[k] < prev_low),                       # 이탈일 종가가 전일 저가 아래 (장대음봉)
            bigdown_d1=bool(c[k - 1] < l[k - 2]) if k >= 2 else False,
            volbear_d0=bool(v[k] >= 2 * vol20[k - 1] and c[k] < o[k]) if vol20[k - 1] > 0 else False,
            volbear_d1=bool(v[k - 1] >= 2 * vol20[k - 2] and c[k - 1] < o[k - 1]) if k >= 2 and vol20[k - 2] > 0 else False,
            cap=(cap_sh * c[k]) if cap_sh else np.nan,
        )
        # 신고가 구간 거래대금: 저점~직전 신고가 사이 일 최대, 주(5일 합) 최대
        lh = last_high_before(h, h250, i0, ip, k)
        seg = amt[i0:lh + 1]
        s["amt_day_max"] = float(np.nanmax(seg)) if len(seg) else np.nan
        s["amt_week_max"] = float(pd.Series(seg).rolling(5).sum().max()) if len(seg) >= 5 else np.nan
        s["theme_word"] = theme_word
        rows.append(s)
    return rows, (i0, ip, end)


def run_peak_at(h, i0, k):
    return h[i0:k + 1].max()


def last_high_before(h, h250, i0, ip, k):
    j = min(k, ip + 1) - 1
    while j > i0:
        if not np.isnan(h250[j - 1]) and h[j] >= h250[j - 1]:
            return j
        j -= 1
    return i0


def ladder(d, k0, peak, steps, hold=120):
    """고점 대비 지정가 3분할. 첫 체결일 k0. 평단 기준 결과 + 경로(손절 sweep용)는 별도"""
    o, h, l, c = (d[x].to_numpy(float) for x in ["Open", "High", "Low", "Close"])
    n = len(d)
    lv = [peak * (1 + s) for s in steps]
    buys = []
    for k in range(k0, min(n, k0 + 60)):
        for i in range(len(buys), 3):
            if l[k] <= lv[i]:
                buys.append((k, min(o[k], lv[i]) if k > k0 else lv[i]))
    if not buys:
        return None
    avg = np.mean([p for _, p in buys])
    r = outcome(d, k0, avg, k0)
    r.update(avg=avg, entry=avg, fills=len(buys), first=buys[0][1])
    return r


def main():
    L, px, sh = load()
    G = {}
    for t, g in px.groupby("ticker"):
        G[t] = g
    rows, meta = [], []
    for ei, ep in enumerate(L):
        g = G.get(ep["tk"])
        if g is None:
            continue
        d = indicators(g, ep["m"] == "US")
        sig, span = episode_signals(ep, d, sh.get(ep["tk"]))
        for s in sig:
            s.update(ep=ei, m=ep["m"], tk=ep["tk"], name=ep["name"], cycle=ep["cycle"], theme=ep.get("theme"),
                     mult=ep["mult"], rep=ep["rep"])
        rows += sig
        if span:
            meta.append(dict(ep=ei, i0=span[0], ip=span[1], end=span[2]))
    df = pd.DataFrame(rows).drop(columns=["steps"], errors="ignore")
    # 실적/테마 분류: 테마 단어 or 고점 시총 소형 (국장 5000억 미만, 미장 $2B 미만)
    pkcap = df.groupby("ep").cap.max()
    df["peak_cap"] = df.ep.map(pkcap)
    small = np.where(df.m == "KR", df.peak_cap < 5000e8, df.peak_cap < 2e9)
    df["cls"] = np.where(df.theme_word | small, "테마", "실적")
    df.to_csv(OUT / "pl_signals.csv.gz", index=False)
    pd.DataFrame(meta).to_csv(OUT / "pl_meta.csv", index=False)
    print(len(df), df.cond.value_counts().to_dict(), df.groupby("m").ep.nunique().to_dict())


if __name__ == "__main__":
    main()
