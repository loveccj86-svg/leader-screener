"""결과 표(md·html)와 차트 모아보기 한 파일 만들기"""
import json, sys
import numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).parent / "results_ns"
W = Path("/home/user/ns")
T = pd.read_csv(R / "trades.csv", dtype={"code": str}, parse_dates=["date"], low_memory=False)
T = T[T.c1.notna()].copy()
T["ab60"] = T.ab60.astype(str) == "True"
T["zeom"] = (T.o1 == T.h1) & ((T.c1 / T.c - 1) >= T.lim - 0.008)
bj = json.load(open(R / "base.json")); base = {**bj['base'], 'asof': bj['asof']}

def cell(v):
    v = v.dropna(); l = v[v <= 0]
    pf = v[v > 0].sum() / -l.sum() if l.sum() < 0 else float("nan")
    return f"{v.mean()*100:+.1f}% / {(v>0).mean()*100:.0f}% / {pf:.2f}"

def table(rows, head):
    md = "| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows)
    ht = "<div class='tw'><table class='tbl'><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table></div>"
    return md, ht

H = ["조건", "표본", "다음날 시가 매도", "다음날 종가", "3일 보유", "5일 보유", "다음날 고가 평균", "연속 상한가"]
def rows_of(groups):
    out = []
    for lab, x in groups:
        out.append([lab, f"{len(x):,}", cell(x.gap1), cell(x.ret1), cell(x.ret3), cell(x.ret5), f"{x.hi1.mean()*100:+.1f}%", f"{x.next_up.mean()*100:.0f}%"])
    return out
lead = T.rk == 1
NT = T[(T.grp == "새테마") & lead & T.up]
g1 = [("① 새 테마 첫날 대장 · 상한가 마감", NT),
      ("　└ 다음날 점상 제외(체결 보수적)", NT[~NT.zeom]),
      ("② 새 테마 첫날 · 상한가 마감 전체(2등주 포함)", T[(T.grp == "새테마") & T.up]),
      ("③ 새 테마 첫날 대장 · 상한가 못 감(+10%↑)", T[(T.grp == "새테마") & lead & ~T.up]),
      ("④ 새 테마 첫날 2~3등주", T[(T.grp == "새테마") & T.rk.between(2, 3)]),
      ("⑤ 이미 뜬 테마(20일 안 재발화) 대장 · 상한가", T[(T.grp == "진행테마") & lead & T.up]),
      ("⑥ 테마 없이 혼자 상한가", T[(T.grp == "단독") & T.up]),
      ("⑦ 일반 장대양봉(+10%↑·거래량 3배·상한가 X)", T[(T.r >= 0.10) & ~T.up & (T.vr >= 3)])]
t1 = table(rows_of(g1), H)
sp = [("지수 당일 상승", NT.ir > 0), ("지수 당일 하락", NT.ir <= 0), ("지수 60EMA 위", NT.ab60), ("지수 60EMA 아래", ~NT.ab60),
      ("2010~2015.6 (가격제한 ±15%)", NT.date < "2015-06-15"), ("2015.6~2019", (NT.date >= "2015-06-15") & (NT.date < "2020")),
      ("2020~2022", (NT.date >= "2020") & (NT.date < "2023")), ("2023~2026", NT.date >= "2023"),
      ("바닥권(52주 고점 −40% 이하)", NT.dd52 <= -0.4), ("중간(−15~−40%)", (NT.dd52 > -0.4) & (NT.dd52 <= -0.15)), ("고점 근처(−15% 이내)", NT.dd52 > -0.15),
      ("직전 20일 −10% 이하(소외)", NT.r20p <= -0.10), ("직전 20일 +10% 이상", NT.r20p >= 0.10),
      ("동반 급등 3종목", NT.ns == 3), ("동반 4~5종목", NT.ns.between(4, 5)), ("동반 6종목 이상", NT.ns >= 6),
      ("전조(+10% 2종목)도 없던 완전 신규", NT.quiet == True),
      ("거래대금 100억 미만", NT.amt < 1e10), ("100억~500억", (NT.amt >= 1e10) & (NT.amt < 5e10)), ("500억 이상", NT.amt >= 5e10)]
t2 = table(rows_of([(l, NT[m]) for l, m in sp]), H)
# 상따 — 테마 소속은 종가와 무관하게 판정(풀린 종목이 '단독'으로 빠지지 않게)
EV = pd.read_csv(R / "events.csv", parse_dates=["date"])
th = pd.read_csv(R / "themes.csv", dtype={"code": str})
mm = th.merge(EV[["theme", "date", "new"]], on="theme")
mm = mm.sort_values("new", ascending=False).drop_duplicates(["code", "date"])
TT = T[T.touch].merge(mm[["code", "date", "new"]].rename(columns={"new": "tnew"}), on=["code", "date"], how="left")
TT["tg"] = np.where(TT.tnew.isna(), "단독", np.where(TT.tnew == True, "새테마", "진행테마"))
rows = []
for lab, m in [("새 테마 첫날 종목", TT.tg == "새테마"), ("이미 뜬 테마 종목", TT.tg == "진행테마"), ("테마 없이 혼자", TT.tg == "단독")]:
    x = TT[m].copy()
    ent = np.minimum(x.pc * (1 + x.lim), x.h)
    g = x.o1 / ent - 1 - 0.0023; c = x.c1 / ent - 1 - 0.0023
    rows.append([lab, f"{len(x):,}", f"{x.up.mean()*100:.0f}%", f"{(x.c[~x.up] / ent[~x.up] - 1).mean()*100:+.1f}%", cell(g), cell(c)])
