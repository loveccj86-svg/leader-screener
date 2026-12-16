"""thm.json·strategy.json·leader.json·kr.json → 한 파일 HTML. 사용: python thm_page.py OUT.html"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
D = Path(__file__).parent / "results_thm"
J = json.loads((D / "thm.json").read_text()); S = json.loads((D / "strategy.json").read_text())
L = json.loads((D / "leader.json").read_text()); K = json.loads((D / "kr.json").read_text())
EXM = {"NYQ": "NYSE", "NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "PCX": "AMEX", "ASE": "AMEX", "BTS": "CBOE"}
tv = {t: f"{EXM.get(v.get('exc'), 'NASDAQ')}:{t.replace('-', '.')}" for t, v in J["tickers"].items() if not t.startswith("^")}
tv["LSCC"] = "NASDAQ:LSCC"
R = lambda v, n=3: None if v is None or v != v else round(v, n)


def thin(a, k=2):
    return None if a is None else [a[i] for i in range(0, len(a), k)]


cases = []
for c in J["cases"]:
    ld = c.get("ld") or {}; lf = c.get("ldf") or {}
    sus = None
    if c["kind"] == "조정": sus = c.get("held")
    elif c["kind"] == "약세분기": sus = None if c.get("f63") is None else c["f63"] > 0
    cases.append(dict(id=c["id"], k=c["kind"], y=c["year"], th=c["th"], ty=c["type"], etf=c["etf"], a=c["a"], b=c["b"], t=c.get("t"), q=c.get("q"),
                      og=c["ongoing"], ndx=R(c["ndx"]), mdd=R(c.get("ndx_mdd")), n=c["n"], med=R(c["med"]), ex=R(c["ex"]), br=R(c["br"]),
                      ex2=R(c.get("ex2")), held=c.get("held"), sus=sus, f21=R(c.get("f21")), f63=R(c.get("f63")), f126=R(c.get("f126")), f252=R(c.get("f252")),
                      rk=c.get("rk12"), ld=None if not ld else dict(tk=ld["tk"], r=R(ld["r"]), ath=ld["ath"], hi52=ld["hi52"], keep=ld["keep"],
                      a20=R(ld["a20"], 2), a20dn=R(ld.get("a20_dn"), 2), br20=ld["br20"], br60=ld["br60"], sl60=R(ld["sl60"]), dd=R(ld["dd"]),
                      f60=ld["first60_after"], r60=R(ld["r_to60"]), f63=R(ld["f63"]), f126=R(ld["f126"]), f252=R(ld["f252"]),
                      keepF=lf.get("keep") if lf else None, br20F=lf.get("br20") if lf else None),
                      ser=dict(x=c["ser"]["x"], ndx=thin(c["ser"]["ndx"]), th=thin(c["ser"]["th"]), ld=thin(c["ser"].get("ld")))))

# ---- 지속/꺾임 특징 ----
df = pd.DataFrame([dict(k=c["k"], ty=c["ty"], up=c["med"] > 0, full=c["br"] >= 0.999, big=c["ex"] >= 0.20, held=c["held"], sus=c["sus"],
                        f126=c["f126"], rk=c["rk"], ath=(c["ld"] or {}).get("ath"), keep=(c["ld"] or {}).get("keep"),
                        sl=(c["ld"] or {}).get("sl60")) for c in cases if not c["og"] and c["k"] != "현재"])
feat = []
def grp(name, mask, sub):
    g = sub[mask]
    if not len(g): return
    feat.append(dict(f=name, k=sub.k.iloc[0], n=int(len(g)), nh=int(g.sus.notna().sum()), sus=R(g.sus.dropna().astype(float).mean(), 2),
                     f126=R(g.f126.median()), f126p=R((g.f126.dropna() > 0).mean(), 2), lead=R((g.rk.dropna() <= 5).mean(), 2)))
for k in ("조정", "약세분기"):
    sub = df[df.k == k].reset_index(drop=True)
    grp("전체", sub.k == k, sub)
    for ty in ("성장", "방어", "경기·가치"): grp(f"유형: {ty}", sub.ty == ty, sub)
    grp("테마 중앙값이 플러스(실제로 오름)", sub.up, sub); grp("테마 중앙값 마이너스(덜 빠짐)", ~sub.up, sub)
    grp("구성종목 100%가 지수보다 강함", sub.full, sub); grp("지수 대비 +20% 이상", sub.big, sub)
    grp("대장주 역사적 신고가 갱신", sub.ath == True, sub); grp("대장주 신고가 아님", sub.ath != True, sub)  # noqa: E712
    grp("대장주 20EMA 종가 이탈 없음", sub.keep == 20, sub); grp("대장주 60EMA까지 지킴", sub.keep.isin([20, 60]), sub)
    grp("대장주 60EMA도 이탈", ~sub.keep.isin([20, 60]), sub)
    grp("대장주 60EMA 상승 중(구간 끝)", sub.sl > 0, sub)

# 20EMA 분할매수: 대장 keep 그룹별
cm = {c["id"]: c for c in cases}
strat = {"rules": S["rules"], "hold": S["hold"], "now": S["now"], "bykeep": {}, "worst": {}, "bytype": {}}
for rule in "ABC":
    tr = pd.DataFrame([t for t in S["trades"][rule] if t.get("filled")])
    tr = tr[tr.r == tr.r]
    tr["keep"] = tr.case.map(lambda i: (cm[i]["ld"] or {}).get("keep") or 999)
    tr["ty"] = tr.case.map(lambda i: cm[i]["ty"])
    for kk, g in tr.groupby("keep"):
        x = g.r.values; w = x[x > 0]; l = x[x <= 0]
        strat["bykeep"].setdefault(rule, []).append(dict(keep=int(kk), n=len(g), win=R((x > 0).mean(), 3), avg=R(x.mean()), med=R(np.median(x)),
                                                         pf=R(w.sum() / -l.sum(), 2) if len(l) and l.sum() < 0 else None, mae=R(g.mae.median()), worst=R(x.min())))
    for kk, g in tr.groupby("ty"):
        x = g.r.values; w = x[x > 0]; l = x[x <= 0]
        strat["bytype"].setdefault(rule, []).append(dict(ty=kk, n=len(g), win=R((x > 0).mean(), 3), avg=R(x.mean()), pf=R(w.sum() / -l.sum(), 2) if l.sum() < 0 else None))
    strat["worst"][rule] = [dict(tk=r.tk, case=r.case, entry=r.entry, exit=r.exit, r=R(r.r), mae=R(r.mae), days=int(r.days)) for r in tr.sort_values("r").head(8).itertuples()]
heat = [dict(id=e["id"], peak=e["peak"], obs=e["obs"], trough=e["trough"], rec=e["rec"], mdd=R(e["mdd"]), og=e["ongoing"],
             th={k: {kk: R(vv) for kk, vv in v.items()} for k, v in e["th"].items()}) for e in J["eps"]]
sim = {k: dict(v, match=[dict(m, s=thin(m["s"]), ndx=thin(m["ndx"])) for m in v["match"]], s=thin(v["s"]), ndx=thin(v["ndx"])) for k, v in L["sim"].items()}
lead = dict(rules=L["rules"], summ=L["summ"], change=L["change"], now=L["now_us"])
E6 = json.loads((D / "e60b.json").read_text()); E6N = json.loads((D / "e60b_now.json").read_text())
data = dict(e6=E6, e6n=E6N, asof=J["asof"], heat=heat, quarters=J["quarters"], cases=cases, themes=J["themes"], tv=tv, feat=feat, strat=strat,
            lead=lead, sim=sim, kr=K, peak=L["peak"])
tpl = (Path(__file__).parent / "thm_page.tpl.html").read_text()
out = tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=lambda o: None))
Path(sys.argv[1]).write_text(out)
print("ok", len(out) // 1024, "KB")
for f in feat: print(f)
for r in "ABC":
    print(r, strat["bykeep"][r]); print(strat["bytype"][r])
