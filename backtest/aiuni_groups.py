"""지수보다 강하거나 버틴 종목만 사업 공통점(세부 그룹)으로 묶기. 나스닥100 전저점(11/20) 재시험 구간 포함"""
import json
from pathlib import Path
import pandas as pd
D = Path(__file__).parent / "results_aiuni"
px = pd.read_csv(D / "px.csv.gz"); cl = px.pivot(index="date", columns="tk", values="Close").sort_index()
rk = pd.read_csv(D / "rank.csv").set_index("tk")
PK, LOW, SWH = "2026-10-06", "2026-11-20", "2026-12-03"   # 나스닥100 고점, 전저점, 직전 반등 고점
last = cl.index[-1]
GRP = {
 "사이버보안 SW: 탐지·대응(엔드포인트·관제)": "S CRWD RPD",
 "사이버보안 SW: 취약점·노출 관리": "TENB QLYS",
 "사이버보안 SW: 네트워크·방화벽·SASE": "PANW FTNT CHKP ZS FFIV NET",
 "사이버보안 SW: 신원·데이터 보호": "OKTA VRNS",
 "보안 하드웨어: 칩(PQC·보안부팅)": "LSCC RMBS",
 "네트워크 장비(스위치·라우터)": "CSCO ANET HPE",
 "데이터센터 냉각": "MOD VRT NVT",
 "데이터센터 부지(리츠)": "EQIX DLR",
 "발전사(원전·가스, 데이터센터 전력 판매)": "TLN NRG VST CEG",
 "AI 소프트웨어·플랫폼": "IBM PLTR APP SNOW",
 "빅테크 플랫폼": "META AMZN AAPL GOOGL MSFT TSLA",
 "맞춤형 AI칩·전원칩": "AVGO MPWR",
 "엣지·차량·산업용 칩": "SYNA NXPI QCOM TXN",
 "산업 자동화·로봇": "HON ISRG DE ROK",
}
g_of = {t: g for g, s in GRP.items() for t in s.split()}
n = cl["^NDX"]
def r(t, a): return cl.loc[last, t] / cl.loc[a, t] - 1
nd = {k: r("^NDX", d) for k, d in [("pk", PK), ("low", LOW), ("sw", SWH)]}
print("NDX", {k: round(v * 100, 1) for k, v in nd.items()}, "전저점", round(n[LOW]), "현재", round(n[last]))
rows = []
for t in rk.index:
    if t not in cl or pd.isna(cl.loc[PK, t]): continue
    a, b, c = r(t, PK), r(t, LOW), r(t, SWH)
    strong = a > nd["pk"] and c > nd["sw"]           # 고점 이후도, 최근 재하락 구간(12/3→)도 지수보다 나음
    rows.append(dict(tk=t, grp=g_of.get(t, "기타"), theme=rk.loc[t, "theme"], r_pk=a, r_low=b, r_sw=c, above_low=cl.loc[last, t] > cl.loc[LOW, t],
                     a60=rk.loc[t, "above60"], strong=strong))
df = pd.DataFrame(rows)
s = df[df.strong]
print("통과", len(s), "/", len(df))
out = []
for gname, x in s.groupby("grp"):
    tot = df[df.grp == gname]
    out.append(dict(grp=gname, n=len(x), tot=len(tot), r_pk=x.r_pk.median(), r_sw=x.r_sw.median(), tks=list(x.sort_values("r_pk", ascending=False).tk)))
o = pd.DataFrame(out).sort_values(["n", "r_pk"], ascending=False)
for _, x in o.iterrows():
    print(f"{x.grp} | {x.n}/{x.tot} | 고점이후 {x.r_pk*100:+.1f} | 12/3이후 {x.r_sw*100:+.1f} | {' '.join(x.tks)}")
print(s[s.grp == "기타"][["tk", "theme"]].to_string())
for t in s.sort_values("r_pk", ascending=False).itertuples(): print(t.tk, t.grp[:12], f"{t.r_pk*100:+.1f} {t.r_low*100:+.1f} {t.r_sw*100:+.1f}", t.a60)
df.to_csv(D / "groups.csv", index=False)
