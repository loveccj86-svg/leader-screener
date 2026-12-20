"""직전 주도주 반토막 뒤 -55~-65% 10분할 매수 + 반등 시 일부 청산 + 안전장치 시뮬레이션.

- 대상: lh_analyze 의 직전 주도주 -50% 이벤트 (상위 30위 기준)
- 매수: 최고 종가 대비 -55, -56.1, ... -65% 10개 가격에 같은 금액 지정가. 장중 저가가 닿으면 체결(갭 하락이면 그날 고가와 지정가 중 낮은 값).
  주문은 -50% 터치일 다음날부터 살아 있고, 포지션이 모두 정리되면 끝(재진입 없음).
- 청산 규칙 (평단 기준 목표가 지정가, 고가가 닿으면 체결 / 손절은 종가 확인 뒤 그날 종가):
- 거래비용 왕복 0.23%. 수익률 = 실제 투입금 대비, 그리고 계획금 10단위 대비 둘 다.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

R = Path(__file__).parent / "results_lh"
COST = 0.0023
LV = np.linspace(0.45, 0.35, 10)  # 최고가 대비 남는 비율 (-55% ~ -65%)

ev = pd.read_csv(R / "events_top30.csv")
ev = ev[ev.leader].copy()
px = pd.read_csv(R / "px.csv.gz")
px = px[px.t.isin(set(ev.t))]
G = {t: (g.h.to_numpy(float), g.l.to_numpy(float), g.c.to_numpy(float), g.d.to_numpy()) for t, g in px.sort_values(["t", "d"]).groupby("t")}


def sim(e, tp=(), trail=None, stop=None, tstop=None, maxd=504):
    """tp: [(평단 대비 수익률, 매도 비율 of 원래 보유)], trail: 1차 익절 뒤 남은 물량 고점 대비 -x 트레일,
    stop: 최고가 대비 비율(예 0.25 = -75%) 종가 이탈 시 전량, tstop: 마지막 체결 뒤 n일 안에 평단 +5% 못 보면 전량."""
    h, l, c, d = G[e.t]
    pk = e.peak
    lv = pk * LV
    i0 = int(e.i_e) + 1
    filled = np.zeros(10, bool)
    sh = 0.0; cost = 0.0; cash_in = 0.0; cash_out = 0.0
    sold_frac = 0.0; tp_i = 0; hi_after = None; last_fill = None; first = None
    mfe = 0.0
    n = len(c)
    for i in range(i0, min(n, i0 + maxd)):
        # 매수
        for k in range(10):
            if not filled[k] and l[i] <= lv[k] and sold_frac == 0:
                p = min(lv[k], h[i])
                filled[k] = True; sh += 1 / p; cost += 1; cash_in += 1; last_fill = i
                if first is None:
                    first = i
        if sh <= 0:
            continue
        avg = cost / sh
        mfe = max(mfe, h[i] / avg - 1)
        # 익절 지정가
        while tp_i < len(tp) and h[i] >= avg * (1 + tp[tp_i][0]):
            q = sh * tp[tp_i][1] / max(1e-12, 1 - sold_frac)
            q = min(q, sh)
            cash_out += q * avg * (1 + tp[tp_i][0]); sh -= q; cost -= q * avg
            sold_frac += tp[tp_i][1]; tp_i += 1
            hi_after = h[i]
            if sh <= 1e-12:
                break
        if sh <= 1e-12:
            return dict(t=e.t, out="익절 완료", days=i - first, cash_in=cash_in, cash_out=cash_out, mfe=mfe, nfill=int(filled.sum()))
        if hi_after is not None:
            hi_after = max(hi_after, h[i])
            if trail and c[i] <= hi_after * (1 - trail):
                cash_out += sh * c[i]
                return dict(t=e.t, out="트레일", days=i - first, cash_in=cash_in, cash_out=cash_out, mfe=mfe, nfill=int(filled.sum()))
        if stop and c[i] <= pk * stop:
            cash_out += sh * c[i]
            return dict(t=e.t, out="손절", days=i - first, cash_in=cash_in, cash_out=cash_out, mfe=mfe, nfill=int(filled.sum()))
        if tstop and sold_frac == 0 and i - last_fill >= tstop and mfe < 0.05:
            cash_out += sh * c[i]
            return dict(t=e.t, out="시간손절", days=i - first, cash_in=cash_in, cash_out=cash_out, mfe=mfe, nfill=int(filled.sum()))
    if sh <= 0 and cash_in == 0:
        return None
    j = min(n, i0 + maxd) - 1
    cash_out += sh * c[j]
    live = (i0 + maxd > n)
    return dict(t=e.t, out="진행중" if live else "만기", days=j - (first or j), cash_in=cash_in, cash_out=cash_out, mfe=mfe, nfill=int(filled.sum()))


STRATS = {
    "A 2년 보유(비교)": dict(),
    "B +20% 전량": dict(tp=[(0.20, 1.0)]),
    "C +10%·+20%·+30% 3등분": dict(tp=[(0.10, 1 / 3), (0.20, 1 / 3), (0.30, 1 / 3)]),
    "D +15% 절반 + 나머지 고점 -15% 트레일": dict(tp=[(0.15, 0.5)], trail=0.15),
    "E +10% 1/3 + +25% 1/3 + 나머지 트레일 -20%": dict(tp=[(0.10, 1 / 3), (0.25, 1 / 3)], trail=0.20),
}
SAFE = {
    "안전장치 없음": dict(),
    "-75% 종가 이탈 손절": dict(stop=0.25),
    "-80% 종가 이탈 손절": dict(stop=0.20),
    "마지막 매수 뒤 60일 +5% 못 보면 정리": dict(tstop=60),
    "-75% 손절 + 60일 시간손절": dict(stop=0.25, tstop=60),
}
rows = []
for sn, s in STRATS.items():
    for fn, f in SAFE.items():
        for _, e in ev.iterrows():
            r = sim(e, **s, **f)
            if r is None:
                continue
            r.update(strat=sn, safe=fn, peak_d=e.peak_d, kind=e.kind, ongoing=e.ongoing, bot=e.bot_pct,
                     dot=("1999-07-01" <= e.peak_d <= "2000-12-31"))
            rows.append(r)
X = pd.DataFrame(rows)
X["ret"] = X.cash_out / X.cash_in * (1 - COST) - 1
X["ret10"] = (X.cash_out * (1 - COST) - X.cash_in) / 10
X.to_csv(R / "ladder_results.csv", index=False)
