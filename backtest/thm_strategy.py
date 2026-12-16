"""'강한 테마 대장주를 20EMA까지 분할 매수' 검증.
신호일 = 사례 확인일(조정: 관찰일, 약세분기: 분기 말). 신호일 다음날부터 60거래일 안에 눌림이 오면 진입.
분할: EMA20×1.04 / ×1.02 / ×1.00 세 번에 1/3씩 (그날 저가가 닿으면 체결, 시가가 더 낮으면 시가).
청산 규칙 3가지: A) 종가 < EMA20 다음날 시가  B) 종가 < EMA60 다음날 시가  C) 종가 < EMA20이면 남은 몫 절반, < EMA60 전부.
최대 보유 126거래일. 거래비용 왕복 0.23%. 비교: 같은 사례 테마의 대장주 외 구성종목, 신호일 종가에 그냥 사서 126일 보유."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

D = Path(__file__).parent / "results_thm"
END = "2026-12-15"  # 마지막 완성 일봉
px = pd.read_csv(D / "px.csv.gz"); px = px[px.date <= END]; px["date"] = pd.to_datetime(px["date"])  # 수집일 장중 봉 제외
P = {c: px.pivot(index="date", columns="tk", values=c).sort_index() for c in ("Open", "High", "Low", "Close")}
C = P["Close"]; E20 = C.ewm(span=20, adjust=False).mean(); E60 = C.ewm(span=60, adjust=False).mean()
J = json.loads((D / "thm.json").read_text())
COST = 0.0023; LV = (1.04, 1.02, 1.00)


def run(t, sig, rule):
    o, l, c = P["Open"][t], P["Low"][t], C[t]; e20, e60 = E20[t], E60[t]
    d = c.index; i0 = d.searchsorted(pd.Timestamp(sig)) + 1
    if i0 >= len(d) or c.iloc[i0 - 1] != c.iloc[i0 - 1]: return None
    fills = []; i = i0; end = min(len(d) - 1, i0 + 60)
    # 진입 단계: 신호 후 60일 안
    while i <= end and len(fills) < 3:
        if c.iloc[i - 1] < e60.iloc[i - 1] and not fills: return dict(tk=t, sig=sig, filled=0, why="진입 전 60선 이탈")
        for lv in LV[len(fills):]:
            px_ = e20.iloc[i - 1] * lv
            if l.iloc[i] <= px_:
                fills.append((i, min(o.iloc[i], px_)))
            else:
                break
        if fills:
            break
        i += 1
    if not fills: return dict(tk=t, sig=sig, filled=0, why="눌림 없음")
    k = fills[0][0]; pos = []; exitp = []; part = 1.0; mae = 0.0; last = min(len(d) - 1, k + 126)
    pos = [(1 / 3, f) for _, f in fills]
    j = k
    while j < last:
        # 같은 날 추가 체결 이후부터 다음날 추가 분할
        if j > k and len(pos) < 3:
            for lv in LV[len(pos):]:
                px_ = e20.iloc[j - 1] * lv
                if l.iloc[j] <= px_: pos.append((1 / 3, min(o.iloc[j], px_)))
                else: break
        avg = sum(w * f for w, f in pos) / sum(w for w, _ in pos)
        mae = min(mae, l.iloc[j] / avg - 1)
        cj = c.iloc[j]
        if rule == "A" and cj < e20.iloc[j]: break
        if rule == "B" and cj < e60.iloc[j]: break
        if rule == "C":
            if cj < e60.iloc[j]: break
            if cj < e20.iloc[j] and part == 1.0:
                exitp.append((0.5, o.iloc[j + 1])); part = 0.5
        j += 1
    xo = o.iloc[j + 1] if j + 1 < len(d) and j < last else c.iloc[j]
    w = sum(w for w, _ in pos); avg = sum(w_ * f for w_, f in pos) / w
    if exitp:
        r = exitp[0][0] * (exitp[0][1] / avg - 1) + (1 - exitp[0][0]) * (xo / avg - 1)
    else:
        r = xo / avg - 1
    return dict(tk=t, sig=sig, filled=len(pos), entry=str(d[k].date()), exit=str(d[min(j + 1, len(d) - 1)].date()),
                days=int(j - k), r=float(r - COST), mae=float(mae), open=bool(j >= len(d) - 2))


def hold(t, sig, n=126):
    c = C[t]; d = c.index; i = d.searchsorted(pd.Timestamp(sig))
    if i >= len(d) or c.iloc[i] != c.iloc[i]: return None
    j = min(len(d) - 1, i + n); lo = c.iloc[i:j + 1].min()
    return dict(r=float(c.iloc[j] / c.iloc[i] - 1 - COST), mae=float(lo / c.iloc[i] - 1))


def summ(rs):
    rs = [r for r in rs if r]
    tr = [r for r in rs if r.get("filled")]
    if not tr: return dict(n=0)
    tr = [r for r in tr if r["r"] == r["r"] and r["mae"] == r["mae"]]
    x = np.array([r["r"] for r in tr]); m = np.array([r["mae"] for r in tr])
    win = x[x > 0]; loss = x[x <= 0]
    return dict(sig=len(rs), n=len(tr), fill=len(tr) / len(rs), win=float((x > 0).mean()), avg=float(x.mean()), med=float(np.median(x)),
                pf=float(win.sum() / -loss.sum()) if len(loss) and loss.sum() < 0 else None,
                aw=float(win.mean()) if len(win) else None, al=float(loss.mean()) if len(loss) else None,
                worst=float(x.min()), mae=float(np.median(m)), mae_worst=float(m.min()),
                days=float(np.median([r["days"] for r in tr])))


out = {"rules": {}, "trades": {}, "hold": {}, "now": {}}
cases = [c for c in J["cases"] if c["ld"] and not c["ongoing"]]
seen = set(); L = []
for c in cases:
    sig = c["b"]; key = (c["ld"]["tk"], sig)
    if key in seen: continue
    seen.add(key); L.append((c, sig))
for rule in "ABC":
    tr = []
    for c, sig in L:
        r = run(c["ld"]["tk"], sig, rule)
        if r: r.update(case=c["id"], th=c["th"], kind=c["kind"]); tr.append(r)
    out["trades"][rule] = tr; out["rules"][rule] = summ(tr)
    # 대장주 외 구성종목
    oth = []
    for c, sig in L:
        for t in J["themes"][c["th"]]["tk"]:
            if t == c["ld"]["tk"] or t not in C.columns: continue
            r = run(t, sig, rule)
            if r: oth.append(r)
    out["rules"][rule + "_others"] = summ(oth)
hl = [hold(c["ld"]["tk"], sig) for c, sig in L]; hl = [h for h in hl if h]
out["hold"] = dict(n=len(hl), win=float(np.mean([h["r"] > 0 for h in hl])), avg=float(np.mean([h["r"] for h in hl])),
                   med=float(np.median([h["r"] for h in hl])), mae=float(np.median([h["mae"] for h in hl])), worst=float(min(h["r"] for h in hl)))
# 지금: 보안 대장주 위치
last = C.index[-1]
for t in "S RPD TENB QLYS CHKP PANW FTNT FFIV VRNS LSCC CRWD ZS NET OKTA".split():
    if t not in C.columns: continue
    c_ = C[t].iloc[-1]
    out["now"][t] = dict(c=float(c_), e20=float(E20[t].iloc[-1]), e60=float(E60[t].iloc[-1]), gap20=float(c_ / E20[t].iloc[-1] - 1),
                         gap60=float(c_ / E60[t].iloc[-1] - 1), lv=[float(E20[t].iloc[-1] * v) for v in LV],
                         sl20=float(E20[t].iloc[-1] / E20[t].iloc[-21] - 1), sl60=float(E60[t].iloc[-1] / E60[t].iloc[-21] - 1))
out["asof"] = str(last.date())
json.dump(out, open(D / "strategy.json", "w"), ensure_ascii=False, default=lambda o: None if o != o else o, indent=0)
for k, v in out["rules"].items(): print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})
print("hold", out["hold"])
