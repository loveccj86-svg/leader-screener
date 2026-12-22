"""ipo_swing 결과 → 방지침 2-1~2-4 표 (results_lh/ipo_swing_math.md)"""
import sys
import numpy as np
import pandas as pd
from scipy import stats as st
sys.path.insert(0, "/mnt/project-files/backtest/renew")
import common as C
import ipo_swing as W
import lh_ladder2 as L

P, F2 = C.P, C.F2
rng = np.random.default_rng(7)
D = pd.read_csv(L.R / "ipo_swing_results.csv")
ev = pd.read_csv(L.B / "results_ipo/ipo_crash_events.csv", dtype={"code": str}); ev = ev[(ev.surge >= 0.3) & ev.hit]
ev["key"] = ev.code + "_" + ev.peak_date
D = D.merge(ev[["key", "open0", "peak"]], on="key")
D["half_up"] = D.peak * 0.5 >= D.open0
Z = D[D.out != "진행중"]
NM = {"E": "E 1/3씩 익절+트레일+−70% 손절 (12/21 추천)", "B": "B +20% 전량, 손절 없음", "A": "A 2년 보유", "G10": "G10 꼬리 회전 칸별 +10%, −70% 손절",
      "G15": "G15 꼬리 회전 칸별 +15%, −70% 손절", "G20": "G20 꼬리 회전 +20%", "G30": "G30 꼬리 회전 +30%", "G15종가": "G15종가 (종가로만 매도 — 꼬리 못 먹음)",
      "G10종가": "G10종가 (종가로만 매도)", "G15무손절": "G15 손절 없음", "G20무손절": "G20 손절 없음"}
pf = W.pf
L_ = []
L_.append("수익률 = 계획 금액(10칸 전부) 대비. 47건(2015-06~2026-12-08 국내 신규상장, 상장 직후 3일+ 연속 급등 +30%↑ 뒤 −50%).\n")
L_.append(C.HDR)
for s in ["E", "B", "A", "G10", "G15", "G20", "G30", "G10종가", "G15종가", "G15무손절", "G20무손절"]:
    L_.append(C.row(NM[s], C.stats(Z[Z.s == s].ret.values)))
# 아무 날 기준
S = W.S
H = int(Z[Z.s == "G15"].hold.median())
bb = []
for e in S:
    c = e["S"]["c"]; a = max(0, e["i0"] - 504); b = min(len(c) - H - 1, e["i0"] + 504)
    if b > a:
        bb += list(c[a + H:b + H] / c[a:b] - 1 - L.COST)
L_.append(C.row(f"비교: 같은 종목 아무 날 사서 {H}거래일 보유(투입 대비)", C.stats(np.array(bb))))
# 투입 대비(참고)
L_.append("\n투입 금액 대비로 보면(12/21 보고서 방식): " + " / ".join(f"{s} PF {F2(pf(Z[Z.s == s].ret_in))} 평균 {P(Z[Z.s == s].ret_in.mean())}" for s in ("E", "B", "A")))
g = Z[Z.s == "G15"]
L_.append(f"\n꼬리 회전 G15: 건당 매수 {g.nb.mean():.0f}번·매도 {g.ns.mean():.0f}번, 매도 {g.ns.sum()}번 중 {g.wick.sum()}번({g.wick.sum() / g.ns.sum() * 100:.0f}%)은 종가는 목표 아래 = 윗꼬리로만 체결")
# 기간별
for s in ("E", "G15"):
    x = Z[Z.s == s]
    L_.append(f"- {s} 기간별: " + " / ".join(f"{a}~{b - 1} {len(y)}건 PF {F2(pf(y.ret))} 평균 {P(y.ret.mean())}" for a, b in ((2015, 2020), (2020, 2023), (2023, 2027)) for y in [x[(x.yr >= a) & (x.yr < b)]]))
# 손절선 분석 (G15)
L_.append("\n**손절선 분석 (G15, 고점 대비 종가)**\n\n| 손절 | PF | 기대값 | 중앙값 | 최악 |\n|---|---|---|---|---|")
for stp in [None, 0.35, 0.33, 0.30, 0.27, 0.25, 0.20]:
    r = np.array([x["pnl"] / 10 for e in S for x in [W.grid(e, g=0.15, stop=stp)] if x and x["out"] != "진행중"])
    L_.append(f"| {'없음' if stp is None else f'−{(1 - stp) * 100:.0f}%'} | {F2(pf(r))} | {P(r.mean(), 2)} | {P(np.median(r))} | {P(r.min())} |")
# 베이지안·부트스트랩·켈리 (G15, E)
for s in ("G15", "E", "B"):
    r = Z[Z.s == s].ret.values; n = len(r); w = int((r > 0).sum())
    lo, hi = st.beta.ppf([.05, .95], 1 + w, 1 + n - w)
    bs = r[rng.integers(0, n, (10000, n))].mean(1)
    aw = r[r > 0].mean(); al = -r[r <= 0].mean(); p = w / n; k = p - (1 - p) / (aw / al)
    L_.append(f"\n**{s}** 승률 {w}/{n}={p * 100:.0f}% (90% 범위 {lo * 100:.0f}~{hi * 100:.0f}%) · 부트스트랩 1만 번 평균 하위 5% {P(np.percentile(bs, 5), 2)}, 평균 마이너스 확률 {(bs < 0).mean() * 100:.0f}% · 켈리 {k * 100:.0f}% → 절반 {k / 2 * 100:.0f}%")
# 조건별: 지수 200일선, 반토막 지점 vs 첫날 시가
L_.append("\n**조건별**\n\n| 전략 | 지수 200일선 위 | 아래 | −50% 지점이 첫날 시가 위 | 시가 아래 |\n|---|---|---|---|---|")
cell = lambda x: f"{len(x)}건 승률 {(x.ret > 0).mean() * 100:.0f}% PF {F2(pf(x.ret))}"
for s in ("E", "B", "A", "G15", "G15무손절"):
    x = Z[Z.s == s]
    L_.append(f"| {s} | {cell(x[x.above])} | {cell(x[~x.above])} | {cell(x[x.half_up])} | {cell(x[~x.half_up])} |")
for s in ("E", "B", "G15"):
    x = Z[Z.s == s]; a = x[x.half_up]; b = x[~x.half_up]
    pa = np.random.default_rng(1).beta(1 + (a.ret > 0).sum(), 1 + (a.ret <= 0).sum(), 20000)
    pb = np.random.default_rng(2).beta(1 + (b.ret > 0).sum(), 1 + (b.ret <= 0).sum(), 20000)
    L_.append(f"- {s}: 시가 아래 그룹 승률이 위 그룹보다 높을 확률 {(pb > pa).mean() * 100:.0f}%")
open(L.R / "ipo_swing_math.md", "w").write("\n".join(L_))
print("\n".join(L_))
