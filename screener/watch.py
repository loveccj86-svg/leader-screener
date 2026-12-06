"""신고가 이후 이탈 · 기준선 120 · 고점대비 급락 감시 (국장/미장 분리)

정의는 backtest-ema60 브랜치 backtest/pl_signals.py (과거 주도주 첫 이탈 타점 연구)와 같다.

공통
  - 무장: 52주 신고가(250거래일 최고 고가 갱신, 역사적 신고가 포함). 신고가가 다시 나면 모든 터치 횟수 0으로 초기화
  - 터치: 장중 저가가 '전일 선 가격'에 닿음. 진입가 = min(시가, 전일 선) (갭하락이면 시가)
  - 같은 선에 다시 닿으려면 그 사이 종가가 선 위로 회복해야 함 → n = 신고가 이후 몇 번째 터치
  - 종가 이탈: 그날 종가가 그날 선 아래

① 신고가 후 첫 이탈 (br): EMA20 · EMA60 의 첫 터치(n=1)만
② 기준선 120 (kj): 일목 기준선 = (120일 최고 + 120일 최저)/2. 근접(종가가 선 위 near_kj 이내) · 터치/이탈 전부(n 포함)
③ 고점대비 급락 (dd): 신고가 시점에 직전 runup_lookback 일 저점 대비 runup 배 이상 오른 종목이,
   그 고점 대비 실적주 -50% / 테마주 -55% 에 닿은 날. 3분할(실적 -50/-55/-60, 테마 -55/-57.5/-60) 체결도 기록
   실적/테마: 테마 단어(과거 주도주 테마) 또는 고점 시총 소형(국장 5000억, 미장 $2B 미만) → 테마

결과(모든 신호): 진입가 대비 1·3·5·10·20·60일 최고가 반등, 5·20·60일 종가, 20일 최대낙폭,
  20/60일 안 EMA5·10·20·60·120 회복(진입 시점에 가격 위에 있던 선만) → 어디까지 반등했는지
표준 결과: 20일 안 +10% 지정가 익절, 못 닿으면 20일째 종가 (급락 분할은 평단 기준 60일 안 +20%)
출력: docs/data/watch.json  ({"KR": {...}, "US": {...}} — 한 시장씩 갱신)
"""
import math

import numpy as np
import pandas as pd

from .common import DATA, DOCS_DATA, read_json, write_json

OUT = DOCS_DATA / "watch.json"
SHARES_FILE = DATA / "shares_leaders.json"
EMAS = [5, 10, 20, 60, 120]
HZ = [1, 3, 5, 10, 20, 60]
THEME_WORDS = ["테마", "코로나", "남북경협", "초전도체", "P2E", "메타버스", "비트코인", "경영권", "줄기세포",
               "트레이딩", "안철수", "백신", "치료제", "진단", "우주", "밈"]
LADDER = {"실적": (-0.50, -0.55, -0.60), "테마": (-0.55, -0.575, -0.60)}
DEFAULTS = {
    "period": "5y",          # 시세 기간 (급락 런업 계산에 2년 + 이후 성과)
    "recent": 20,            # '최근 신호' 표시 거래일
    "near_kj": 0.07,         # 기준선 근접: 종가가 선 위 7% 이내
    "near_ema": 0.05,        # EMA20 첫 이탈 대기: 선 위 5% 이내
    "near_ema60": 0.07,      # EMA60 첫 이탈 대기: 선 위 7% 이내
    "br_runup": 2.0, "br_lookback": 750,   # 신고가 후 첫 이탈: 신고가 시점에 직전 3년(750거래일) 저점 대비 2배 이상 오른 종목만
    "kj_break_days": 10,     # 기준선 아래 최근 이탈: 마지막 터치가 최근 10거래일 이내이고 종가가 기준선 아래
    "dd_near_from": -0.40,   # 급락 '-50% 근접' 목록 시작 (고점대비 -40% 이하부터)
    "peak_days": 250,        # 급락 목록: 고점이 아직 52주 신고가(250거래일 안)인 종목만
    "near_days": 120,        # 근접 목록은 마지막 신고가 후 이 일수 안 종목만
    "dd_keep_days": 365,     # 급락 '현재 감시'는 신호 후 이 일수(달력일)까지
    "fresh_days": 60,        # 신고가 후 이 일수 안의 첫 이탈만 '유효' 표시 (연구: 61일+ 기대값 급감)
    "runup_kr": 5.0, "runup_us": 3.0, "runup_lookback": 500,
    "small_kr": 5000e8, "small_us": 2e9,
    "log_days": 500,         # 기록·통계에 쓰는 기간(거래일)
    "cost_kr": 0.0023, "cost_us": 0.001,
}


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg.get("watch") or {}).items() if not k.startswith("_")})
    return c


