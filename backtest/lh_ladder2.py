"""반토막 뒤 -55~-65% 10분할 매수 + 반등 부분 청산 + 안전장치 — 미국 주도주 / 국내 주도주 / 국내 신규상장 급등주.

시장(세트)
- US : 미국 직전 주도주 -50% (results_lh/events_top30.csv, 1990~)
- KR : 국내 직전 주도주 -50% (results_lh/kr_events_top30.csv, 2010~, lh_kr_events.py)
- IPO: 국내 신규 상장 3일+ 연속 급등(+30%↑) 뒤 -50% (results_ipo/ipo_crash_events.csv, 2015-06~)
규칙
- 매수: 고점 대비 -55, -56.1, … -65% 10개 지정가 같은 금액. -50% 터치 다음날부터. 저가가 닿으면 체결,
  시가가 지정가보다 낮으면 시가 체결(미국 데이터는 시가 없음 → 그날 고가와 지정가 중 낮은 값).
- 청산: 익절 지정가(평단 기준, 고가 닿으면 체결), 트레일·손절은 종가 확인 뒤 그날 종가. 같은 날 손절과 익절이 겹치면 손절 우선(방지침 2).
  한 번 팔기 시작하면 추가 매수 없음, 재진입 없음, 최대 2년. 왕복 비용 0.23%.
"""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

B = Path(__file__).parent
R = B / "results_lh"
COST = 0.0023
LV = np.linspace(0.45, 0.35, 10)


def load_sets():
    S = {}
    # US
    ev = pd.read_csv(R / "events_top30.csv"); ev = ev[ev.leader]
    px = pd.read_csv(R / "px.csv.gz"); px = px[px.t.isin(set(ev.t))].sort_values(["t", "d"])
    G = {t: dict(d=g.d.to_numpy(), o=None, h=g.h.to_numpy(float), l=g.l.to_numpy(float), c=g.c.to_numpy(float), v=g.v.to_numpy(float)) for t, g in px.groupby("t")}
    S["US"] = [dict(key=f"{e.t}_{e.peak_d}", tk=e.t, name=e.t, peak=e.peak, peak_d=e.peak_d, i_pk=int(e.i_pk), i0=int(e.i_e) + 1, e_d=e.e_d,
                    kind=e.kind, era=("dot" if "1999-07-01" <= e.peak_d <= "2000-12-31" else "x"), tv=e.t, **{"S": G[e.t]}) for _, e in ev.iterrows()]
    # KR leaders + IPO 공용 가격
    kr = pd.read_csv(R / "kr_events_top30.csv", dtype={"t": str}); kr = kr[kr.leader]
    ipo = pd.read_csv(B / "results_ipo/ipo_crash_events.csv", dtype={"code": str}); ipo = ipo[(ipo.surge >= 0.3) & ipo.hit]
    codes = set(kr.t) | set(ipo.code)
    kp = pd.concat([pd.read_parquet(B / f"results_b4/pxL_{j}.parquet", columns=["code", "date", "o", "h", "l", "c", "v"]) for j in range(10)])
    kp = kp[kp.code.isin(codes) & (kp.c > 0)].sort_values(["code", "date"])
    GK = {}
    for t, g in kp.groupby("code"):
        g = g[(g.v > 0)]
        GK[t] = dict(d=g.date.dt.strftime("%Y-%m-%d").to_numpy(), o=g.o.to_numpy(float), h=g.h.to_numpy(float), l=g.l.to_numpy(float), c=g.c.to_numpy(float), v=g.v.to_numpy(float))
    mkt = pd.read_csv(B / "results_b4/meta.csv", dtype={"code": str}).set_index("code")
    tvp = lambda t: ("KRX:" + t)
    S["KR"] = []
    for _, e in kr.iterrows():
        g = GK[e.t]; ie = int(np.searchsorted(g["d"], e.e_d)); ip = int(np.searchsorted(g["d"], e.peak_d))
        S["KR"].append(dict(key=f"{e.t}_{e.peak_d}", tk=e.t, name=e["name"], peak=e.peak, peak_d=e.peak_d, i_pk=ip, i0=ie + 1, e_d=e.e_d, kind=e.kind, era="x", tv=tvp(e.t), S=g))
    S["IPO"] = []
    for _, e in ipo.iterrows():
        g = GK.get(e.code)
        if g is None:
            continue
        ie = int(np.searchsorted(g["d"], e.hit_date)); ip = int(np.searchsorted(g["d"], e.peak_date))
        S["IPO"].append(dict(key=f"{e.code}_{e.peak_date}", tk=e.code, name=e["name"], peak=e.peak, peak_d=e.peak_date, i_pk=ip, i0=ie + 1, e_d=e.hit_date,
                             kind="신규상장", era="x", tv=tvp(e.code), S=g))
    return S


