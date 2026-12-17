"""새 테마 첫날(갑자기 여러 종목 동반 급등) 종가 베팅 · 상한가 따라잡기 검증 (2010~).

입력: results_b4/pxL_*.parquet(~2026-12-08) + results_ns/px_recent.parquet(이후), results_ns/themes.csv(네이버 테마), idx.csv
출력: results_ns/trades.csv(종목-일 1줄), events.csv(테마-일 1줄), summary.json
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

BT = Path(__file__).parent
R = BT / "results_ns"
COST = 0.0023
START = pd.Timestamp("2010-01-01")
LIMDAY = pd.Timestamp("2015-06-15")
MIN_AMT = 3e9      # 당일 거래대금 30억
MIN_PX = 1000


def load_px():
    old = pd.concat([pd.read_parquet(BT / f"results_b4/pxL_{j}.parquet", columns=["code", "date", "o", "h", "l", "c", "v"]) for j in range(10)])
    new = pd.read_parquet(R / "px_recent.parquet")
    new["code"] = new.code.astype(str).str.zfill(6)
    last = old.date.max()
    # 수정주가 기준 맞추기: 겹치는 날 종가 비율로 옛 구간 보정
    ov = old[old.date == last][["code", "c"]].merge(new[new.date == last][["code", "c"]], on="code", suffixes=("_o", "_n"))
    ov["k"] = ov.c_n / ov.c_o
    adj = ov[(ov.k - 1).abs() > 0.02].set_index("code").k
    for c in ["o", "h", "l", "c"]:
        old[c] = old[c].astype(float)
    m = old.code.isin(adj.index)
    kk = old.loc[m, "code"].map(adj)
    for c in ["o", "h", "l", "c"]:
        old.loc[m, c] = old.loc[m, c] * kk
    print("adjusted codes", len(adj))
    px = pd.concat([old, new[new.date > last]], ignore_index=True)
    px = px[(px.o > 0) & (px.c > 0) & (px.v > 0)].sort_values(["code", "date"]).reset_index(drop=True)
    return px


def feats(px):
    g = px.groupby("code", sort=False)
    px["pc"] = g.c.shift(1)
    px["pdate"] = g.date.shift(1)
    px["r"] = px.c / px.pc - 1
    px["rh"] = px.h / px.pc - 1
    px["lim"] = np.where(px.date < LIMDAY, 0.15, 0.30)
    tol = 0.008
    px["up"] = px.r >= px.lim - tol            # 상한가 마감
    px["touch"] = px.rh >= px.lim - tol        # 장중 상한가 도달
    px["amt"] = px.c * px.v
    px["amt20"] = g.amt.transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())
    px["v20"] = g.v.transform(lambda s: s.shift(1).rolling(20, min_periods=10).mean())
    px["vr"] = px.v / px.v20
    px["hi252"] = g.h.transform(lambda s: s.shift(1).rolling(252, min_periods=120).max())
    px["lo252"] = g.l.transform(lambda s: s.shift(1).rolling(252, min_periods=120).min())
    px["r20p"] = g.c.transform(lambda s: s.shift(1) / s.shift(21) - 1)   # 직전 20일 수익률
    px["n"] = g.cumcount()
    # 이후 가격
    for k in [1, 2, 3, 5, 10]:
        px[f"c{k}"] = g.c.shift(-k)
    px["o1"] = g.o.shift(-1)
    px["h1"] = g.h.shift(-1)
    px["l1"] = g.l.shift(-1)
    px["d1"] = g.date.shift(-1)
    px["mx5"] = g.h.transform(lambda s: s[::-1].rolling(5, min_periods=1).max()[::-1].shift(-1))
    px["mn5"] = g.l.transform(lambda s: s[::-1].rolling(5, min_periods=1).min()[::-1].shift(-1))
    # 이상치: 하루 변동이 가격제한 + 3%를 넘으면 데이터 오류로 보고 그 종목-일 이후 10일 표시
    bad = (px.r.abs() > px.lim + 0.03) | (px.rh > px.lim + 0.03)
    px["bad"] = bad.groupby(px.code).transform(lambda s: s[::-1].rolling(11, min_periods=1).max()[::-1].astype(bool))
    return px


def main():
    import sys
    px = pd.read_parquet(sys.argv[1]) if len(sys.argv) > 1 else feats(load_px())
    ix = pd.read_csv(R / "idx.csv", parse_dates=["date"])
    ix["ir"] = ix.groupby("tk").Close.pct_change()
    ix["e60"] = ix.groupby("tk").Close.transform(lambda s: s.ewm(span=60, adjust=False).mean())
    ix["above60"] = ix.Close > ix.e60
    ixw = ix.pivot(index="date", columns="tk", values=["ir", "above60"])
    th = pd.read_csv(R / "themes.csv", dtype={"code": str})
    th["code"] = th.code.str.zfill(6)
    meta = pd.read_csv(BT / "results_b4/meta.csv", dtype={"code": str})
    try:
        lst = pd.read_csv(R / "listing.csv", dtype={"code": str})
        meta = pd.concat([lst, meta]).drop_duplicates("code")
    except FileNotFoundError:
        pass
    NAME = dict(zip(meta.code, meta.name))
    MKT = dict(zip(meta.code, meta.market))

    P = px[(px.date >= START - pd.Timedelta(days=60))].copy()
    P["valid"] = (P.n >= 60) & ((P.date - P.pdate).dt.days <= 6) & ~P.bad
    P["surge"] = P.valid & (P.r >= 0.10) & (P.c >= MIN_PX)
    # 테마-일 집계
    TM = th.merge(P[["code", "date", "surge", "up", "valid", "r", "r20p", "amt"]], on="code")
    TM = TM[TM.valid]
    TM["su"] = TM.surge & TM.up
    agg = TM.groupby(["theme", "date"]).agg(n=("code", "size"), ns=("surge", "sum"),
                                            nu=("su", "sum"),
                                            med20=("r20p", "median")).reset_index()
    agg["fire"] = (agg.ns >= np.maximum(3, np.ceil(agg.n * 0.10))) & (agg.nu >= 1) & (agg.n >= 5)
    # 새 테마 판정: 직전 20거래일(시장 기준) 안에 같은 테마 발화 없음 + 테마 중앙값 직전 20일 수익률 < +15%
    days = np.sort(P.date.unique())
    dpos = {d: i for i, d in enumerate(days)}
    agg["di"] = agg.date.map(dpos)
    fired = agg[agg.fire].sort_values(["theme", "di"])
    fired["prev_di"] = fired.groupby("theme").di.shift(1)
    fired["gap"] = fired.di - fired.prev_di
    # 직전 20일 안에 '2종목 이상 +10%'도 없었는지
    agg["ns2"] = agg.ns >= 2
    a2 = agg[agg.ns2].sort_values(["theme", "di"])
    a2["prev2"] = a2.groupby("theme").di.shift(1)
    fired = fired.merge(a2[["theme", "di", "prev2"]], on=["theme", "di"], how="left")
    fired["new"] = (fired.gap.isna() | (fired.gap > 20)) & (fired.med20.fillna(0) < 0.15)
    fired["quiet"] = fired.new & (fired.prev2.isna() | (fired.di - fired.prev2 > 20))  # 전조(+10% 2종목)도 없던 완전 신규
    fired = fired[fired.date >= START]
    print("fire", len(fired), "new", int(fired.new.sum()))

    # 종목-일 분류: 새 테마 > 진행 중 테마 > 단독
    mem = th.merge(fired[["theme", "date", "new", "quiet", "ns", "n"]], on=["theme"])
    mem = mem.merge(P[["code", "date", "surge"]], on=["code", "date"])
    mem = mem[mem.surge]
    best = mem.sort_values(["new", "ns"], ascending=False).drop_duplicates(["code", "date"])
    S = P[(P.date >= START) & P.valid & (P.c >= MIN_PX) & (P.amt >= MIN_AMT)].copy()
    S = S.merge(best[["code", "date", "theme", "new", "quiet", "ns", "n"]].rename(columns={"n": "tn"}), on=["code", "date"], how="left")
    S["grp"] = np.where(S.theme.isna(), "단독", np.where(S.new == True, "새테마", "진행테마"))
    # 테마 안 순위(대장 = 당일 상승률 1위, 같으면 거래대금)
    S["rk"] = np.nan
    t = S[S.theme.notna() & (S.r >= 0.10)].copy()
    t = t.sort_values(["theme", "date", "r", "amt"], ascending=[True, True, False, False])
    t["rk"] = t.groupby(["theme", "date"]).cumcount() + 1
    # 같은 날 대장 여러 테마에 걸치면 상위 순위
    S.loc[t.index, "rk"] = t.rk
    # 시장 국면
    S["mk"] = S.code.map(MKT).fillna("KOSDAQ")
    S["itk"] = np.where(S.mk == "KOSPI", "^KS11", "^KQ11")
    ir = ixw["ir"].stack().rename("ir").reset_index().rename(columns={"tk": "itk"})
    ab = ixw["above60"].stack().rename("ab60").reset_index().rename(columns={"tk": "itk"})
    S = S.merge(ir, on=["date", "itk"], how="left").merge(ab, on=["date", "itk"], how="left")
    # 결과 (종가 진입)
    for k in [1, 3, 5, 10]:
        S[f"ret{k}"] = S[f"c{k}"] / S.c - 1 - COST
    S["gap1"] = S.o1 / S.c - 1 - COST
    S["hi1"] = S.h1 / S.c - 1
    S["lo1"] = S.l1 / S.c - 1
    S["mx5r"] = S.mx5 / S.c - 1
    S["mn5r"] = S.mn5 / S.c - 1
    S["next_up"] = (S.c1 / S.c - 1) >= S.lim - 0.008  # 다음날 연속 상한가 (같은 제한폭 근사)
    S["pos52"] = (S.pc - S.lo252) / (S.hi252 - S.lo252)
    S["dd52"] = S.pc / S.hi252 - 1
    S["name"] = S.code.map(NAME)
    keep = ["code", "name", "date", "mk", "grp", "theme", "quiet", "ns", "tn", "rk", "r", "rh", "up", "touch", "lim", "pc", "o", "h", "l", "c", "amt", "vr",
            "r20p", "pos52", "dd52", "ir", "ab60", "gap1", "hi1", "lo1", "ret1", "ret3", "ret5", "ret10", "mx5r", "mn5r", "next_up", "o1", "h1", "c1"]
    S = S[(S.r >= 0.05) | S.touch][keep]
    S.to_csv(R / "trades.csv", index=False)
    fired.to_csv(R / "events.csv", index=False)
    # 비교 기준: 아무 날(거래대금 30억↑) 다음날·5일
    base = P[(P.date >= START) & P.valid & (P.c >= MIN_PX) & (P.amt >= MIN_AMT) & P.c1.notna()]
    bs = {"n": int(len(base)), "ret1": float((base.c1 / base.c - 1 - COST).mean()), "win1": float(((base.c1 / base.c - 1 - COST) > 0).mean()),
          "ret5": float((base.c5 / base.c - 1 - COST).mean()), "win5": float(((base.c5 / base.c - 1 - COST) > 0).mean())}
    json.dump({"base": bs, "asof": str(P.date.max().date())}, open(R / "base.json", "w"), ensure_ascii=False)
    print(bs)


if __name__ == "__main__":
    main()
