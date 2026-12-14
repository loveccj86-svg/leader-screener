"""신규 상장주: 상장 직후 3거래일 이상 연속 급등 → 최고점 대비 -50~-60% 폭락 시 반등 폭.

대상: 2015-06-15(가격제한 ±30%) 이후 상장 (meta.first_date), 스팩 제외. yfinance 수정주가 일봉(results_b4/pxL_*).
급등 조건 (상장일부터 연속):
  상장일 종가 > 시초가, 이후 매일 종가 > 전일 종가 → 연속 일수 run ≥ 3
  연속 구간 최고가 / 상장일 시초가 - 1 = 급등폭 (≥ +30% / +50% / +100% 로 나눠 봄)
최고점: 상장일 ~ -50% 도달일까지의 최고가 (러닝 최고가)
이벤트: 최고점 대비 저가가 처음 -50% 이하가 된 날 (상장 후 250거래일 이내)
반등 측정: 진입가 = 최고점×0.5 (-50%), ×0.45 (-55%), ×0.4 (-60%) — 그 가격에 닿은 날부터
  이후 5·10·20·60일 최고가 / 진입가 - 1 (최대 반등), 그 기간 최저가 / 진입가 - 1 (추가 하락)
  바닥 기준: -50% 도달 후 60일 최저점에서 그 뒤 20일 최고가까지 반등폭
"""
import glob
from pathlib import Path
import numpy as np
import pandas as pd

BT = Path(__file__).parent
R = BT / "results_b4"
import sys
MKT = sys.argv[1] if len(sys.argv) > 1 else "KR"
START = "2015-06-15"  # 가격제한폭 ±30% 시행일 (미국은 같은 기간으로 비교)
if MKT == "US":
    OUT = BT / "results_us_ipo"
    px = pd.read_parquet(OUT / "px.parquet").sort_values(["code", "date"])
    sy = pd.read_csv(OUT / "symbols.csv", dtype=str).drop_duplicates("symbol").set_index("symbol")
    cal = pd.read_csv(OUT / "ipo_calendar.csv", dtype=str) if (OUT / "ipo_calendar.csv").stat().st_size > 5 else pd.DataFrame(columns=["symbol", "ipo_price", "priced_date"])
    cal = cal.dropna(subset=["symbol"]).drop_duplicates("symbol", keep="last").set_index("symbol")
    first = px.groupby("code").date.min().dt.strftime("%Y-%m-%d")
    meta = pd.DataFrame({"code": first.index, "first_date": first.values})
    meta["name"] = meta.code.map(sy["name"]).fillna(meta.code)
    meta["market"] = meta.code.map(sy["exchange"]).fillna("US")
    meta["is_ipo"] = meta.code.isin(cal.index)
    meta["ipo_price"] = pd.to_numeric(meta.code.map(cal["ipo_price"].str.replace("$", "", regex=False) if "ipo_price" in cal else None), errors="coerce")
    meta = meta[(meta.first_date >= START) & ~meta.name.str.contains(r"Acquisition|SPAC|Capital Corp|Merger", case=False, regex=True)]
else:
    OUT = BT / "results_ipo"
    meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
    meta = meta[(meta.first_date >= START) & ~meta.name.str.contains("스팩")]
    # 신규 상장이 아닌 것: 분할 재상장 / 데이터 시작일
    EXCL = {"효성화학", "두산퓨얼셀", "솔루스첨단소재", "SK이터닉스", "이지바이오"}
    meta = meta[~meta.name.isin(EXCL)]
    px = pd.concat([pd.read_parquet(f, columns=["code", "date", "o", "h", "l", "c", "v"]) for f in sorted(glob.glob(str(R / "pxL_*.parquet")))])
    meta["is_ipo"], meta["ipo_price"] = True, np.nan
OUT.mkdir(exist_ok=True)
codes = set(meta.code)
px = px[px.code.isin(codes)].sort_values(["code", "date"])
px["date"] = px.date.dt.strftime("%Y-%m-%d")
META = meta.set_index("code")