# ------------------------------------------------------------------ 지표
def indicators(d):
    d = d[(d["Close"] > 0) & (d["High"] > 0)].copy()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    c = d["Close"]
    for n in EMAS:
        d[f"e{n}"] = c.ewm(span=n, adjust=False).mean()
    d["kj"] = (d["High"].rolling(120).max() + d["Low"].rolling(120).min()) / 2
    d["e240"] = c.ewm(span=240, adjust=False).mean()
    d["h250"] = d["High"].rolling(250, min_periods=120).max()
    d["vol20"] = d["Volume"].rolling(20).mean()
    return d


def _r(x, nd=4):
    return None if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else round(float(x), nd)


def outcome(A, k, entry):
    """진입일 k(장중 체결), 진입가 entry 기준 이후 성과. 기간이 모자라면 None."""
    n = len(A["c"])
    h, l, c = A["h"], A["l"], A["c"]
    r = {}
    for hz in HZ:
        j = k + hz
        r[f"up{hz}"] = _r(h[k + 1:j + 1].max() / entry - 1) if j < n else None
    for hz in (5, 20, 60):
        j = k + hz
        r[f"c{hz}"] = _r(c[j] / entry - 1) if j < n else None
    j = min(n - 1, k + 20)
    r["mae20"] = _r(l[k:j + 1].min() / entry - 1)
    # EMA 회복: 진입 시점에 가격 위에 있던 선만, 기간 안 고가가 그날 선 이상이면 회복
    abv = [m for m in EMAS if A[f"e{m}"][k] > entry]
    r["abv"] = abv
    for hz in (20, 60):
        if k + hz >= n:
            r[f"rec{hz}"] = None
            continue
        got = [m for m in abv if any(h[i] >= A[f"e{m}"][i] for i in range(k + 1, k + hz + 1))]
        r[f"rec{hz}"] = got
    r["days"] = n - 1 - k
    r["now"] = _r(c[-1] / entry - 1)
    r["upmax"] = _r(h[k + 1:].max() / entry - 1) if k + 1 < n else None
    return r


def std_ret(o, cost, tp=0.10, hz=20):
    """표준 결과: hz일 안 +tp 익절, 못 닿으면 hz일째 종가"""
    up, cl = o.get(f"up{hz}"), o.get(f"c{hz}")
    if up is None or cl is None:
        return None
    return round((tp if up >= tp else cl) - cost, 4)


def ladder_fill(A, k0, peak, steps, hold=60):
    o, h, l, c = A["o"], A["h"], A["l"], A["c"]
    n = len(c)
    lv = [peak * (1 + s) for s in steps]
    buys = []
    for k in range(k0, min(n, k0 + hold)):
        for i in range(len(buys), 3):
            if l[k] <= lv[i]:
                buys.append((k, min(o[k], lv[i])))
    if not buys:
        return None
    avg = float(np.mean([p for _, p in buys]))
    j = k0 + 60
    res = {"fills": len(buys), "avg": _r(avg, 2), "levels": [_r(x, 2) for x in lv],
           "fill_dates": [int(k) for k, _ in buys]}
    if j < n:
        up60 = h[k0 + 1:j + 1].max() / avg - 1
        res["lad60"] = _r(0.20 if up60 >= 0.20 else c[j] / avg - 1)
        res["lad_up60"] = _r(up60)
    else:
        res["lad60"] = res["lad_up60"] = None
    return res


