"""Jin 12/22 20:37: 수직 낙하 신규상장주 중 고점 대비 −85%까지 빠진 종목의 장기 반등.
수직 = 고점→−50% 5거래일 안 또는 하루 음봉이 고점의 30%+. −85%(또 −80/−90%) 첫 터치일 종가 매수 → 60/120/250/500일 뒤, 그 안 최고·최저."""
import numpy as np, pandas as pd
import ipo_broad as BR
COST = 0.0023
F = pd.read_csv("results_lh/ipo_feat50.csv").set_index("key")
rows = []
for e in BR.EV:
    f = F.loc[e["key"]]; vert = bool(f.days_pk_hit < 5 or f.big >= 0.3)
    X = e["S"]; h, l, c, d = X["h"], X["l"], X["c"], X["d"]; n = len(c); pk = e["peak"]
    # 고점은 상장 후 최고가(이벤트 고점). 이후 더 높은 고점이 나오면 그 뒤는 새 사이클 → 첫 −50% 이후 고점 갱신 없이 내려간 경우만
    for th in (0.80, 0.85, 0.90):
        j = None
        for i in range(e["i0"] - 1, n):
            if h[i] > pk: break
            if l[i] <= pk * (1 - th): j = i; break
        if j is None: continue
        r = dict(key=e["key"], name=e["name"], core=e["core"], vert=vert, th=th, date=d[j], days=j - e["i_pk"], yr=int(d[j][:4]))
        for H in (20, 60, 120, 250, 500):
            r[f"r{H}"] = c[j + H] / c[j] - 1 - COST if j + H < n else np.nan
            r[f"mx{H}"] = h[j + 1:j + H + 1].max() / c[j] - 1 if j + H < n else np.nan
            r[f"mn{H}"] = l[j + 1:j + H + 1].min() / c[j] - 1 if j + H < n else np.nan
        r["last"] = c[-1] / c[j] - 1; r["ndays"] = n - 1 - j
        rows.append(r)
D = pd.DataFrame(rows); D.to_csv("results_lh/ipo_v85.csv", index=False)
def s(x, col):
    y = x[col].dropna(); return f"{len(y)}건 중앙 {y.median()*100:+.0f}% 평균 {y.mean()*100:+.0f}% 플러스 {(y>0).mean()*100:.0f}%" if len(y) else "—"
for th in (0.80, 0.85, 0.90):
    for vert in (True, False):
        x = D[(D.th == th) & (D.vert == vert)]
        print(f"\n== −{th*100:.0f}% 첫 터치 · {'수직 낙하' if vert else '수직 아님'} {len(x)}건 (급등주 {x.core.sum()})")
        for H in (60, 120, 250, 500):
            y = x[f"mx{H}"].dropna()
            print(f"  {H}일: 종가 {s(x, f'r{H}')} | 최고 반등 중앙 {y.median()*100:+.0f}% (+50% 넘은 비율 {(y>=0.5).mean()*100:.0f}%, +100% {(y>=1).mean()*100:.0f}%) | 그 안 최저 중앙 {x[f'mn{H}'].dropna().median()*100:+.0f}%")
x = D[(D.th == 0.85) & D.vert].sort_values("date")
print(x[["name", "date", "days", "r60", "r250", "mx250", "mn250", "last", "ndays"]].round(2).to_string())
