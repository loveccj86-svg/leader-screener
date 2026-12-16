"""주간 '시장보다 강한 종목' 보고: 상대강도 계산 → 사업 공통점(대분류·세부) 묶음 → 지난주 대비 신규·이탈 → 한 파일 HTML
사용: python aiuni_weekly.py OUT.html   (results_aiuni/px.csv.gz 필요, aiuni_fetch.py 로 수집)
강한 종목 = ① 기준 고점 이후 나스닥100보다 나음 ② 최근 10거래일도 나스닥100보다 나음 ③ 종가가 EMA60 위"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

B = Path(__file__).parent; D = B / "results_aiuni"; W = D / "weekly"; W.mkdir(exist_ok=True)
uni = json.loads((B / "aiuni_universe.json").read_text())
info = json.loads((D / "info.json").read_text()) if (D / "info.json").exists() else {}
px = pd.read_csv(D / "px.csv.gz")
from datetime import datetime
from zoneinfo import ZoneInfo
_ny = datetime.now(ZoneInfo("America/New_York"))
if _ny.hour < 17 and px.date.max() == _ny.strftime("%Y-%m-%d"):   # 장중에 받은 오늘 봉은 버림
    px = px[px.date < px.date.max()]
cl = px.pivot(index="date", columns="tk", values="Close").sort_index()
hi = px.pivot(index="date", columns="tk", values="High").sort_index()
dv = (px.Close * px.Volume).groupby(px.tk).apply(lambda s: s.tail(20).median())
ndx = cl["^NDX"].dropna(); spx = cl["^GSPC"].dropna(); sox = cl["^SOX"].dropna()
last = ndx.index[-1]; idx = list(ndx.index)
pk = ndx.loc[idx[-250]:].idxmax()
mode = "고점"
if idx.index(pk) > len(idx) - 11:                 # 지수가 신고가 근처면 고점 대신 60거래일 전 기준
    pk, mode = idx[-61], "60일"
rec = idx[-11]                                     # 최근 10거래일 시작
low = ndx.loc[pk:].idxmin()
R = lambda s, a: s[last] / s[a] - 1
m = dict(last=last, base=pk, mode=mode, rec=rec, ndx_r=R(ndx, pk), spx_r=R(spx, pk), sox_r=R(sox, pk), ndx_rec=R(ndx, rec),
         ndx_low=low, ndx_low_v=round(ndx[low]), ndx_last_v=round(ndx[last]), ndx_vs_low=ndx[last] / ndx[low] - 1)
rows = []
for t, u in uni.items():
    if t not in cl: continue
    c = cl[t].dropna()
    if len(c) < 130 or c.index[-1] != last or pk not in c.index or rec not in c.index: continue
    e20 = c.ewm(span=20, adjust=False).mean(); e60 = c.ewm(span=60, adjust=False).mean()
    r = R(c, pk); rr = R(c, rec)
    rows.append(dict(tk=t, big=u["big"], sub=u["sub"], ds=u["desc"], cap=round((info.get(t, {}).get("cap") or 0) / 1e9, 1),
                     r=r, rs=(1 + r) / (1 + m["ndx_r"]) - 1, rr=rr, rsr=(1 + rr) / (1 + m["ndx_rec"]) - 1,
                     r20=c[last] / c.iloc[-21] - 1, dd=c[last] / hi[t].dropna().tail(250).max() - 1,
                     a20=bool(c[last] > e20[last]), a60=bool(c[last] > e60[last]), sl=e60[last] / e60.iloc[-21] - 1,
                     lo=c.loc[pk:].min() / c[pk] - 1, dv=float(round(dv.get(t, np.nan) / 1e6, 0))))
df = pd.DataFrame(rows)
df["strong"] = (df.rs > 0) & (df.rsr > 0) & df.a60
df["hold"] = (df.rs > 0) & ~df.strong                # 고점 이후는 지수보다 낫지만 최근 또는 추세가 약함
df["sc"] = (df.rs.rank(pct=True) * 35 + df.rsr.rank(pct=True) * 20 + df.dd.rank(pct=True) * 20
            + (df.a20.astype(int) + df.a60.astype(int)) * 7.5 + (df.sl > 0).astype(int) * 10).round()
df = df.sort_values("sc", ascending=False)
# 지난주 대비
prev = sorted(p for p in W.glob("*.json") if p.stem < last)
pv = json.loads(prev[-1].read_text()) if prev else None
now = {r.tk: [r.big, r.sub] for r in df[df.strong].itertuples()}
(W / f"{last}.json").write_text(json.dumps(dict(date=last, strong=now), ensure_ascii=False))
if pv:
    old = pv["strong"]
    m["prev"] = pv["date"]
    m["new"] = [t for t in now if t not in old]
    m["out"] = [dict(tk=t, big=old[t][0], sub=old[t][1]) for t in old if t not in now]
    ob = {v[0] for v in old.values()}; nb = {v[0] for v in now.values()}
    m["big_new"], m["big_out"] = sorted(nb - ob), sorted(ob - nb)
# 대분류 요약
g = df.groupby("big").agg(n=("tk", "size"), k=("strong", "sum"), rs=("rs", "median"), a60=("a60", "mean")).reset_index()
g["k"] = g.k.astype(int); g = g.sort_values(["k", "rs"], ascending=False)
m["n"], m["k"] = len(df), int(df.strong.sum())
pcf = lambda v: round(float(v) * 100, 1)
out = []
for r in df.itertuples():
    out.append(dict(tk=r.tk, big=r.big, sub=r.sub, ds=r.ds, cap=r.cap, r=pcf(r.r), rs=pcf(r.rs), rr=pcf(r.rr), rsr=pcf(r.rsr), r20=pcf(r.r20),
                    dd=pcf(r.dd), a20=r.a20, a60=r.a60, sl=pcf(r.sl), lo=pcf(r.lo), dv=r.dv, sc=int(r.sc), st=bool(r.strong), hd=bool(r.hold)))
c2 = cl.loc[idx[max(0, idx.index(pk) - 60)]:]
ser = {"dates": list(c2.index)}
for t in list(df.tk) + ["^NDX"]:
    ser[t] = [None if pd.isna(v) else round(v, 1) for v in c2[t] / c2.loc[pk, t] * 100]
data = dict(meta=m, rows=out, bigs=g.round(4).to_dict("records"), ser=ser)
tpl = (B / "aiuni_weekly.tpl.html").read_text()
Path(sys.argv[1]).write_text(tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)))
print(json.dumps({k: v for k, v in m.items()}, ensure_ascii=False, default=str))
print(g.to_string(index=False))
for b, x in df[df.strong].groupby("big"): print(b, list(x.tk))
print("hold:", list(df[df.hold].tk))

# ---- 드라이브용 MD (세 칸 형식) ----
f = lambda v: f"{v*100:+.1f}%"
st = df[df.strong]
L = [f"---\ntags: [주식, 주간보고, 상대강도, 테마]\ndate: {last}\nhtml: {Path(sys.argv[1]).name}\nartifact: (별도 보관)\n---",
     f"# 시장보다 강한 종목 주간 보고 — {last} 종가", "",
     "## 조건 명세",
     f"- 기준일: {pk} ({'나스닥100 최근 1년 최고 종가일' if mode == '고점' else '지수가 신고가 부근이라 60거래일 전'}) → {last}. 최근 구간: {rec} → {last} (10거래일)",
     f"- 같은 기간 나스닥100 {f(m['ndx_r'])}, S&P500 {f(m['spx_r'])}, 반도체지수 {f(m['sox_r'])}, 나스닥100 최근 10일 {f(m['ndx_rec'])}. 나스닥100은 {low} 저점({m['ndx_low_v']:,}) 대비 {f(m['ndx_vs_low'])}",
     f"- 강한 종목 = 기준일 이후 나스닥100보다 나음 + 최근 10거래일도 나음 + 60일선 위. 유니버스 {m['n']}종목 중 {m['k']}개 통과",
     "- 데이터: 야후 일봉 수정주가(yfinance), GitHub Actions 수집", "",
     "## 결과 표", "| 묶음 | 강한/전체 | 세부 | 종목 (기준일 이후 / 최근 10일) |", "|---|---|---|---|"]
for b in g[g.k > 0].itertuples():
    for s_, x in st[st.big == b.big].groupby("sub", sort=False):
        L.append(f"| {b.big} | {b.k}/{b.n} | {s_} | " + ", ".join(f"{r.tk}{' (신규)' if r.tk in m.get('new', []) else ''} {f(r.r)}/{f(r.rr)}" for r in x.itertuples()) + " |")
L += ["", f"지난주({m.get('prev', '없음')}) 대비 빠진 종목: " + (", ".join(f"{o['tk']}({o['big']})" for o in m.get("out", [])) or "없음") if pv else "첫 주라 지난주 비교 없음",
      "", "종목별 사업 설명·전체 순위·트레이딩뷰 링크는 같은 이름 HTML에 있음.", "",
      "## 한계·반증", "- 유니버스는 테마 대표 종목을 직접 고른 것(빠진 강한 종목 있을 수 있음)",
      "- 약세장에서 덜 빠진 종목이 다음 상승장 주도주가 된다는 보장 없음 (2022 방어주 다수가 2023 반등장에서 뒤처짐)",
      "- 최근 급등 종목은 되돌림 위험. 묶음은 주력 사업 하나로만 분류", "- 매수 추천이 아니라 차트 강도 정리", "",
      "## 스크립트", "github.com/loveccj86-svg/leader-screener 브랜치 backtest-ema60 — backtest/aiuni_fetch.py, aiuni_weekly.py, aiuni_universe.json"]
Path(sys.argv[1]).with_suffix(".md").write_text("\n".join(L))
