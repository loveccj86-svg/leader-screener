"""lh_analyze 결과 요약 표 (마크다운) 출력."""
import sys
from pathlib import Path
import pandas as pd

R = Path(__file__).parent / "results_lh"
TOPN = int(sys.argv[1]) if len(sys.argv) > 1 else 30
ev = pd.read_csv(R / f"events_top{TOPN}.csv")
L = ev[ev.leader].copy()
L["dotc"] = (L.peak_d >= "1999-07-01") & (L.peak_d <= "2000-12-31")
p = lambda v: "–" if pd.isna(v) else f"{v*100:+.0f}%"
q = lambda v: "–" if pd.isna(v) else f"{v*100:.0f}%"


def row(nm, S):
    if not len(S):
        return f"| {nm} | 0 |" + " – |" * 12
    return (f"| {nm} | {len(S)} | {p(S.bot_pct.mean())} | {p(S.bot_pct.median())} | {p(S.fr_pct.median())} | "
            f"{q(S.hit55.mean())} | {q(S.hit60.mean())} | {q(S.hit65.mean())} | {q(S.hit70.mean())} | {q(S.hit80.mean())} | "
            f"{S.days_e_b.median():.0f} | {S.up30.median():.0f} | {q(S.rec_days.notna().mean())} |")


def ret(nm, S):
    if not len(S):
        return f"| {nm} | 0 |" + " – |" * 9
    return (f"| {nm} | {len(S)} | {p(S.r6.median())} | {q((S.r6 > 0).mean())} | {p(S.r12.median())} | {p(S.r12.mean())} | {q((S.r12 > 0).mean())} | "
            f"{p(S.mdd12.median())} | {p(S.s12.median())} | {q((S.s12 > 0).mean())} |")


done = L[~L.ongoing]
G = [("개별 악재 (지수 -20% 이내)", done[done.kind == "개별"]),
     ("　└ 닷컴(고점 1999.7~2000.12) 제외", done[(done.kind == "개별") & ~done.dotc]),
     ("　└ 닷컴만", done[(done.kind == "개별") & done.dotc]),
     ("시장 하락 동반", done[done.kind == "시장"]),
     ("전체", done)]
print(f"## TOP{TOPN}\n")
print("| 구분 | 건수 | 바닥 평균 | 바닥 중앙 | 첫 +30% 반등 저점(중앙) | -55% | -60% | -65% | -70% | -80% | -50%→바닥 일수(중앙) | 바닥→+30% 일수(중앙) | 최고가 회복 |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for nm, S in G:
    print(row(nm, S))
print("\n| 구분 | 건수 | 6개월 중앙 | 6개월 플러스 | 12개월 중앙 | 12개월 평균 | 12개월 플러스 | 12개월 최대낙폭(중앙) | 분할 12개월 중앙 | 분할 플러스 |")
print("|---|---|---|---|---|---|---|---|---|---|")
for nm, S in G:
    S = S[S.r12.notna()]
    print(ret(nm, S))
I = done[done.kind == "개별"]
bins = [-1.01, -0.9, -0.8, -0.7, -0.6, -0.5]
lab = ["-90% 아래", "-80~-90%", "-70~-80%", "-60~-70%", "-50~-60%"]
print("\n분포(개별):", pd.cut(I.bot_pct, bins, labels=lab).value_counts().reindex(lab[::-1]).to_dict())
print("분포(개별, 닷컴 제외):", pd.cut(I[~I.dotc].bot_pct, bins, labels=lab).value_counts().reindex(lab[::-1]).to_dict())
print("분포(시장):", pd.cut(done[done.kind == '시장'].bot_pct, bins, labels=lab).value_counts().reindex(lab[::-1]).to_dict())