STOP_DD = {"실적": 0.34, "테마": 0.36}   # 매매 메모: 실적형 3차가 -15%(고점 -66%), 테마형 3차가 -10%(고점 -64%)


def dd_status(A, k0, peak, steps, cls):
    """추천 2분할(1차 50% + 3차 50%) 기준 현재 상태: 진행중 / 익절도달(평단 +20%) / 손절이탈"""
    o, h, l = A["o"], A["h"], A["l"]
    lv1, lv3, stop = peak * (1 + steps[0]), peak * (1 + steps[-1]), peak * STOP_DD[cls]
    fills = []
    for i in range(k0, len(l)):
        if not fills and l[i] <= lv1:
            fills.append(min(o[i], lv1))
        if len(fills) == 1 and l[i] <= lv3:
            fills.append(min(o[i], lv3))
        if not fills:
            continue
        avg = sum(fills) / len(fills)
        if l[i] <= stop:
            return {"status": "손절이탈", "stop": _r(stop, 2), "avg2": _r(avg, 2), "end_k": i}
        if i > k0 and h[i] >= avg * 1.2:
            return {"status": "익절도달", "stop": _r(stop, 2), "avg2": _r(avg, 2), "end_k": i}
    avg = sum(fills) / len(fills) if fills else None
    return {"status": "진행중", "stop": _r(stop, 2), "avg2": _r(avg, 2), "end_k": None}


# ------------------------------------------------------------------ 종목 1개 스캔
def e240_zone(pos, steps, pad=0.03):
    """EMA240이 분할 매수 구간(1차~3차, 위아래 3%p 여유) 안에 있나 — 연구: 테마형 PF 3.4~3.7 vs 240선이 한참 아래면 0.9~1.1"""
    if pos is None or (isinstance(pos, float) and math.isnan(pos)):
        return False
    return bool(steps[-1] - pad <= pos <= steps[0] + pad)


