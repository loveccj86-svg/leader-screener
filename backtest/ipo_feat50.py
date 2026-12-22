"""−50% 첫 터치일에 알 수 있던 특성으로 '−50%에서 반등(−55% 전에 −50% 가격 +10%)' vs '−55%까지 더 빠짐' 가르기.
+ 1차 매수가 대비 +10% 반등까지 추가 하락 폭·걸린 날(−50%/−55% 시작 둘 다). 국내 신규상장(핵심 급등주 + 넓은 표본)."""
import numpy as np, pandas as pd
import ipo_broad as BR, ipo_cond as Q
from ipo_zone import lvls
ix = pd.read_parquet(Q.L.B / "results_b4/idx.parquet")
IDX = {t: ix[ix.tk == t].set_index("date").Close.sort_index() for t in ("^KS11", "^KQ11")}
META = BR.M
def ema(a, n):
    k = 2 / (n + 1); out = np.empty_like(a); e = a[0]
    for i, v in enumerate(a): e = v * k + e * (1 - k) if i else v; out[i] = e
    return out
def first_after(cond_arr, s, e):
    for i in range(s, e):
        if cond_arr(i): return i
    return None
rows = []
for ev in BR.EV:
    X = ev["S"]; d, o, h, l, c, v = X["d"], X["o"], X["h"], X["l"], X["c"], X["v"]; n = len(c)
    pk = ev["peak"]; ip = ev["i_pk"]; ih = ev["i0"] - 1; P50 = pk * 0.5; P55 = pk * 0.45
    e5 = ema(c, 5); e20 = ema(c, 20)
    # 결과: −50% 터치일 다음날부터 (터치일 포함 저가 −55%면 바로 하락형)
    out = None; i_out = None
    if l[ih] <= P55: out, i_out = "하락", ih
    else:
        for i in range(ih + 1, min(n, ih + 121)):
            hit_dn = l[i] <= P55; hit_up = h[i] >= P50 * 1.10
            if hit_dn and hit_up: out, i_out = "애매", i; break
            if hit_dn: out, i_out = "하락", i; break
            if hit_up: out, i_out = "반등", i; break
    if out is None: out = "120일 둘 다 없음" if ih + 120 < n else "진행중"
    # 특성 (터치일 종가까지 알 수 있는 값)
    seg = slice(ip, ih + 1)
    dd1 = (c[ip:min(ip + 3, ih + 1)].min() / pk - 1)                     # 고점 뒤 3일 안 최저 종가
    big = max(((o[i] - c[i]) / pk) for i in range(ip, ih + 1))          # 고점 대비 하루 음봉 몸통 최대
    side = int((c[ip:ih + 1] >= pk * 0.8).sum())                         # 고점 −20% 안에 머문 날(횡보)
    vol20 = v[max(0, ih - 20):ih].mean() if ih > 0 else np.nan
    vpk = v[ip] / (v[max(0, ip - 20):ip].mean() if ip > 0 else v[ip])
    tv = c[ih] * v[ih] / 1e8                                             # 터치일 거래대금(억)
    tv20 = (c[max(0, ih - 20):ih + 1] * v[max(0, ih - 20):ih + 1]).mean() / 1e8
    s = IDX["^KQ11"] if str(META.loc[ev["tk"]].market).upper().startswith("KOSDAQ") else IDX["^KS11"]
    s2 = s[s.index <= pd.Timestamp(d[ih])]
    above = bool(len(s2) > 200 and s2.iloc[-1] > s2.iloc[-200:].mean())
    rows.append(dict(key=ev["key"], name=ev["name"], core=ev["core"], yr=int(d[ih][:4]), out=out, d_out=(i_out - ih) if i_out is not None else np.nan,
        days_pk_hit=ih - ip, age=ih, surge=pk / o[0] - 1, dd3=dd1, big=big, side=side, side_ratio=side / max(1, ih - ip + 1),
        hit_close=c[ih] / P50 - 1, hit_day=c[ih] / c[ih - 1] - 1 if ih else np.nan, below5=c[ih] < e5[ih], e20gap=c[ih] / e20[ih] - 1,
        vol_hit=v[ih] / vol20 if vol20 else np.nan, vol_pk=vpk, tv=tv, tv20=tv20, above=above, ll=c[ih] / l[0] - 1, down_days=int(sum(1 for i in range(max(ip, ih - 9), ih + 1) if c[i] < c[i - 1]))))
F = pd.DataFrame(rows); F.to_csv(Q.L.R / "ipo_feat50.csv", index=False)
# 1차 매수가 대비 +10%: 1차 매수가 = 시작 가격(−50% 또는 −55%)
reb = []
for ev in BR.EV:
    X = ev["S"]; h, l, c = X["h"], X["l"], X["c"]; n = len(c); pk = ev["peak"]; ih = ev["i0"] - 1
    for lab, p0 in (("−50%", pk * 0.5), ("−55%", pk * 0.45)):
        f = next((i for i in range(ih, n) if l[i] <= p0), None)
        if f is None: continue
        mn = p0; got = None
        for i in range(f + 1, min(n, f + 253)):
            mn = min(mn, l[i - 1]) if i - 1 > f else min(mn, l[f])
            if h[i] >= p0 * 1.10: got = i; break
        if got is None:
            mn = min(mn, l[f:min(n, f + 253)].min()); live = f + 252 >= n
        reb.append(dict(key=ev["key"], core=ev["core"], start=lab, days=(got - f) if got else np.nan, mae=mn / p0 - 1, hit=got is not None, live=(got is None and f + 252 >= n)))
R = pd.DataFrame(reb); R.to_csv(Q.L.R / "ipo_reb10.csv", index=False)
print(F.out.value_counts(), F[F.core].out.value_counts())
