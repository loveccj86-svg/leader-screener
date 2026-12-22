"""상장폐지 포함 신규상장 이벤트 (marcap 일별 시세, 2004~2026). 수직 낙하 −85% 단타 다듬기용.
데이터: Horororong/quant-marcap-runner data/krx_equities/yearly/marcap-YYYY.parquet → /home/user/ext/pq/YYYY.parquet
수정주가 = (Close−Changes)/전일 Close 로 조정계수(uptrend_pullback/prep.py 방식)."""
import glob, pickle
import numpy as np, pandas as pd
P = "/home/user/ext/pq/"
cols = ["Date", "Code", "Name", "Market", "Open", "High", "Low", "Close", "Volume", "Changes", "Marcap"]
d = pd.concat([pd.read_parquet(f, columns=cols) for f in sorted(glob.glob(P + "20*.parquet"))])
d = d[d.Market.isin(["KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"])]
d["Code"] = d.Code.astype(str); d["Name"] = d.Name.astype(str)
d = d[d.Code.str.endswith("0") & ~d.Name.str.contains("스팩|기업인수목적|리츠|맥쿼리|인프라|유전$|선박")]
d = d.drop_duplicates(["Code", "Date"], keep="last").sort_values(["Code", "Date"])
LAST = d.Date.max()
first = d.groupby("Code").Date.min()
new = set(first[first >= "2005-06-15"].index)          # 2004년 데이터가 있으니 2005-06 이후 처음 보이는 코드 = 신규상장
d = d[d.Code.isin(new)]
pc = d.groupby("Code").Close.shift(1); f = ((d.Close - d.Changes) / pc).fillna(1.0)
f = f.where((f - 1).abs() > 0.004, 1.0); f = f.where((f > 0.005) & (f < 200), 1.0)
cf = f.groupby(d.Code).cumprod(); adj = cf.groupby(d.Code).transform("last") / cf
d["adj"] = adj
ev = []
for code, g in d.groupby("Code", sort=False):
    g = g[(g.Open > 0) & (g.Close > 0) & (g.Volume > 0)]
    if len(g) < 30: continue
    a = g.adj.values; o, h, l, c = (g[k].values.astype(float) * a for k in ("Open", "High", "Low", "Close"))
    h = np.maximum.reduce([h, o, c]); l = np.minimum.reduce([l, o, c])
    dt = g.Date.dt.strftime("%Y-%m-%d").values; n = len(c)
    pk = h[0]; ipk = 0; hit = None
    for i in range(1, min(n, 250)):
        if l[i] <= pk * 0.5: hit = i; break
        if h[i] > pk: pk = h[i]; ipk = i
    if hit is None: continue
    big = max((o[i] - c[i]) / pk for i in range(ipk, hit + 1))
    vert = (hit - ipk) < 5 or big >= 0.3
    delist = g.Date.iloc[-1] < LAST - pd.Timedelta(days=10)
    ev.append(dict(tk=code, name=g.Name.iloc[-1], list_d=dt[0], peak=pk, i_pk=ipk, hit=hit, vert=vert, delist=bool(delist), last_d=dt[-1],
                   mc_pk=float(g.Marcap.values[ipk]), S=dict(d=dt, o=o, h=h, l=l, c=c)))
pickle.dump(ev, open("/home/user/w/ipo_mc_ev.pkl", "wb"))
E = pd.DataFrame([{k: v for k, v in e.items() if k != "S"} for e in ev])
print(len(new), "신규상장 /", len(E), "−50% 이벤트 / 수직", E.vert.sum(), "/ 상장폐지", E.delist.sum(), "/ 수직·상폐", (E.vert & E.delist).sum())
