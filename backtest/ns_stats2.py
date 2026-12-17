import pandas as pd, numpy as np
T = pd.read_csv("results_ns/trades.csv", dtype={"code": str}, parse_dates=["date"], low_memory=False)
T = T[T.c1.notna()].copy()
T["ab60"] = T.ab60.astype(str) == "True"
T["zeom"] = (T.o1 == T.h1) & ((T.c1 / T.c - 1) >= T.lim - 0.008)  # 다음날 점상
def f(v): 
    v = v.dropna(); l = v[v <= 0]; 
    return f"{v.mean()*100:+.1f}% · 승{(v>0).mean()*100:.0f}% · PF{(v[v>0].sum()/-l.sum()):.2f}"
def show(title, base, splits):
    print("\n##", title)
    rows = []
    for lab, m in splits:
        x = base[m(base)]
        rows.append([lab, len(x), f(x.gap1), f(x.ret1), f(x.ret3), f(x.ret5)])
    print(pd.DataFrame(rows, columns=["조건", "n", "다음날 시가", "다음날 종가", "3일", "5일"]).to_string(index=False))
A = T[(T.grp == "새테마") & (T.rk == 1) & T.up]
sp = [("전체", lambda x: x.r > -9),
      ("지수 당일 상승", lambda x: x.ir > 0), ("지수 당일 하락", lambda x: x.ir <= 0),
      ("지수 60EMA 위", lambda x: x.ab60), ("지수 60EMA 아래", lambda x: ~x.ab60),
      ("2010~2015.6 (±15%)", lambda x: x.date < "2015-06-15"), ("2015.6~2019", lambda x: (x.date >= "2015-06-15") & (x.date < "2020")),
      ("2020~2022", lambda x: (x.date >= "2020") & (x.date < "2023")), ("2023~2026", lambda x: x.date >= "2023"),
      ("바닥권(52주 고점 −40% 이하)", lambda x: x.dd52 <= -0.4), ("중간(−15~−40%)", lambda x: (x.dd52 > -0.4) & (x.dd52 <= -0.15)), ("고점 근처(−15% 이내)", lambda x: x.dd52 > -0.15),
      ("직전 20일 −10% 이하(소외)", lambda x: x.r20p <= -0.10), ("직전 20일 +10% 이상", lambda x: x.r20p >= 0.10),
      ("동반 급등 3종목", lambda x: x.ns == 3), ("4~5종목", lambda x: x.ns.between(4, 5)), ("6종목 이상", lambda x: x.ns >= 6),
      ("전조 없던 완전 신규", lambda x: x.quiet == True),
      ("거래대금 100억 미만", lambda x: x.amt < 1e10), ("100억~500억", lambda x: (x.amt >= 1e10) & (x.amt < 5e10)), ("500억 이상", lambda x: x.amt >= 5e10),
      ("다음날 점상 제외(체결 보수적)", lambda x: ~x.zeom)]
show("새 테마 대장 · 상한가 마감 · 종가 매수", A, sp)
B = T[(T.grp == "단독") & T.up]
show("비교: 단독 상한가 종가 매수", B, sp[:5] + sp[-1:])
C = T[(T.grp == "진행테마") & (T.rk == 1) & T.up]
show("비교: 이미 뜬 테마 대장 상한가 종가", C, sp[:5] + sp[-1:])
# 상따: 장중 상한가 도달 종목을 상한가에 매수 (실패 포함)
print("\n## 상한가 따라잡기 (장중 상한가가에 매수, 풀린 날 포함)")
rows = []
for lab, m in [("새 테마 대장", (T.grp == "새테마") & (T.rk == 1)), ("새 테마 전체", (T.grp == "새테마")), ("이미 뜬 테마 전체", T.grp == "진행테마"), ("단독", T.grp == "단독")]:
    x = T[m & T.touch].copy()
    ent = x.pc * (1 + x.lim)
    ent = np.minimum(ent, x.h)
    for k, col in [("t0", x.c), ("g1", x.o1), ("c1", x.c1)]:
        x[k] = col / ent - 1 - (0 if k == "t0" else 0.0023)
    rows.append([lab, len(x), f"{x.up.mean()*100:.0f}%", f"{x.t0[~x.up].mean()*100:+.1f}%", f(x.g1), f(x.c1)])
print(pd.DataFrame(rows, columns=["대상", "n", "상한가 마감률", "풀렸을 때 당일 손실", "다음날 시가", "다음날 종가"]).to_string(index=False))
# 청산 방법
print("\n## 새 테마 대장 상한가 종가 매수 후 청산 방법")
x = A.copy()
alt = np.where(x.gap1 > 0, x.gap1, x.ret1)
print("시가 매도", f(x.gap1)); print("시가 갭하락이면 종가까지 보유, 갭상승이면 시가 매도", f(pd.Series(alt)))
print("다음날 고가 +10% 지정가, 못 닿으면 종가", f(pd.Series(np.where(x.hi1 >= 0.10, 0.10 - 0.0023, x.ret1))))
print("연상 비율", f"{x.next_up.mean()*100:.0f}%", "다음날 점상", f"{x.zeom.mean()*100:.0f}%", "다음날 시가 −5% 이하", f"{(x.gap1 <= -0.05).mean()*100:.0f}%")
print("최악 다음날 시가", x.gap1.min(), "최악 5일", x.ret5.min())