t3 = table(rows, ["상한가 따라잡기 대상", "표본", "상한가로 마감", "풀린 날 당일 손실", "다음날 시가 매도", "다음날 종가"])
# 청산
x = NT
ex = [("다음날 시가 매도", x.gap1), ("갭상승이면 시가, 갭하락이면 종가까지", pd.Series(np.where(x.gap1 > 0, x.gap1, x.ret1))),
      ("다음날 +10% 지정가, 못 닿으면 종가", pd.Series(np.where(x.hi1 >= 0.10, 0.10 - 0.0023, x.ret1))), ("5일 보유", x.ret5)]
t4 = table([[l, cell(v)] for l, v in ex], ["청산 방법 (① 기준)", "평균 / 승률 / PF"])
# 테마군별
G = pd.read_csv(W / "groups.csv")
t5 = table([[r.g, r.n, r.cell_g1, r.cell_c1, r.cell_c3, r.cell_c5, r.m5, r.nu, f"{r.on} / {r.o5}", r.top, r.best, r.worst] for r in G.itertuples()],
           ["테마군", "표본", "다음날 시가", "다음날 종가", "3일", "5일", "5일 중앙값", "연속 상한가", "이미 뜬 테마 대장 표본 / 5일", "자주 나온 테마(새 테마 첫날 횟수)", "5일 최고", "5일 최악"])
# 대표 사례
feat = set()
lk = NT[(NT.date == "2023-08-01") & (NT.theme == "초전도체")]
feat |= set(lk.code + "_" + lk.date.dt.strftime("%Y%m%d"))
r = NT[NT.date >= "2020"]
for sub in [r.nlargest(6, "ret5"), r.nsmallest(6, "ret5"), r.nsmallest(3, "gap1"), NT[NT.date >= "2026-06"].tail(6)]:
    feat |= set(sub.code + "_" + sub.date.dt.strftime("%Y%m%d"))
facts = {"base": base, "n_nt": len(NT), "worst_g1": float(NT.gap1.min()), "worst_c5": float(NT.ret5.min()), "p_gap_m5": float((NT.gap1 <= -0.05).mean())}
json.dump(facts, open(W / "facts.json", "w"), ensure_ascii=False)
open(W / "tables.md", "w").write("\n\n".join([t1[0], t2[0], t3[0], t4[0]]))
open(W / "groups.md", "w").write(t5[0])
cards = json.load(open(W / "gal.json"))
keys = {c["k"] for c in cards}
feat = sorted(feat & keys)
summ = f"""<details class="sum" open><summary>결과 요약 (2010-01 ~ {base['asof']}, 칸 = 평균 / 승률 / PF, 거래비용 0.23% 반영)</summary>
<p class="key"><b>한 줄 결론</b>: 돈이 되는 건 <b>'상한가로 마감했는가'</b>입니다. 상한가 마감 종목을 종가에 사서 <b>다음날 시가에 파는 것</b>이 평균 +4~5%, 승률 약 75%. 상한가를 못 간 장대양봉 종가 베팅은 평균 0% 근처(Jin이 겪은 2~6% 고가 후 밀림과 같음). '새 테마 첫날'은 다음날 시가 성적은 단독 상한가와 비슷하지만 <b>3~5일 들고 갈 때</b> 더 낫고, 이미 뜬 테마의 재발화는 5일 보유 시 거의 0입니다. 아무 날 기준: 다음날 {base['ret1']*100:+.2f}%, 5일 {base['ret5']*100:+.2f}%.</p>
<b>1. 그룹 비교</b>{t1[1]}<b>2. 새 테마 첫날 대장 상한가(①) 조건별</b>{t2[1]}<b>3. 상한가 따라잡기(장중 상한가 가격에 매수, 풀린 날 포함)</b>{t3[1]}<b>4. 청산 방법</b>{t4[1]}<b>5. 테마군별 (① 새 테마 첫날 대장 상한가 종가 매수, 칸 = 평균 / 승률, 5일 수익 높은 순)</b>{t5[1]}<p class="key" style="color:var(--ink2)">테마군은 네이버 테마 263개를 15개로 묶은 것. 한 종목이 여러 테마에 걸치면 그날 가장 많이 같이 오른 테마 하나로 셈. 군별 표본이 40~180건이라 5일 수익 차이 2~3%p는 우연일 수 있음.</p>
<p class="key" style="color:var(--ink2)">한계: 지금 상장된 종목만(상장폐지 제외 → 실제보다 좋게 나옴), 테마 분류는 2026-12 네이버 기준(과거엔 다른 테마였을 수 있음), 일봉만 있어 상한가 잔량 때문에 종가에 못 사는 경우를 모름(점상 제외 줄 참고), '대장'과 '동반 급등'은 장 마감 후에 확정되는 정보.</p></details>"""
html = open(W / "tpl/page.html").read()
html = html.replace("__SUMMARY__", summ).replace("__LWC__", open(W / "lwc.js").read())
html = html.replace("__DATA__", json.dumps({"asof": base["asof"], "feat": feat, "yg": json.load(open(W / "yg.json")), "cards": cards}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
open(W / "page_out.html", "w").write(html)
print(len(feat), len(html))