def scan(d, us, c, theme_word=False, shares=None):
    """반환: {"ev": [신호...], "st": 현재 상태}"""
    d = indicators(d)
    n = len(d)
    if n < 130:
        return None
    A = {"o": d["Open"].to_numpy(float), "h": d["High"].to_numpy(float), "l": d["Low"].to_numpy(float),
         "c": d["Close"].to_numpy(float), "v": d["Volume"].to_numpy(float),
         "kj": d["kj"].to_numpy(float), "e240": d["e240"].to_numpy(float), "h250": d["h250"].to_numpy(float), "vol20": d["vol20"].to_numpy(float)}
    for m in EMAS:
        A[f"e{m}"] = d[f"e{m}"].to_numpy(float)
    dates = [x.strftime("%Y-%m-%d") for x in d.index]
    o, h, l, cl, v = A["o"], A["h"], A["l"], A["c"], A["v"]
    lines = {"EMA20": A["e20"], "EMA60": A["e60"], "KJ120": A["kj"]}
    runup_min = c["runup_us"] if us else c["runup_kr"]
    small = c["small_us"] if us else c["small_kr"]
    L = int(c["runup_lookback"])
    start = max(1, n - int(c["log_days"]) - 1)

    ev = []
    armed, last_hi, peak, peak_i, peak_runup, run3 = False, None, None, None, None, None
    BL = int(c.get("br_lookback", 750))
    last_touch = {x: None for x in lines}
    cnt = {x: 0 for x in lines}
    need = {x: False for x in lines}
    dd_done = False
    for k in range(1, n):
        h250p = A["h250"][k - 1]
        if not np.isnan(h250p) and h[k] >= h250p:
            armed, last_hi, peak, peak_i = True, k, h[k], k
            lo = l[max(0, k - L):k]
            peak_runup = float(h[k] / lo.min()) if len(lo) and lo.min() > 0 else None
            lo3 = l[max(0, k - BL):k]
            run3 = float(h[k] / lo3.min()) if len(lo3) and lo3.min() > 0 else None
            last_touch = {x: None for x in lines}
            cnt = {x: 0 for x in lines}
            need = {x: False for x in lines}
            dd_done = False
            continue
        if not armed:
            continue
        for name, ln in lines.items():
            lv = ln[k - 1]
            if np.isnan(lv):
                continue
            if need[name]:
                if cl[k] > ln[k]:
                    need[name] = False
                continue
            if l[k] <= lv:
                cnt[name] += 1
                need[name] = True
                last_touch[name] = k
                if k < start or (name != "KJ120" and cnt[name] > 1):
                    continue
                entry = float(min(o[k], lv))
                e = {"t": "kj" if name == "KJ120" else "br", "line": name, "k": k, "date": dates[k],
                     "n": cnt[name], "entry": _r(entry, 2), "close_below": bool(cl[k] < ln[k]),
                     "runup3": _r(run3, 2) if run3 else None,
                     "dfh": k - last_hi, "dd": _r(entry / peak - 1),
                     "bigdown": bool(cl[k] < l[k - 1]),
                     "volbear": bool(A["vol20"][k - 1] > 0 and v[k] >= 2 * A["vol20"][k - 1] and cl[k] < o[k])}
                e.update(outcome(A, k, entry))
                ev.append(e)
        # 고점대비 급락 (런업 조건)
        if not dd_done and peak_runup and peak_runup >= runup_min:
            pcap = shares * peak if shares else None
            cls = "테마" if (theme_word or (pcap is not None and pcap < small)) else "실적"
            steps = LADDER[cls]
            lv1 = peak * (1 + steps[0])
            if l[k] <= lv1:
                dd_done = True
                if k >= start:
                    entry = float(min(o[k], lv1))
                    e = {"t": "dd", "line": "DD", "k": k, "date": dates[k], "n": 1, "cls": cls,
                         "entry": _r(entry, 2), "peak": _r(peak, 2), "peak_date": dates[peak_i],
                         "runup": _r(peak_runup, 2), "dfh": k - peak_i, "dd": _r(entry / peak - 1),
                         "peak_cap": _r(pcap, 0) if pcap else None,
                         "e240_pos": _r(A["e240"][k - 1] / peak - 1), "e240_zone": e240_zone(A["e240"][k - 1] / peak - 1, steps)}
                    e.update(outcome(A, k, entry))
                    ds = dd_status(A, k, peak, steps, cls)
                    ds.pop("end_k")
                    e.update(ds)
                    lf = ladder_fill(A, k, peak, steps)
                    if lf:
                        lf["fill_dates"] = [dates[x] for x in lf["fill_dates"]]
                        e.update(lf)
                    ev.append(e)
    # 현재 상태
    k = n - 1
    st = {"close": _r(cl[k], 2), "date": dates[k], "armed": armed,
          "peak_date": dates[peak_i] if armed else None,
          "cap": _r(shares * cl[k], 0) if shares else None,
          "halt": bool(np.nansum(v[-5:]) == 0),
          "dfh": (k - last_hi) if armed else None,
          "peak": _r(peak, 2) if armed else None, "dd_now": _r(cl[k] / peak - 1) if armed else None,
          "runup": _r(peak_runup, 2) if armed else None,
          "ema20": _r(A["e20"][k], 2), "ema60": _r(A["e60"][k], 2), "kj": _r(A["kj"][k], 2),
          "kj_n": cnt["KJ120"] if armed else None, "kj_need": need["KJ120"] if armed else None,
          "e20_n": cnt["EMA20"] if armed else None, "e60_n": cnt["EMA60"] if armed else None,
          "dd_done": dd_done, "runup3": _r(run3, 2) if (armed and run3) else None,
          "kj_last": dates[last_touch["KJ120"]] if armed and last_touch["KJ120"] is not None else None,
          "kj_last_ago": (k - last_touch["KJ120"]) if armed and last_touch["KJ120"] is not None else None}
    if armed and peak_runup and peak_runup >= runup_min:
        pcap = shares * peak if shares else None
        st["cls"] = "테마" if (theme_word or (pcap is not None and pcap < small)) else "실적"
        pos = A["e240"][k] / peak - 1
        st["e240"], st["e240_pos"], st["e240_zone"] = _r(A["e240"][k], 2), _r(pos), e240_zone(pos, LADDER[st["cls"]])
    return {"ev": ev, "st": st}


