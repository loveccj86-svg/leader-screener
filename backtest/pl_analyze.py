"""pl_signals 결과 분석 → 표 출력 + results_leaders/pl_summary.json"""
import json
import numpy as np
import pandas as pd
from pl_signals import OUT, load, indicators

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
S = pd.read_csv(OUT / "pl_signals.csv.gz")
S["cond"] = S.cond.astype(str)
S["cost"] = S.m.map({"KR": 0.0023, "US": 0.001})
LINE = ["ENV10", "ENV20", "KJ120", "EMA240", "EMA20"]
DD = ["DD50", "DD55"]
NAME = {"ENV10": "1 엔벨 10-10", "ENV20": "2 엔벨 20-6", "KJ120": "3 기준선 120", "EMA240": "4 EMA240", "EMA20": "5 EMA20",
        "DD50": "6 고점-50~60% (실적주)", "DD55": "7 고점-55~60% (테마주)"}
COST = {"KR": 0.0023, "US": 0.001}


def trade(S, tp, hold):
    up, c = S[f"up{hold}"], S[f"c{hold}"]
    cost = S["cost"]
    return np.where(up >= tp, tp, c) - cost


def stats(g, tp=0.10, hold=20):
    g = g[g[f"c{hold}"].notna()]
    if len(g) == 0:
        return pd.Series({"n": 0})
    r = trade(g, tp, hold)
    r = pd.Series(r)
    return pd.Series({"n": len(g), "구간수": g.ep.nunique(), f"+{int(tp*100)}%도달": (g[f"up{hold}"] >= tp).mean(),
                      f"최대반등{hold}중위": g[f"up{hold}"].median(), "승률": (r > 0).mean(), "평균": r.mean(),
                      "PF": r[r > 0].sum() / max(1e-9, -r[r < 0].sum()), f"MAE{hold}중위": g[f"mae{hold}"].median()})


out = {}
# 조건 1~5: 대상 구간 안 + 고점 이후 구분, 터치 순서별
L = S[S.cond.isin(LINE)].copy()
L["nb"] = np.where(L.n >= 3, "3회+", L.n.astype(str) + "회")
L["phase"] = np.where(L.after_peak, "고점 이후", "상승 구간 안")
print("===== 조건 1~5: 터치 순서별 (TP+10%, 20일)")
t1 = L.groupby(["m", "cond", "nb"]).apply(stats, include_groups=False)
print(t1.round(3).to_string())
print("\n===== 첫 이탈만: 상승 구간 안 vs 고점 이후")
F = L[L.n == 1]
print(F.groupby(["m", "cond", "phase"]).apply(stats, include_groups=False).round(3).to_string())

# 조건 6·7
D = S[S.cond.isin(DD)].copy()
print("\n===== 조건 6·7 (평단 기준, +20% 익절 / 60일)")
print(D.groupby(["m", "cond", "cls"]).apply(lambda g: stats(g, 0.20, 60), include_groups=False).round(3).to_string())
print(D.groupby(["m", "cond", "cls"]).fills.value_counts().unstack().to_string())

# 세부 1: 장대음봉 / 거래량 2배 음봉 (첫 이탈)
print("\n===== 장대음봉(종가<전일저가)·거래량2배 음봉 — 이탈일 또는 전날 (첫 이탈)")
F = F.assign(bad_candle=F.bigdown_d0 | F.bigdown_d1, bad_vol=F.volbear_d0 | F.volbear_d1)
for col, lab in [("bad_candle", "장대음봉"), ("bad_vol", "거래량2배 음봉")]:
    print("--", lab); print(F.groupby(["m", "cond", col]).apply(stats, include_groups=False)[["n", "+10%도달", "승률", "평균", "PF", "MAE20중위"]].round(3).to_string())
print("-- 이탈일만 vs 전날만 (장대음봉, 전체 조건 합산)")
F["bc"] = np.select([F.bigdown_d0 & F.bigdown_d1, F.bigdown_d0, F.bigdown_d1], ["둘다", "이탈일", "전날"], "없음")
print(F.groupby(["m", "bc"]).apply(stats, include_groups=False)[["n", "+10%도달", "승률", "평균", "PF"]].round(3).to_string())

# 세부 2: 신고가 구간 거래대금
print("\n===== 신고가 구간 최대 거래대금 (첫 이탈, 조건 1~5 합산)")
kr = F[F.m == "KR"]; us = F[F.m == "US"]
kb_d = pd.cut(kr.amt_day_max / 1e8, [0, 500, 1000, 2000, 5000, 1e9], labels=["<500억", "500-1000억", "1000-2000억", "2000-5000억", "5000억+"])
kb_w = pd.cut(kr.amt_week_max / 1e8, [0, 2000, 4000, 8000, 20000, 1e9], labels=["<2000억", "2000-4000억", "4000-8000억", "0.8-2조", "2조+"])
ub_d = pd.cut(us.amt_day_max / 1e6, [0, 200, 500, 1000, 3000, 1e9], labels=["<$200M", "$200-500M", "$0.5-1B", "$1-3B", "$3B+"])
ub_w = pd.cut(us.amt_week_max / 1e6, [0, 800, 2000, 4000, 12000, 1e9], labels=["<$0.8B", "$0.8-2B", "$2-4B", "$4-12B", "$12B+"])
for lab, g, b in [("KR 일 최대", kr, kb_d), ("KR 주 최대", kr, kb_w), ("US 일 최대", us, ub_d), ("US 주 최대", us, ub_w)]:
    print("--", lab); print(g.groupby(b, observed=True).apply(stats, include_groups=False)[["n", "구간수", "+10%도달", "승률", "평균", "PF"]].round(3).to_string())
for lab, g, b in [("KR 일 최대 × 조건", kr, kb_d), ("US 일 최대 × 조건", us, ub_d)]:
    print("--", lab); print(g.groupby([g.cond, b], observed=True).apply(stats, include_groups=False)[["n", "+10%도달", "PF"]].round(3).unstack().to_string())

# 세부 3: 시총
print("\n===== 시총 (이탈 시점, 현재 상장주식수 x 가격 근사)")
kc = pd.cut(kr.cap / 1e8, [0, 3000, 10000, 50000, 1e9], labels=["<3000억", "3000억-1조", "1-5조", "5조+"])
uc = pd.cut(us.cap / 1e9, [0, 2, 10, 50, 1e9], labels=["<$2B", "$2-10B", "$10-50B", "$50B+"])
for lab, g, b in [("KR", kr, kc), ("US", us, uc)]:
    print("--", lab); print(g.groupby([g.cond, b], observed=True).apply(stats, include_groups=False)[["n", "+10%도달", "승률", "PF"]].round(3).unstack().to_string())
    print(g.groupby(b, observed=True).apply(stats, include_groups=False)[["n", "구간수", "+10%도달", "승률", "평균", "PF"]].round(3).to_string())

# 세부 4: 20일 안 몇 일선까지 회복
print("\n===== 20일 안 이평선 회복 확률 (첫 이탈)")
rc = [f"rec_{t}{n}" for t in "se" for n in [5, 10, 20, 60, 120]]
print(F.groupby(["m", "cond"])[rc].mean().round(3).to_string())
print("-- 조건 6·7")
print(D.groupby(["m", "cond", "cls"])[rc].mean().round(3).to_string())