rows = []
LV = {"-50": 0.5, "-55": 0.45, "-60": 0.4}
for code, x in px.groupby("code", sort=False):
    mrow = META.loc[code]
    x = x[(x.o > 0) & (x.v > 0)].reset_index(drop=True)
    if len(x) < 10 or x.date.iloc[0] > mrow.first_date[:10] if False else len(x) < 10:
        continue
    o, h, l, c, d = (x[k].to_numpy(float) for k in "ohlc") + (x.date.to_numpy(),) if False else (x.o.to_numpy(float), x.h.to_numpy(float), x.l.to_numpy(float), x.c.to_numpy(float), x.date.to_numpy())
    n = len(c)
    # 연속 상승 일수
    if not c[0] > o[0]:
        run = 0
    else:
        run = 1
        while run < n and c[run] > c[run - 1]:
            run += 1
    if run < 3:
        continue
    open0 = o[0]
    surge = h[:run].max() / open0 - 1
    # 최고점 대비 -50% 첫 도달
    pk, pki, hit = h[0], 0, None
    for i in range(1, min(n, 250)):
        if l[i] <= pk * 0.5:
            hit = i
            break
        if h[i] > pk:
            pk, pki = h[i], i
    base = dict(code=code, name=mrow["name"], market=mrow.market, list_date=d[0], open0=open0, run=run, surge=surge,
                peak_date=d[pki], peak=pk, peak_vs_open=pk / open0 - 1, peak_in_run=pki < run,
                is_ipo=bool(mrow.is_ipo), ipo_price=mrow.ipo_price, open_vs_ipo=open0 / mrow.ipo_price - 1 if mrow.ipo_price and mrow.ipo_price > 0 else np.nan,
                amt20=float(np.median((x.v.to_numpy(float) * c)[:20])))
    if hit is None:
        rows.append({**base, "hit": False, "now_dd": l[: min(n, 250)].min() / pk - 1})
        continue
    r = {**base, "hit": True, "hit_date": d[hit], "days_peak_to_hit": hit - pki}
    for k, f in LV.items():
        lv = pk * f
        # 해당 가격에 처음 닿은 날 (hit 이후)
        j = next((t for t in range(hit, n) if l[t] <= lv), None)
        r[f"t{k}"] = d[j] if j is not None else None
        for w in (5, 10, 20, 60):
            if j is None or j + 1 >= n:
                r[f"mx{k}_{w}"] = r[f"mn{k}_{w}"] = np.nan
                continue
            e = min(n, j + 1 + w)
            # 진입일 당일 고가는 진입 전일 수 있어 제외, 다음날부터
            r[f"mx{k}_{w}"] = h[j + 1:e].max() / lv - 1
            r[f"mn{k}_{w}"] = min(l[j:e].min(), lv) / lv - 1
            r[f"full{k}_{w}"] = (j + w) < n
    # 바닥 기준 반등
    e = min(n, hit + 61)
    b = hit + int(np.argmin(l[hit:e]))
    r["trough_date"], r["trough_dd"] = d[b], l[b] / pk - 1
    r["trough_reb20"] = h[b + 1:min(n, b + 21)].max() / l[b] - 1 if b + 1 < n else np.nan
    r["days_hit_to_trough"] = b - hit
    rows.append(r)

E = pd.DataFrame(rows)
E.to_csv(OUT / "ipo_crash_events.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 200)
print("3일+ 연속급등 상장주:", len(E), " -50% 도달:", int(E.hit.sum()))
for th in (0.3, 0.5, 1.0):
    s = E[(E.surge >= th)]
    print(f"\n### 급등폭 ≥ +{th*100:.0f}%: {len(s)}종목, -50% 도달 {int(s.hit.sum())} ({s.hit.mean()*100:.0f}%)")
    s = s[s.hit]
    for k in LV:
        reached = s[s[f"t{k}"].notna()]
        line = [f"{k}% 도달 {len(reached)}"]
        for w in (5, 10, 20, 60):
            y = reached[f"mx{k}_{w}"].dropna()
            if len(y):
                line.append(f"{w}일 최대반등 중앙 {y.median()*100:.0f}% 평균 {y.mean()*100:.0f}% 최대 {y.max()*100:.0f}% | +10%↑ {(y>=.1).mean()*100:.0f}% +20%↑ {(y>=.2).mean()*100:.0f}%")
        print("  " + "\n     ".join(line))
    print(f"  바닥: 중앙 {s.trough_dd.median()*100:.0f}%, 바닥까지 {s.days_hit_to_trough.median():.0f}일, 바닥후 20일 반등 중앙 {s.trough_reb20.median()*100:.0f}%")