# ------------------------------------------------------------------ 통계
def _stats(rows, cost, key_ret="ret"):
    rs = [r[key_ret] for r in rows if r.get(key_ret) is not None]
    out = {"n": len(rows), "done": len(rs)}
    if rs:
        pos, neg = sum(x for x in rs if x > 0), -sum(x for x in rs if x < 0)
        out.update(win=round(sum(1 for x in rs if x > 0) / len(rs), 3), avg=round(float(np.mean(rs)), 4),
                   pf=round(pos / neg, 2) if neg > 0 else None)
    for hz in HZ:
        xs = [r[f"up{hz}"] for r in rows if r.get(f"up{hz}") is not None]
        out[f"up{hz}"] = round(float(np.mean(xs)), 4) if xs else None
    xs = [r["up20"] for r in rows if r.get("up20") is not None]
    out["hit10"] = round(sum(1 for x in xs if x >= 0.10) / len(xs), 3) if xs else None
    # EMA 회복률 (진입 시 위에 있던 경우만 분모)
    for hz in (20, 60):
        rec = {}
        for m in EMAS:
            base = [r for r in rows if r.get(f"rec{hz}") is not None and m in (r.get("abv") or [])]
            if base:
                rec[str(m)] = round(sum(1 for r in base if m in r[f"rec{hz}"]) / len(base), 3)
        out[f"rec{hz}"] = rec
    return out


def best_ema(r, hz):
    got = r.get(f"rec{hz}")
    if got is None:
        return None
    return max(got) if got else 0