def sim(e, tp=(), trail=None, stop=None, maxd=504, log=False):
    S = e["S"]; h, l, c, o = S["h"], S["l"], S["c"], S["o"]
    pk = e["peak"]; lv = pk * LV; n = len(c); i0 = e["i0"]
    filled = np.zeros(10, bool); sh = 0.0; cost = 0.0; cin = 0.0; cout = 0.0
    sold = 0.0; ti = 0; hi_after = None; first = None; mfe = 0.0; mae = 0.0; mk = []
    def end(i, how, px):
        nonlocal cout
        cout += sh * px
        if log:
            mk.append((i, how, px))
        return dict(out=how, i_first=first, i_exit=i, cin=cin, cout=cout, mfe=mfe, mae=mae, nfill=int(filled.sum()), mk=mk)
    for i in range(i0, min(n, i0 + maxd)):
        if sold == 0:
            for k in range(10):
                if not filled[k] and l[i] <= lv[k]:
                    p = min(lv[k], o[i]) if o is not None else min(lv[k], h[i])
                    filled[k] = True; sh += 1 / p; cost += 1; cin += 1
                    if first is None:
                        first = i
                    if log:
                        mk.append((i, f"B{k + 1}", p))
        if sh <= 0:
            continue
        avg = cost / sh
        mae = min(mae, l[i] / avg - 1)
        # 손절 우선: 같은 날 손절(종가)과 익절(장중)이 겹치면 손절
        if stop and c[i] <= pk * stop:
            return end(i, "손절", c[i])
        mfe = max(mfe, h[i] / avg - 1)
        while ti < len(tp) and h[i] >= avg * (1 + tp[ti][0]):
            q = min(sh, sh * tp[ti][1] / max(1e-12, 1 - sold))
            p = avg * (1 + tp[ti][0]); cout += q * p; sh -= q; cost -= q * avg; sold += tp[ti][1]; ti += 1
            hi_after = h[i]
            if log:
                mk.append((i, f"T{ti}", p))
            if sh <= 1e-12:
                return dict(out="익절 완료", i_first=first, i_exit=i, cin=cin, cout=cout, mfe=mfe, mae=mae, nfill=int(filled.sum()), mk=mk)
        if hi_after is not None:
            hi_after = max(hi_after, h[i])
            if trail and c[i] <= hi_after * (1 - trail):
                return end(i, "트레일", c[i])
    if first is None:
        return None
    j = min(n, i0 + maxd) - 1
    live = i0 + maxd > n
    r = end(j, "진행중" if live else "만기", c[j])
    return r


STR = {
    "E": ("1/3씩 익절+트레일, -70% 손절", dict(tp=[(0.10, 1 / 3), (0.25, 1 / 3)], trail=0.20, stop=0.30)),
    "B": ("+20% 전량, 손절 없음", dict(tp=[(0.20, 1.0)])),
    "A": ("2년 보유 (비교)", dict()),
}


def run_all(S):
    out = []
    for m, evs in S.items():
        for e in evs:
            for sk, (_, kw) in STR.items():
                r = sim(e, **kw, log=True)
                if r is None:
                    continue
                r.update(m=m, sk=sk, key=e["key"])
                r["ret"] = r["cout"] / r["cin"] * (1 - COST) - 1
                out.append(r)
    return out


if __name__ == "__main__":
    S = load_sets()
    print({k: len(v) for k, v in S.items()})
    rr = run_all(S)
    X = pd.DataFrame([{k: v for k, v in r.items() if k != "mk"} for r in rr])
    X.to_csv(R / "ladder2_results.csv", index=False)
    for (m, sk), g in X[X.out != "진행중"].groupby(["m", "sk"]):
        r = g.ret
        w = r[r > 0].sum(); lo = -r[r <= 0].sum()
        print(m, sk, len(r), f"win {(r > 0).mean():.2f} avg {r.mean():+.3f} med {r.median():+.3f} PF {w / lo if lo else 99:.2f} worst {r.min():+.2f}")
