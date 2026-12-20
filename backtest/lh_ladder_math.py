"""lh_ladder2 결과에 방지침 2-1~2-4 수학 모델링 붙이기 → results_lh/ladder2_math.md"""
import sys
import numpy as np
import pandas as pd
from scipy import stats as st
sys.path.insert(0, "/mnt/project-files/backtest/renew")
import common as C
import lh_ladder2 as L

S = L.load_sets()
rng = np.random.default_rng(7)
MN = {"US": "미국 직전 주도주", "KR": "국내 직전 주도주", "IPO": "국내 신규상장 급등주"}
IDX = {}
ix = pd.read_parquet(L.B / "results_b4/idx.parquet")
for t in ("^KS11", "^KQ11"):
    s = ix[ix.tk == t].set_index("date").Close.sort_index(); IDX[t] = s
us = pd.read_csv(L.R / "px.csv.gz"); us = us[us.t == "^GSPC"]; IDX["^GSPC"] = pd.Series(us.c.values, index=pd.to_datetime(us.d))
meta = pd.read_csv(L.B / "results_b4/meta.csv", dtype={"code": str}).set_index("code")


def idx_of(m, tk):
    if m == "US":
        return IDX["^GSPC"]
    return IDX["^KQ11"] if str(meta.market.get(tk, "")).upper().startswith("KOSDAQ") else IDX["^KS11"]


def rets(m, kw):
    out = []
    for e in S[m]:
        r = L.sim(e, **kw)
        if r is None or r["out"] == "진행중":
            continue
        ret = r["cout"] / r["cin"] * (1 - L.COST) - 1
        d0 = pd.Timestamp(e["S"]["d"][r["i_first"]])
        s = idx_of(m, e["tk"]); s2 = s[s.index <= d0]
        above = bool(len(s2) > 200 and s2.iloc[-1] > s2.iloc[-200:].mean())
        out.append(dict(ret=ret, mae=r["mae"], hold=r["i_exit"] - r["i_first"], yr=d0.year, above=above, kind=e["kind"], era=e["era"], key=e["key"]))
    return pd.DataFrame(out)


def pf(r):
    w = r[r > 0].sum(); l = -r[r <= 0].sum()
    return w / l if l > 0 else np.inf