# ------------------------------------------------------------------ 메인
def build_market(mkt, px, names, cfg, theme_map=None, sources=None):
    """px: {symbol: OHLCV DataFrame}. names: {symbol: 이름}. 결과를 watch.json 의 mkt 블록으로 저장."""
    c = conf(cfg)
    us = mkt == "US"
    cost = c["cost_us"] if us else c["cost_kr"]
    shares = read_json(SHARES_FILE, {})
    fcache = read_json(DATA / "fundamentals.json", {})
    theme_map = theme_map or {}
    sources = sources or {}
    evs, states = [], {}
    asof = None
    for sym, d in px.items():
        if sym.startswith("^") or d is None or len(d) < 130:
            continue
        sh = shares.get(sym)
        f = fcache.get(sym) or {}
        if not sh and f.get("mktcap") and float(d["Close"].iloc[-1]) > 0:
            sh = float(f["mktcap"]) / float(d["Close"].iloc[-1])
        theme = theme_map.get(sym, "")
        try:
            res = scan(d, us, c, any(w in theme for w in THEME_WORDS), sh)
        except Exception as e:  # noqa: BLE001
            print(f"  감시 계산 실패 {sym}: {e}")
            continue
        if not res:
            continue
        base = {"sym": sym, "code": sym.split(".")[0] if not us else sym, "name": names.get(sym) or f.get("name") or sym,
                "theme": theme, "src": sources.get(sym, "")}
        for e in res["ev"]:
            e.update(base)
            e["ret"] = (std_ret(e, cost) if e["t"] != "dd" else e.get("lad60"))
            e["ret20"] = std_ret(e, cost)
            e["best20"], e["best60"] = best_ema(e, 20), best_ema(e, 60)
            evs.append(e)
        states[sym] = dict(base, **res["st"])
        asof = max(asof or "", res["st"]["date"])
    if not states:
        return None
    # 최근 N거래일 (주말만 뺀 근사 — 휴장일이 끼면 하루 이틀 더 넓어진다)
    recent_cut = pd.bdate_range(end=asof, periods=c["recent"])[0].strftime("%Y-%m-%d")

    def trim(e, keep):
        return {k: e.get(k) for k in keep if k in e}

    K_BR = ["sym", "code", "name", "src", "line", "date", "n", "runup3", "entry", "close_below", "dfh", "dd", "bigdown", "volbear",
            "up1", "up3", "up5", "up10", "up20", "c20", "mae20", "now", "upmax", "days", "ret", "best20", "best60"]
    K_DD = K_BR + ["cls", "peak", "peak_date", "runup", "peak_cap", "fills", "avg", "levels", "fill_dates",
                   "lad60", "lad_up60", "up60", "c60", "theme", "ret20", "e240_pos", "e240_zone", "status", "stop", "avg2"]
    brm = c.get("br_runup", 2.0)
    br = [e for e in evs if e["t"] == "br" and (e.get("runup3") or 0) >= brm]
    kj = [e for e in evs if e["t"] == "kj"]
    dd = [e for e in evs if e["t"] == "dd"]
    br.sort(key=lambda e: e["date"], reverse=True)
    kj.sort(key=lambda e: e["date"], reverse=True)
    dd.sort(key=lambda e: e["date"], reverse=True)

    # ① 신고가 후 첫 이탈
    br_wait = []
    for s in states.values():
        if s["armed"] and not s["halt"] and s["dfh"] is not None and s["dfh"] <= c["fresh_days"] and s["e20_n"] == 0 and s["ema20"] \
                and (s.get("runup3") or 0) >= brm:
            dist = s["close"] / s["ema20"] - 1
            if 0 <= dist <= c["near_ema"]:
                br_wait.append(dict(trim(s, ["sym", "code", "name", "src", "close", "dfh", "dd_now", "ema20", "ema60", "runup3", "cap"]),
                                    dist20=_r(dist), dist60=_r(s["close"] / s["ema60"] - 1) if s["ema60"] else None))
    br_wait.sort(key=lambda x: x["dist20"])
    br_wait60 = []
    for s in states.values():
        if s["armed"] and not s["halt"] and s["dfh"] is not None and s["dfh"] <= c["fresh_days"] and s["e60_n"] == 0 and s["ema60"] \
                and (s.get("runup3") or 0) >= brm:
            dist = s["close"] / s["ema60"] - 1
            if 0 <= dist <= c["near_ema60"]:
                br_wait60.append(dict(trim(s, ["sym", "code", "name", "src", "close", "dfh", "dd_now", "ema20", "ema60", "runup3", "cap"]),
                                      dist60=_r(dist), dist20=_r(s["close"] / s["ema20"] - 1) if s["ema20"] else None))
    br_wait60.sort(key=lambda x: x["dist60"])
    br_stats = {}
    for line in ("EMA20", "EMA60"):
        for tag, cond in (("60일 이내", lambda e: e["dfh"] <= c["fresh_days"]), ("61일 이후", lambda e: e["dfh"] > c["fresh_days"])):
            rows = [e for e in br if e["line"] == line and cond(e)]
            br_stats[f"{line} · 신고가 후 {tag}"] = _stats(rows, cost)
        rows = [e for e in br if e["line"] == line and not e["bigdown"] and not e["volbear"] and e["dfh"] <= c["fresh_days"]]
        br_stats[f"{line} · 60일 이내 · 장대음봉·거래량음봉 제외"] = _stats(rows, cost)

    # ② 기준선 120
    kj_near = []
    for s in states.values():
        if s["armed"] and not s["halt"] and s["kj"] and not s["kj_need"] and (s["kj_n"] or 0) == 0 and s["dfh"] <= c["near_days"]:   # 신고가 후 아직 한 번도 안 닿음
            dist = s["close"] / s["kj"] - 1
            if 0 <= dist <= c["near_kj"]:
                kj_near.append(dict(trim(s, ["sym", "code", "name", "src", "close", "dfh", "dd_now", "kj", "cap", "runup3"]),
                                    dist=_r(dist), next_n=(s["kj_n"] or 0) + 1))
    kj_near.sort(key=lambda x: -(x.get("runup3") or 0))   # 많이 오른 순 (신고가 시점 직전 3년 저점 대비)
    # 기준선 아래 최근 이탈: 마지막 터치가 최근 kj_break_days 이내, 지금 종가가 기준선 아래
    kj_below = []
    for s in states.values():
        if s["armed"] and not s["halt"] and s["kj"] and s.get("kj_last_ago") is not None \
                and s["kj_last_ago"] <= c.get("kj_break_days", 10) and s["close"] < s["kj"] and s["dfh"] <= c["near_days"] \
                and s.get("kj_n") == 1:                                                    # 신고가 후 첫 이탈만
            kj_below.append(dict(trim(s, ["sym", "code", "name", "src", "close", "dfh", "dd_now", "kj", "kj_n", "kj_last", "kj_last_ago", "cap"]),
                                 dist=_r(s["close"] / s["kj"] - 1)))
    kj_below.sort(key=lambda x: (x["kj_last_ago"], -x["dist"]))
    kj_stats = {}
    for tag, cond in (("1회째", lambda e: e["n"] == 1), ("2회째", lambda e: e["n"] == 2), ("3회째+", lambda e: e["n"] >= 3)):
        kj_stats[tag] = _stats([e for e in kj if cond(e)], cost)
    kj_stats["1회째 · 신고가 후 60일 이내"] = _stats([e for e in kj if e["n"] == 1 and e["dfh"] <= c["fresh_days"]], cost)

    # ③ 고점대비 급락
    dd_now = []
    last_dd = {}
    for e in dd:
        last_dd.setdefault(e["sym"], e)
    keep_from = (pd.Timestamp(asof) - pd.Timedelta(days=c["dd_keep_days"])).strftime("%Y-%m-%d")
    for sym, e in last_dd.items():
        s = states.get(sym)
        if not s or not s.get("dd_done") or e["date"] < keep_from or s["halt"] or (s["dfh"] or 0) > c["peak_days"]:
            continue      # 이후 신고가로 초기화됐거나 고점이 52주를 넘으면 감시 종료
        dd_now.append(dict(trim(e, K_DD), close=s["close"], dd_now=s["dd_now"], cap=s.get("cap"),
                           e240_now=s.get("e240_pos"), e240_zone_now=s.get("e240_zone")))
    # 근접 감시: 런업 충족 + 마지막 52주 신고가 이후 아직 한 번도 1차가에 닿지 않은 종목만 (처음 도달 직전)
    #   near50 = 실적주 -50% 근접 (고점대비 dd_near_from ~ -50%), near55 = 테마주 -55% 근접 (dd_near_from-5%p ~ -55%)
    near50, near55 = [], []
    keys = ["sym", "code", "name", "src", "close", "dfh", "dd_now", "peak", "peak_date", "runup", "cls", "cap", "e240", "e240_pos", "e240_zone"]
    for s in states.values():
        if not s.get("cls") or s["halt"] or s["dd_now"] is None or (s["dfh"] or 0) > c["peak_days"] or s.get("dd_done"):
            continue
        dn = s["dd_now"]
        if s["cls"] == "실적" and -0.50 < dn <= c["dd_near_from"]:
            near50.append(dict(trim(s, keys), left=_r(0.50 / (1 + dn) - 1)))
        elif s["cls"] == "테마" and -0.55 < dn <= c["dd_near_from"] - 0.05:
            near55.append(dict(trim(s, keys), left=_r(0.45 / (1 + dn) - 1)))
    near50.sort(key=lambda x: -x["left"])
    near55.sort(key=lambda x: -x["left"])
    dd_now.sort(key=lambda x: x["date"], reverse=True)
    dd_stats = {}
    for cls in ("실적", "테마"):
        rows = [e for e in dd if e["cls"] == cls]
        st = _stats(rows, cost, "lad60")
        dist = {}
        for hz in (20, 60):
            bs = [e[f"best{hz}"] for e in rows if e.get(f"best{hz}") is not None]
            dist[str(hz)] = {str(m): sum(1 for b in bs if b == m) for m in [0] + EMAS}
        st["best"] = dist
        dd_stats[cls] = st
        z = [e for e in rows if e.get("e240_zone")]
        if z:
            dd_stats[f"{cls} · 240선 겹침"] = _stats(z, cost, "lad60")

    block = {
        "asof": asof, "universe": len(states), "recent_from": recent_cut, "conf": {k: c[k] for k in (
            "near_kj", "near_ema", "near_ema60", "dd_near_from", "peak_days", "near_days", "fresh_days", "runup_kr", "runup_us", "runup_lookback", "br_runup", "br_lookback", "kj_break_days", "small_kr", "small_us", "log_days")},
        "br": {"recent": [trim(e, K_BR) for e in br if e["date"] >= recent_cut], "wait": br_wait[:80], "wait60": br_wait60[:80],
               "log": [trim(e, K_BR) for e in br[:400]], "stats": br_stats},
        "kj": {"near": kj_near[:80], "below": kj_below[:80], "recent": [trim(e, K_BR) for e in kj if e["date"] >= recent_cut],
               "log": [trim(e, K_BR) for e in kj[:400]], "stats": kj_stats},
        "dd": {"now": dd_now[:150], "near50": near50[:100], "near55": near55[:100], "log": [trim(e, K_DD) for e in dd[:300]], "stats": dd_stats},
    }
    doc = read_json(OUT, {})
    doc[mkt] = block
    write_json(OUT, doc)
    return {"universe": len(states), "br": len(block["br"]["recent"]), "kj_near": len(kj_near),
            "kj": len(block["kj"]["recent"]), "dd_now": len(dd_now), "near50": len(near50), "near55": len(near55),
            "events": len(evs)}


