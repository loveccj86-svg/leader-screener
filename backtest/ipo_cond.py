"""신규상장 급등주 반토막 — Jin 12/22 조건 보강.
C1 상장→첫 매수까지 기간, C2 -50~-55% 구간에서 저점 대비 +10% 반등이 이미 나왔으면 제외, C3 상장일 저가 이탈 뒤 반등,
청산 규칙 탐색(확률 높게). 수익률은 계획 금액(10칸) 대비(plan)와 투입 대비(inv) 둘 다."""
import numpy as np
import pandas as pd
import lh_ladder2 as L
import ipo_swing as W

COST = L.COST
S = W.S
ev = pd.read_csv(L.B / "results_ipo/ipo_crash_events.csv", dtype={"code": str})
ev = ev[(ev.surge >= 0.3) & ev.hit]; ev["key"] = ev.code + "_" + ev.peak_date
OPEN0 = dict(zip(ev.key, ev.open0))


def sim2(e, tp=(), trail=None, stop=0.30, tstop=None, astop=None, maxd=504, log=False, lv=None, start=None):
    """10분할 매수 + 익절 tp[(수익,비중)] + 트레일 + 고점대비 종가 손절 + 시간손절(첫 매수 뒤 tstop일 종가) ."""
    X = e["S"]; o, h, l, c = X["o"], X["h"], X["l"], X["c"]; n = len(c)
    pk = e["peak"]; lv = pk * (L.LV if lv is None else np.asarray(lv)); i0 = e["i0"] if start is None else start
    filled = np.zeros(10, bool); sh = 0.0; cost = 0.0; cin = 0.0; cout = 0.0; sold = 0.0; ti = 0; hi = None; first = None; mk = []
    def fin(i, how, px=None):
        nonlocal cout
        if px is not None:
            cout += sh * px
            if log: mk.append((i, how, px))
        return dict(out=how, i_first=first, i_exit=i, cin=cin, cout=cout, nfill=int(filled.sum()), mk=mk,
                    plan=(cout * (1 - COST) - cin) / 10, inv=cout / cin * (1 - COST) - 1)
    for i in range(i0, min(n, i0 + maxd)):
        newfill = False
        if sold == 0:
            for k in range(10):
                if not filled[k] and l[i] <= lv[k]:
                    p = min(lv[k], o[i]); filled[k] = True; sh += 1 / p; cost += 1; cin += 1; newfill = True
                    first = i if first is None else first
                    if log: mk.append((i, f"B{k+1}", p))
        if sh <= 0:
            continue
        avg = cost / sh
        if stop and c[i] <= pk * stop:
            return fin(i, "손절", c[i])
        if astop and c[i] <= avg * (1 - astop):
            return fin(i, "손절", c[i])
        while ti < len(tp) and h[i] >= avg * (1 + tp[ti][0]) and not newfill:  # 새로 산 날은 익절 안 함(장중 순서 모름)
            q = min(sh, sh * tp[ti][1] / max(1e-12, 1 - sold)); p = max(avg * (1 + tp[ti][0]), o[i])
            cout += q * p; sh -= q; cost -= q * avg; sold += tp[ti][1]; ti += 1; hi = h[i]
            if log: mk.append((i, f"T{ti}", p))
            if sh <= 1e-12:
                return fin(i, "익절 완료")
        if hi is not None:
            hi = max(hi, h[i])
            if trail and c[i] <= hi * (1 - trail):
                return fin(i, "트레일", c[i])
        if tstop and i - first >= tstop:
            return fin(i, "시간", c[i])
    if first is None:
        return None
    j = min(n, i0 + maxd) - 1
    return fin(j, "진행중" if i0 + maxd > n else "만기", c[j])


def feats(e):
    X = e["S"]; h, l, c = X["h"], X["l"], X["c"]; pk = e["peak"]; i0 = e["i0"]
    # 첫 매수일
    f = next((i for i in range(i0, len(c)) if l[i] <= pk * 0.45), None)
    pre = dict(key=e["key"], name=e["name"], i_pk=e["i_pk"], i_hit=i0 - 1, i_first=f, list_low=l[0], open0=OPEN0[e["key"]])
    if f is None:
        return pre
    # C2: -50% 터치일 ~ 첫 매수 전날까지 누적 최저 저가 대비 반등
    mn = np.inf; rb_h = 0.0; rb_c = 0.0
    for i in range(i0 - 1, f):
        mn = min(mn, l[i])
        rb_h = max(rb_h, h[i] / mn - 1); rb_c = max(rb_c, c[i] / mn - 1)
    pre.update(rb_h=rb_h, rb_c=rb_c, d_list_first=f, d_hit_first=f - (i0 - 1), d_pk_first=f - e["i_pk"],
               first_below_listlow=bool(l[f] < l[0] or pk * 0.45 < l[0]), yr=int(str(X["d"][f])[:4]))
    return pre


F = pd.DataFrame([feats(e) for e in S]).set_index("key")