lines = []
P = C.P; F2 = C.F2
for m in ("US", "KR", "IPO"):
    lines.append(f"\n### {MN[m]}\n")
    base_kw = L.STR["E"][1]; nostop = {k: v for k, v in base_kw.items() if k != "stop"}
    E = rets(m, base_kw); E0 = rets(m, nostop); Bq = rets(m, L.STR["B"][1]); A = rets(m, {})
    # 2-1 표
    lines.append(C.HDR)
    for nm, D in [("E 1/3 익절+트레일+-70% 손절 (추천)", E), ("E 손절 없음", E0), ("B +20% 전량, 손절 없음", Bq), ("A 2년 보유 (비교)", A)]:
        lines.append(C.row(nm, C.stats(D.ret.values)))
    # 아무 날 기준: 같은 종목 신호 앞뒤 2년 안 아무 날 사서 E 중앙 보유일만큼 보유
    H = int(max(5, E.hold.median()))
    bb = []
    for e in S[m]:
        c = e["S"]["c"]; a = max(0, e["i0"] - 504); b = min(len(c) - H - 1, e["i0"] + 504)
        if b > a:
            bb += list(c[a + H:b + H] / c[a:b] - 1 - L.COST)
    lines.append(C.row(f"비교: 같은 종목 아무 날 {H}거래일 보유", C.stats(np.array(bb))))
    lines.append("")
    lines.append(C.oneline("추천(E+손절)", C.stats(E.ret.values)))
    yrs = E.groupby(E.yr // 5 * 5).ret.agg(["size", "mean", pf]).reset_index()
    lines.append("- 5년 구간별(추천): " + " / ".join(f"{int(r.yr)}~{int(r.yr)+4} {int(r['size'])}건 평균 {P(r['mean'])} PF {F2(r['pf'])}" for _, r in yrs.iterrows()))
    # 2-2-1 손절선 분석
    w0 = E0[E0.ret > 0].mae; l0 = E0[E0.ret <= 0].mae
    q = lambda s: f"평균 {P(s.mean())} · 중앙 {P(s.median())} · 하위10% {P(s.quantile(.1))} · 최악 {P(s.min())}" if len(s) else "—"
    lines.append(f"\n**손절선 분석** (평단 대비 보유 중 최대 낙폭, 손절 없이 돌렸을 때) — 이긴 거래 {len(w0)}건: {q(w0)} / 진 거래 {len(l0)}건: {q(l0)}\n")
    lines.append("| 손절(고점 대비 종가) | 평단 대비 약 | PF | 기대값 | 최악 | 잘리는 이긴 거래 |")
    lines.append("|---|---|---|---|---|---|")
    win_keys = set(E0[E0.ret > 0].key)
    for stp in [None, 0.33, 0.30, 0.27, 0.25, 0.22, 0.20, 0.15]:
        kw = dict(nostop); kw["stop"] = stp
        D = rets(m, kw) if stp else E0
        cut = 0
        if stp:
            for e in S[m]:
                if e["key"] in win_keys:
                    r = L.sim(e, **kw)
                    if r and r["out"] == "손절":
                        cut += 1
        lab = "없음" if stp is None else f"-{(1 - stp) * 100:.0f}%"
        avgc = "—" if stp is None else P(stp / 0.397 - 1, 0)
        lines.append(f"| {lab} | {avgc} | {F2(pf(D.ret))} | {P(D.ret.mean(), 2)} | {P(D.ret.min())} | {cut}/{len(win_keys)} |")
    # 2-2-2 베이지안
    n = len(E); w = int((E.ret > 0).sum())
    a, b = 1 + w, 1 + n - w
    lo, hi = st.beta.ppf([0.05, 0.95], a, b)
    lines.append(f"\n**승률 (베이지안 Beta(1,1))**: {w}/{n} = {w / n * 100:.0f}%, 90% 범위 {lo * 100:.0f}~{hi * 100:.0f}%, 50% 넘을 확률 {(1 - st.beta.cdf(.5, a, b)) * 100:.0f}%, 60% 넘을 확률 {(1 - st.beta.cdf(.6, a, b)) * 100:.0f}%" + (" ⚠ 표본 30건 미만" if n < 30 else ""))
    # 2-2-3 부트스트랩
    r = E.ret.values
    bs = r[rng.integers(0, n, (10000, n))].mean(1)
    t10 = r[rng.integers(0, n, (10000, 10))].sum(1) / 10
    lines.append(f"**부트스트랩 1만 번**: 건당 평균 하위 5% {P(np.percentile(bs, 5), 2)}, 평균이 마이너스일 확률 {(bs < 0).mean() * 100:.1f}% · 10회 매매(같은 금액) 누적 손실 확률 {(t10 < 0).mean() * 100:.0f}%, 최악 1% {P(np.percentile(t10, 1))}, 최악 5% {P(np.percentile(t10, 5))}")
    # 2-2-4 조건별
    def cell(D):
        return f"{len(D)}건 PF {F2(pf(D.ret))} 평균 {P(D.ret.mean())}" if len(D) else "0건"
    cond = [("첫 매수일 지수 200일선 위", E[E.above]), ("첫 매수일 지수 200일선 아래", E[~E.above])]
    if m != "IPO":
        cond += [("개별 악재(지수 -20% 이내)", E[E.kind == "개별"]), ("시장 하락 동반", E[E.kind == "시장"])]
    if m == "US":
        cond += [("닷컴 제외", E[E.era != "dot"])]
    lines.append("**조건별 (추천)**: " + " / ".join(f"{a}: {cell(D)}" for a, D in cond))
    # 2-2-5 켈리
    aw = r[r > 0].mean(); al = -r[r <= 0].mean(); p = w / n; bb_ = aw / al
    kelly = p - (1 - p) / bb_
    worst = -E.ret.min()
    risk = 0.015 / worst if worst > 0 else np.nan
    lines.append(f"**비중**: 켈리 {kelly * 100:.0f}% → 절반 켈리 {kelly / 2 * 100:.0f}%. 손절 넣은 최악 손실 {P(-worst)} 기준 계좌 위험 1.5%면 비중 {risk * 100:.1f}% → **제안 계좌 {min(kelly / 2, risk) * 100:.1f}%** (한 종목, 10분할 전체 금액)")
    lines.append(f"\nSUMMARY|{m}|{w / n * 100:.0f}|{lo * 100:.0f}|{hi * 100:.0f}|{F2(aw / al)}|{F2(pf(E.ret))}|{P(E.ret.mean(), 2)}|{P(np.percentile(bs, 5), 2)}|{min(kelly / 2, risk) * 100:.1f}|{n}")
open(L.R / "ladder2_math.md", "w").write("\n".join(lines))
print("\n".join(lines))