def leaders_for(mkt):
    """과거 주도주(docs/data/past_leaders.json) 중 이 시장 종목 → {symbol: (이름, 테마)}"""
    pl = read_json(DOCS_DATA / "past_leaders.json", {})
    out = {}
    for x in pl.get("leaders", []):
        if x.get("m") == mkt and x.get("tk"):
            nm, th = out.get(x["tk"], (x.get("name"), ""))
            out[x["tk"]] = (nm or x.get("name"), th or x.get("theme") or "")
    return out


def run(mkt, cfg, unis, download, kr_freshen=None):
    """스크리너 유니버스 ∪ 과거 주도주로 감시 실행. unis: {지수명: (DataFrame, src)}"""
    c = conf(cfg)
    names, sources = {}, {}
    for idx_name, (df, _) in unis.items():
        for r in df.itertuples():
            names.setdefault(r.symbol, r.name if isinstance(r.name, str) and r.name != "nan" else None)
            sources[r.symbol] = sources.get(r.symbol) or idx_name
    lead = leaders_for(mkt)
    theme_map = {}
    for sym, (nm, th) in lead.items():
        names.setdefault(sym, nm)
        if not names.get(sym):
            names[sym] = nm
        theme_map[sym] = th
        sources[sym] = (sources[sym] + "·과거주도주") if sym in sources else "과거주도주"
    syms = sorted(names)
    print(f"감시 유니버스 {len(syms)}종목 (지수 구성 + 과거 주도주)")
    px = download(syms, period=c["period"])
    if kr_freshen and mkt == "KR":
        kr_freshen(px, syms)
    return build_market(mkt, px, names, cfg, theme_map, sources)
