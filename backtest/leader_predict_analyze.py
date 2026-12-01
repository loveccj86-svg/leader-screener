import sys
import numpy as np, pandas as pd
from pathlib import Path
OUT = Path(__file__).parent / "results_leaders"
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
for mkt in ["kr", "us"]:
    d = pd.read_csv(OUT / f"predict_{mkt}.csv.gz")
    d = d[d.amt20 >= (50e8 if mkt == "kr" else 20e6)]
    d = d[d.date >= "2010-01-01"]
    def st(g):
        return pd.Series({"n": len(g), "2배확률": (g.fwd_max >= 2).mean(), "3배확률": (g.fwd_max >= 3).mean(),
                          "지수대비 중위": g.fwd_rel.median(), "1년수익 평균": g.fwd_ret.mean(),
                          "-30%이하 확률": (g.fwd_ret <= -0.3).mean(), "MDD중위": g.fwd_mdd.median()})
    print(f"\n################ {mkt.upper()}  관측 {len(d)}  종목 {d.sym.nunique()}  기간 {d.date.min()}~{d.date.max()}")
    print("기준(전체)", st(d).round(3).to_dict())
    feats = {
        "RS6 백분위": pd.cut(d.rs6_pct, [0, .5, .8, .9, .95, 1.0001], labels=["<50", "50-80", "80-90", "90-95", "95+"]),
        "52주고가대비": pd.cut(d.from_52h, [-1, -.4, -.25, -.15, -.05, 0.001], labels=["<-40%", "-40~-25", "-25~-15", "-15~-5", "-5~0"]),
        "최근20일 역사적신고가": d.ath20,
        "정배열(20>60>120,종가>20)": d.trend,
        "거래대금 20/120일": pd.cut(d.amt_ratio, [0, .8, 1.2, 2, 3, 999], labels=["<0.8", "0.8-1.2", "1.2-2", "2-3", "3+"]),
        "런업(1년저점대비)": pd.cut(d.runup, [0, 1.5, 2, 3, 999], labels=["<1.5", "1.5-2", "2-3", "3+"]),
        "지수 EMA200 위": d.idx_e200,
        "지수 52주고점대비": pd.cut(d.idx_dd, [-1, -.2, -.1, -.05, 0.001], labels=["<-20%", "-20~-10", "-10~-5", "-5~0"]),
    }
    for k, f in feats.items():
        print("--", k); print(d.groupby(f, observed=True).apply(st, include_groups=False).round(3).to_string())
    base = (d.rs6_pct >= .9) & (d.from_52h >= -.15) & d.trend
    combos = {
        "A: RS상위10% & 52주고가 -15%이내 & 정배열": base,
        "B: A + 최근20일 역사적신고가": base & d.ath20,
        "C: A + 거래대금 20/120 ≥1.5": base & (d.amt_ratio >= 1.5),
        "D: A + 신고가 + 거래대금≥1.5": base & d.ath20 & (d.amt_ratio >= 1.5),
        "E: 지수 조정(52주고점 -10%↓) 중 52주고가 -10%이내": (d.idx_dd <= -.1) & (d.from_52h >= -.10),
        "F: E + RS상위10%": (d.idx_dd <= -.1) & (d.from_52h >= -.10) & (d.rs6_pct >= .9),
    }
    print("\n== 조합")
    print(pd.DataFrame({k: st(d[m]) for k, m in combos.items()}).T.round(3).to_string())
    print("\n== 지수 상태별 (조합 B)")
    m = combos["B: A + 최근20일 역사적신고가"]
    reg = np.where(d.idx_e200 & d.idx_e60, "지수 EMA60·200 모두 위", np.where(d.idx_e200, "EMA200 위·EMA60 아래(조정)", "EMA200 아래(약세장)"))
    print(pd.concat({"전체": d.groupby(reg).apply(st, include_groups=False), "조합B": d[m].groupby(reg[m]).apply(st, include_groups=False)}).round(3).to_string())
    print("\n== 연도별 (조합 B vs 전체 2배확률)")
    y = d.date.str[:4]
    print(pd.DataFrame({"전체": d.groupby(y).apply(lambda g: (g.fwd_max >= 2).mean()), "조합B": d[m].groupby(y[m]).apply(lambda g: (g.fwd_max >= 2).mean()),
                        "조합B n": d[m].groupby(y[m]).size(), "B 지수대비중위": d[m].groupby(y[m]).fwd_rel.median()}).round(3).to_string())
