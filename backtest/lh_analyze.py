"""직전 주도주가 최고가 대비 -50%에 닿은 뒤 바닥·반등 지점 백테스트.

정의
- 최고가(ATH): 상장 이후 종가 기준 사상 최고가. 이벤트 = ATH 이후 처음 종가가 ATH x0.5 이하가 된 날(-50% 터치).
  한 종목에서 다음 이벤트는 새 ATH를 다시 세운 뒤에만 센다.
- 직전 주도주(고점일 기준, 둘 다 충족):
  1) 고점일 직전 60거래일 평균 거래대금(종가x거래량)이 유니버스 상위 30위 안 (시총 상위 대용)
  2) 고점일 직전 252거래일 수익률 - S&P500 같은 기간 수익률 >= +30%p (상대강도)
- 개별 악재 vs 시장 하락: 고점일~-50% 터치일 사이 S&P500 최대 낙폭(그 구간 S&P500 최고가 대비)이 -20% 이내면 '개별', 넘으면 '시장'.
- 바닥: -50% 터치 뒤, 종가가 ATH를 회복하기 전까지(최대 5년)의 최저 종가.
- 진입: -50% 터치일 종가 매수(단일). 분할: -50%에 절반, -65% 닿으면 나머지 절반(안 닿으면 절반만 투입, 수익률은 투입금 기준).
  거래비용 왕복 0.23% 반영.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(__file__).parent / "results_lh"
TOPN = int(sys.argv[1]) if len(sys.argv) > 1 else 30
RS_MIN = 0.30
COST = 0.0023

px = pd.read_csv(R / "px.csv.gz", dtype={"t": str})
px["d"] = pd.to_datetime(px["d"])
px = px.sort_values(["t", "d"])
spx = px[px.t == "^GSPC"].set_index("d")["c"]
stk = px[~px.t.str.startswith("^") & ~px.t.isin(["SPY", "QQQ", "GOOG", "FOXA", "NWSA"])].copy()
stk["dv"] = stk.c * stk.v
# 거래대금 60일 평균 순위 (날짜별)
stk["dv60"] = stk.groupby("t")["dv"].transform(lambda s: s.rolling(60, min_periods=40).mean())
stk["rk"] = stk.groupby("d")["dv60"].rank(ascending=False, method="min")
# 지속성: 고점 전 252일 동안 거래대금 순위 중앙값 (반짝 급등주 걸러내기)
stk["rk_med"] = stk.groupby("t")["rk"].transform(lambda s: s.rolling(252, min_periods=120).median())
nuniv = stk.groupby("d")["t"].count()

rows = []
for t, g in stk.groupby("t"):
    g = g.reset_index(drop=True)
    c = g.c.values
    d = g.d.values
    if len(g) < 300:
        continue
    i = 0
    ath, ath_i = c[0], 0
    armed = True
    while i < len(g):
        if c[i] > ath:
            ath, ath_i = c[i], i
            armed = True
        if armed and c[i] <= ath * 0.5 and ath_i >= 252:
            e = i
            # 바닥 구간: ATH 회복 전, 최대 5년
            end = e
            lim = min(len(g), e + 1260)
            while end < lim and c[end] < ath:
                end += 1
            seg = c[e:end] if end > e else c[e:e + 1]
            b = e + int(np.argmin(seg))
            rec = end if end < len(g) and c[min(end, len(g) - 1)] >= ath else None
            pk_d = pd.Timestamp(d[ath_i])
            # 주도주 판정
            r252 = c[ath_i] / c[ath_i - 252] - 1
            s0 = spx.asof(pd.Timestamp(d[ath_i - 252])); s1 = spx.asof(pk_d)
            rs = r252 - (s1 / s0 - 1)
            rk = g.rk.iloc[ath_i]
            rk_med = g.rk_med.iloc[ath_i]
            # 시장 낙폭
            sw = spx[(spx.index >= pk_d) & (spx.index <= pd.Timestamp(d[e]))]
            spx_dd = float((sw / sw.cummax() - 1).min()) if len(sw) else np.nan
            # 지수 기준 고점 대비 (고점일 지수 대비) 낙폭도
            def fwd(k):
                j = e + k
                return c[j] / c[e] - 1 - COST if j < len(g) else np.nan
            def mdd(k):
                j = min(len(g), e + k + 1)
                return c[e:j].min() / c[e] - 1
            # 분할
            def split(k):
                j = e + k
                if j >= len(g):
                    return np.nan
                hit = np.where(c[e:j + 1] <= ath * 0.35)[0]
                if len(hit):
                    avg = 2 / (1 / c[e] + 1 / c[e + hit[0]])
                    return c[j] / avg - 1 - COST
                return c[j] / c[e] - 1 - COST
            def split_mdd(k):
                j = min(len(g), e + k + 1)
                w = c[e:j]
                hit = np.where(w <= ath * 0.35)[0]
                if not len(hit):
                    return w.min() / c[e] - 1
                avg = 2 / (1 / c[e] + 1 / w[hit[0]])
                return min(w[:hit[0] + 1].min() / c[e] - 1, w[hit[0]:].min() / avg - 1)
            def days_to(mult):
                w = np.where(c[b:] >= c[b] * mult)[0]
                return int(w[0]) if len(w) else None
            # 첫 의미 있는 반등: -50% 터치 뒤 누적 최저점에서 60거래일 안 +30% 이상 오른 첫 저점
            fr_i = None
            m_i = e
            for j in range(e, min(b + 1, len(g))):
                if c[j] < c[m_i]:
                    m_i = j
                if c[j:j + 61].max() >= c[m_i] * 1.3 and j == m_i:
                    fr_i = m_i
                    break
            if fr_i is None:
                fr_i = b
            ongoing = (end >= len(g)) and (len(g) - e < 1260)
            rows.append(dict(
                t=t, peak_d=pk_d.date(), peak=round(float(ath), 4), e_d=pd.Timestamp(d[e]).date(),
                days_pk_e=e - ath_i, bot_d=pd.Timestamp(d[b]).date(), bot_pct=round(c[b] / ath - 1, 4),
                extra=round(c[b] / c[e] - 1, 4), days_e_b=b - e,
                up10=days_to(1.10), up30=days_to(1.30), rec_days=(rec - ath_i) if rec is not None else None,
                r252=round(r252, 3), rs=round(rs, 3), rk=rk, rk_med=rk_med, nuniv=int(nuniv.get(pk_d, 0)), spx_dd=round(spx_dd, 4),
                kind="개별" if spx_dd > -0.20 else "시장", ongoing=ongoing,
                r6=fwd(126), r12=fwd(252), mdd6=mdd(126), mdd12=mdd(252), s6=split(126), s12=split(252), smdd12=split_mdd(252),
                hit55=bool((seg <= ath * 0.45).any()), hit60=bool((seg <= ath * 0.40).any()),
                hit65=bool((seg <= ath * 0.35).any()), hit70=bool((seg <= ath * 0.30).any()), hit80=bool((seg <= ath * 0.20).any()),
                fr_d=pd.Timestamp(d[fr_i]).date(), fr_pct=round(c[fr_i] / ath - 1, 4), fr_is_bot=bool(fr_i == b),
                i_pk=ath_i, i_e=e, i_b=b, i_fr=fr_i, i_rec=rec,
            ))
            # 다음 이벤트는 새 ATH 이후
            armed = False
            i = max(end, e + 1)
            continue
        i += 1

ev = pd.DataFrame(rows)
ev["leader"] = (ev.rk <= TOPN) & (ev.rk_med <= 2 * TOPN) & (ev.rs >= RS_MIN)
ev.to_csv(R / f"events_top{TOPN}.csv", index=False)
print("all -50% events", len(ev), "leaders", int(ev.leader.sum()))
L = ev[ev.leader]
print(L[["t", "peak_d", "e_d", "bot_d", "bot_pct", "extra", "days_e_b", "rs", "rk", "spx_dd", "kind", "ongoing", "r12"]].to_string())
