"""기준봉 전략 × 지수 장세 — 어떤 지수 조건에서 매매해야 하나 (결과값만).

전략 (2015~2026, 전종목, 기준봉 봇 조건 500억+)
  E  EMA3/5/10 분할 + 전일 EMA10 장중 손절 + 평단 +5% 익절
  P  고점 -20/-25/-30% 분할 + 평단 +10% 익절 / -10% 종가 손절
지수: 종목 소속 시장 지수(KOSPI→^KS11, KOSDAQ→^KQ11), 기준봉 당일 종가 기준 (미래 정보 없음)
추가: 기준봉 다음날 장대음봉(종가 -7% 이하) 비율
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import ema, ladder  # noqa: E402
from b4_ema_ladder import sim as esim  # noqa: E402
from b4_engine import stats  # noqa: E402

R = Path(__file__).parent / "results_b4"


def index_regime():
    ix = pd.read_parquet(R / "idx.parquet")
    out = {}
    for tk, x in ix.groupby("tk"):
        x = x.sort_values("date").set_index("date")
        c = x.Close
        f = pd.DataFrame(index=c.index)
        for p in (5, 20, 60, 120):
            f[f"a{p}"] = c > c.ewm(span=p, adjust=False).mean()
        f["e20up"] = c.ewm(span=20, adjust=False).mean().diff() > 0
        f["r5"] = c.pct_change(5)
        f["r20"] = c.pct_change(20)
        f["dd52"] = c / c.rolling(250, min_periods=200).max() - 1
        f["chg"] = c.pct_change()
        f["nchg"] = f.chg.shift(-1)  # 다음날 지수 (판정용 아님, 참고)
        out[tk] = f
    return out


def main():
    px = pd.concat([pd.read_parquet(R / f"pxL_{j}.parquet") for j in range(10)]).sort_values(["code", "date"])
    meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    mk = dict(zip(meta.code, meta.market))
    REG = index_regime()
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    rows = []
    for code, x in px.groupby("code", sort=False):
        if len(x) < 200:
            continue
        o, h, l, c, amt = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "amt"])
        dts = x.date.to_numpy()
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= 500)
        e = {p: ema(c, p) for p in (3, 5, 10, 20)}
        tk = "^KS11" if mk.get(code) == "KOSPI" else "^KQ11"
        last_b = -99
        for b in np.where(base)[0]:
            if b < 130 or b + 2 >= len(c) or b - last_b <= 5:
                last_b = b if b - last_b <= 5 else last_b
                continue
            d = pd.Timestamp(dts[b])
            if code in first and d - first[code] < pd.Timedelta(days=180):
                continue
            last_b = b
            rE = esim(o, h, l, c, e, b, "intraday", 0.0, 0.05)
            st = {"pk": None}

            def lim2(i, kk, st=st, lad=(.20, .25, .30)):
                if st["pk"] is None or kk == 0:
                    st["pk"] = h[b:i].max()
                return st["pk"] * (1 - lad[kk])
            rP = ladder(o, h, l, c, b, lim2, tp=0.10, sl=0.10)
            rg = REG[tk]
            g = rg.loc[d] if d in rg.index else None
            rows.append(dict(code=code, date=str(d.date()), yr=d.year, mkt=tk, retE=rE["ret"] if rE else np.nan,
                             retP=rP["ret"] if rP else np.nan, d1=c[b + 1] / c[b] - 1,
                             d1big=(c[b + 1] / c[b] - 1) <= -0.07,
                             **({k: g[k] for k in ["a5", "a20", "a60", "a120", "e20up", "r5", "r20", "dd52", "chg", "nchg"]} if g is not None else {})))
    D = pd.DataFrame(rows)
    D.to_csv(R / "regime_eps.csv", index=False)
    return D


def S(y):
    y = y.dropna()
    s = stats(y)
    return f"{s['n']:>5} 승률{s['win']*100:4.0f}% 평균{s['avg']*100:+5.1f}% PF{s['pf']:5.2f}"


if __name__ == "__main__":
    D = main() if len(sys.argv) < 2 else pd.read_csv(R / "regime_eps.csv")
    D = D[D.yr >= 2015]
    print("전체 E", S(D.retE), "| P", S(D.retP), "| 다음날 -7%↓ 비율", round(D.d1big.mean(), 3))
    def show(name, key):
        print(f"\n== {name}")
        for k, g in D.groupby(key, observed=True):
            print(f"{str(k):>22} | E {S(g.retE)} | P {S(g.retP)} | 다음날 장대음봉 {g.d1big.mean()*100:4.1f}%")
    show("지수 > EMA5", "a5"); show("지수 > EMA20", "a20"); show("지수 > EMA60", "a60"); show("지수 > EMA120", "a120")
    show("EMA20 상승 중", "e20up")
    show("지수 20일 수익률", pd.cut(D.r20, [-1, -0.08, -0.03, 0, 0.03, 0.08, 1]))
    show("지수 5일 수익률", pd.cut(D.r5, [-1, -0.04, -0.015, 0, 0.015, 0.04, 1]))
    show("지수 52주 고점 대비", pd.cut(D.dd52, [-1, -0.2, -0.1, -0.05, 0.001]))
    show("기준봉 당일 지수 등락", pd.cut(D.chg, [-1, -0.02, -0.005, 0.005, 0.02, 1]))
    D["combo"] = np.where(D.a20 & D.a60, "20·60 위", np.where(~D.a20 & D.a60, "20 아래·60 위(눌림)", np.where(D.a20 & ~D.a60, "20 위·60 아래(반등)", "20·60 아래")))
    show("조합", "combo")
    show("(참고, 미래) 다음날 지수 등락", pd.cut(D.nchg, [-1, -0.02, -0.005, 0.005, 0.02, 1]))
