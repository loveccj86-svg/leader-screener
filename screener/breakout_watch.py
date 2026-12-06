"""약세장 신고가 감시 — 국장 전 종목(코스피+코스닥)에서 지수가 약한데도 52주/역사적 신고가를 낸 종목.

주도주 스크리너 유니버스(코스피 200·코스닥 150 근사)는 시총 1조 안팎 이상만 보므로
케이씨(029460)처럼 시총 수천억대에서 신고가를 내는 종목이 빠진다. 이 모듈은 유니버스와 따로
시총 하한 이상 전 종목을 훑는다.

선정: 최근 lookback 거래일 안에 고가가 직전 252일 최고가를 넘은 종목(52주 신고가)
      + 현재가가 52주 고가 대비 near 이내 + 시총/거래대금 하한 + 상장 252일 이상.
'지수 약세 중' = 신고가 당일 해당 시장 지수가 EMA60 아래였거나 52주 고점 대비 idx_dd 이하.

실행(단독): python -m screener.breakout_watch
"""
import json
import re
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

from .common import DATA, DOCS_DATA

OUT = DOCS_DATA / "breakout.json"
HIST = DATA / "breakout_hist.json"
IDX = {"KOSPI": "^KS11", "KOSDAQ": "^KQ11"}
SUFFIX = {"KOSPI": ".KS", "KOSDAQ": ".KQ"}
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/124.0 Safari/537.36", "Accept-Language": "ko-KR,ko;q=0.9"}
EXCL = ("KODEX", "TIGER", "KBSTAR", "RISE", "ACE", "SOL", "HANARO", "KOSEF", "ARIRANG", "PLUS", "KIWOOM",
        "TIMEFOLIO", "스팩", "ETN", "리츠", "기업인수목적")

DEFAULTS = dict(min_cap=1000e8, min_amt20=10e8, lookback=10, near=-0.10, idx_dd=-0.10,
                hot_amt=2000e8, surge_mult=3.0, min_bars=252, keep_days=60)


def _num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _hangeul_won(s):
    """'1조 2,345억원' → 원"""
    if not s:
        return None
    s = str(s).replace(",", "")
    jo = re.search(r"([\d.]+)\s*조", s)
    eok = re.search(r"([\d.]+)\s*억", s)
    if not jo and not eok:
        return None
    return (float(jo.group(1)) * 1e12 if jo else 0) + (float(eok.group(1)) * 1e8 if eok else 0)


def listing(min_cap):
    """네이버 모바일 증권 시총순 전 종목 → DataFrame(code, symbol, name, market, cap)"""
    rows = []
    for mkt in ("KOSPI", "KOSDAQ"):
        n_mkt = 0
        for page in range(1, 40):
            r = None
            for a in range(3):
                try:
                    r = requests.get(f"https://m.stock.naver.com/api/stocks/marketValue/{mkt}?page={page}&pageSize=100",
                                     headers=BROWSER, timeout=20)
                    break
                except Exception:  # noqa: BLE001
                    time.sleep(2 * (a + 1))
            items = ((r.json() if r is not None and r.ok else {}) or {}).get("stocks") or []
            if page == 1 and items:
                print(f"  naver {mkt} 샘플 필드: { {k: items[0].get(k) for k in ('itemCode', 'stockName', 'marketValue', 'marketValueHangeul', 'stockEndType')} }")
            if not items:
                break
            stop = False
            for it in items:
                c, nm = str(it.get("itemCode", "")), str(it.get("stockName", "")).strip()
                cap = _hangeul_won(it.get("marketValueHangeul"))
                if cap is None:
                    v = _num(it.get("marketValue"))
                    cap = v * 1e8 if v is not None else None      # 모바일 API marketValue 단위 = 억원
                if cap is not None and cap < min_cap:
                    stop = True
                    break
                if it.get("stockEndType") not in (None, "stock") or not re.fullmatch(r"\d{6}", c) or not c.endswith("0"):
                    continue
                if any(w in nm.upper() for w in EXCL):
                    continue
                rows.append({"code": c, "symbol": c + SUFFIX[mkt], "name": nm, "market": mkt, "cap": cap})
                n_mkt += 1
            if stop:
                break
            time.sleep(0.3)
        print(f"  {mkt}: 시총 {min_cap / 1e8:,.0f}억 이상 {n_mkt}종목")
    return pd.DataFrame(rows).drop_duplicates("symbol")


def idx_state(d):
    c = d["Close"]
    e20, e60 = c.ewm(span=20, adjust=False).mean(), c.ewm(span=60, adjust=False).mean()
    hi = c.rolling(252, min_periods=60).max()
    return pd.DataFrame({"c": c, "e20": e20, "e60": e60, "dd": c / hi - 1, "r20": c.pct_change(20)})


def _streak(c):
    k = 0
    for i in range(len(c) - 1, 0, -1):
        if c[i] < c[i - 1]:
            k += 1
        else:
            break
    return k


def analyze(sym, d, ist, p):
    if len(d) < p["min_bars"]:
        return None
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    v = d["Volume"].fillna(0).to_numpy(float)
    amt = c * v
    n = len(c)
    i = n - 1
    if np.median(amt[-20:]) < p["min_amt20"] and amt[-20:].mean() < p["min_amt20"]:
        return None
    prior_max = pd.Series(h).shift(1).rolling(252, min_periods=200).max().to_numpy()
    nh = np.where(h > prior_max)[0]
    nh = nh[nh >= n - p["lookback"]]
    if not len(nh):
        return None
    k = int(nh[-1])                      # 가장 최근 신고가일
    first = int(nh[0])
    hi52 = float(h[-252:].max())
    from_hi = c[i] / hi52 - 1
    if from_hi < p["near"]:
        return None
    ath_prev = float(np.nanmax(h[:k])) if k > 0 else np.nan
    is_ath = bool(h[k] > ath_prev)
    dates = d.index
    # 지수 상태 (신고가 당일 / 오늘)
    ix = ist.reindex(dates).ffill()
    def ixs(j):
        r = ix.iloc[j]
        return {"below60": bool(r.c < r.e60), "below20": bool(r.c < r.e20), "dd": round(float(r.dd), 4),
                "r20": None if np.isnan(r.r20) else round(float(r.r20), 4)}
    ix_k, ix_now = ixs(k), ixs(i)
    weak = ix_k["below60"] or ix_k["dd"] <= p["idx_dd"]
    r20 = c[i] / c[i - 20] - 1
    r60 = c[i] / c[i - 60] - 1
    ir20 = float(ix.c.iloc[i] / ix.c.iloc[i - 20] - 1)
    ir60 = float(ix.c.iloc[i] / ix.c.iloc[i - 60] - 1)
    med60 = float(np.median(amt[i - 80:i - 20])) if i >= 80 else float(np.median(amt[:max(1, i - 20)]))
    mx20 = float(amt[-20:].max())
    wk = pd.Series(amt, index=dates).resample("W-FRI").sum()
    e20 = pd.Series(c).ewm(span=20, adjust=False).mean().to_numpy()
    # 신고가일 캔들: 종가가 고가 근처(윗꼬리 짧음)인지
    rng = h[k] - l[k]
    close_pos = float((c[k] - l[k]) / rng) if rng > 0 else 1.0
    return {
        "symbol": sym, "asof": str(dates[i].date()), "close": round(float(c[i]), 2),
        "chg": round(float(c[i] / c[i - 1] - 1), 4),
        "nh_date": str(dates[k].date()), "nh_first": str(dates[first].date()), "nh_days": int(len(nh)),
        "days_since": int(i - k), "ath": is_ath, "from_hi": round(float(from_hi), 4),
        "idx_weak": bool(weak), "idx_at_nh": ix_k, "idx_now": ix_now,
        "r20": round(float(r20), 4), "r60": round(float(r60), 4),
        "rel20": round(float(r20 - ir20), 4), "rel60": round(float(r60 - ir60), 4),
        "amt_max20": round(mx20), "amt_med60": round(med60), "surge_x": round(mx20 / med60, 1) if med60 > 0 else None,
        "amt_wk_max": round(float(wk.iloc[-8:].max())), "amt_nh": round(float(amt[k])),
        "close_pos": round(close_pos, 2), "e20_gap": round(float(c[i] / e20[i] - 1), 4),
        "streak": _streak(c),
    }


# ── 신고가 눌림 감시 (과거 주도주 백테스트 2026-12 기반) ──────────────────────────
# 기준선120 / 엔벨10-10 첫 이탈: 마지막 52주 신고가 후 60거래일 안만 유효. 같은 선은 종가가 선 위로 회복해야 다음 터치로 셈.
# 선반등 필터(국장 기준선120): 신고가 이후 저점 대비 +30% 이상 반등 이력 또는 +20% 반등 2회 이상이면 제외 (PF 3.4 → 1.0~1.4)
# 고점 대비 분할: 시총 5000억 이상 = 실적형 -50/-55/-60%, 미만 = 테마형 -55/-57.5/-60%. 테마형은 선반등 +50% 이상이면 비중 절반.
# 손절(기간청산 없이 % 손절, 익절 +10%/+20% 기준): 선 이탈 = 진입가 -15% (타이트 -10%), 분할 = 3차 매수가 -10%(실적) / -15%(테마)
PB = dict(line_days=60, dd_days=250, near_kj=0.10, near_env=0.08, dd_near=0.08, dd_runup=2.0, theme_cap=5000e8,
          bounce_x=0.30, legs_x=2, theme_bounce_x=0.50, sl_line=-0.15, sl_line_tight=-0.10, sl_dd_perf=-0.10, sl_dd_theme=-0.15)


def _touches(line, h, l, c, a, b):
    """a+1..b 구간 터치 수, 마지막 터치일, 회복 대기 여부"""
    cnt, need, last = 0, False, None
    for t in range(a + 1, b + 1):
        lv = line[t - 1]
        if np.isnan(lv):
            continue
        if need:
            if c[t] > line[t]:
                need = False
            continue
        if l[t] <= lv:
            cnt += 1; need = True; last = t
    return cnt, last, need


def _bounce(h, l, a, b):
    """a(고점)~b 구간: 그때까지 최저가 대비 최대 반등, +20% 반등 횟수"""
    best, mn = 0.0, l[a]
    legs, lo, got = 0, l[a], False
    for t in range(a + 1, b + 1):
        mn = min(mn, l[t]); best = max(best, h[t] / mn - 1)
        if l[t] < lo:
            lo, got = l[t], False
        if not got and h[t] / lo - 1 >= 0.20:
            legs += 1; got = True
    return best, legs


def pullback(sym, d, cap, q=PB):
    if len(d) < 260:
        return None
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    n = len(c); i = n - 1
    h250 = pd.Series(h).rolling(250, min_periods=200).max().shift(1).to_numpy()
    hits = np.where(h >= h250)[0]
    hits = hits[hits >= n - q["dd_days"] - 1]
    if not len(hits):
        return None
    lh = int(hits[-1]); days = i - lh
    if days == 0:
        return None                                    # 오늘 신고가 — 아직 눌림 아님
    peak = float(h[lh])
    cs = pd.Series(c)
    kj = ((pd.Series(h).rolling(120).max() + pd.Series(l).rolling(120).min()) / 2).to_numpy()
    env = (cs.rolling(10).mean() * 0.90).to_numpy()
    dd_now, dd_low = c[i] / peak - 1, float(l[lh + 1:].min() / peak - 1)
    theme = cap is not None and cap < q["theme_cap"]
    steps = (-0.55, -0.575, -0.60) if theme else (-0.50, -0.55, -0.60)
    lines = {}
    for nm, ln in (("kj", kj), ("env10", env)):
        cnt, last, need = _touches(ln, h, l, c, lh, i)
        lines[nm] = dict(level=round(float(ln[i]), 2), gap=round(float(c[i] / ln[i] - 1), 4) if ln[i] > 0 else None,
                         n=cnt, today=bool(last == i), wait=bool(need))
    # 선반등은 '오늘 신호'면 어제까지, 대기면 오늘까지
    sig_today = lines["kj"]["today"] and lines["kj"]["n"] == 1
    b_end = i - 1 if sig_today else i
    pre, legs = _bounce(h, l, lh, b_end) if b_end > lh else (0.0, 0)
    kr_filter = pre >= q["bounce_x"] or legs >= q["legs_x"]
    in_line = days <= q["line_days"]
    def st(nm, near):
        x = lines[nm]
        if not in_line:
            return "기간경과"
        if x["n"] == 1 and x["today"]:
            return "오늘 첫 이탈"
        if x["n"] == 0:
            return "첫 터치 대기" if x["gap"] is not None and x["gap"] <= near else "멀음"
        return f"{x['n']}회 터치" + (" · 회복 대기" if x["wait"] else "")
    kst, est = st("kj", q["near_kj"]), st("env10", q["near_env"])
    dd_lv = [round(peak * (1 + s), 2) for s in steps]
    dd_fill = sum(l[lh + 1:].min() <= v for v in dd_lv)
    runup = peak / float(l[max(0, lh - 250):lh + 1].min())
    dd_sl = dd_lv[-1] * (1 + (q["sl_dd_theme"] if theme else q["sl_dd_perf"]))
    dd_on = (days <= q["dd_days"] and runup >= q["dd_runup"] and dd_now <= steps[0] + q["dd_near"]
             and float(l[lh + 1:].min()) > dd_sl)       # 1차가 근처까지 왔고 손절가는 아직 안 깸
    show = kst in ("오늘 첫 이탈", "첫 터치 대기") or est in ("오늘 첫 이탈", "첫 터치 대기") or dd_on
    if not show:
        return None
    flags = []
    if kst != "기간경과" and kr_filter:
        flags.append("기준선 선반등 제외")
    if theme and pre >= q["theme_bounce_x"] and dd_on:
        flags.append("분할 비중 절반")
    return {
        "symbol": sym, "asof": str(d.index[i].date()), "close": round(float(c[i]), 2), "chg": round(float(c[i] / c[i - 1] - 1), 4),
        "high_date": str(d.index[lh].date()), "days": int(days), "peak": round(peak, 2),
        "dd_now": round(float(dd_now), 4), "dd_low": round(dd_low, 4), "type": "테마형" if theme else "실적형",
        "kj": {**lines["kj"], "status": kst, "sl": round(lines["kj"]["level"] * (1 + q["sl_line"]), 2)},
        "env10": {**lines["env10"], "status": est, "sl": round(lines["env10"]["level"] * (1 + q["sl_line"]), 2)},
        "pre_bounce": round(float(pre), 4), "legs20": int(legs), "kj_filtered": bool(kr_filter and kst != "기간경과"),
        "dd": {"levels": dd_lv, "filled": int(dd_fill), "on": bool(dd_on),
               "sl": round(dd_sl, 2)}, "runup": round(runup, 2),
        "flags": flags,
    }


def build(out_path=OUT, hist_path=HIST, universe_syms=None, params=None, download=None, freshen=None):
    p = {**DEFAULTS, **(params or {})}
    if download is None:
        from .prices import download  # noqa: PLC0415
    if freshen is None:
        from .prices import kr_freshen as freshen  # noqa: PLC0415
    lst = listing(p["min_cap"])
    if lst.empty:
        raise RuntimeError("종목 목록 0개")
    syms = list(lst["symbol"])
    t0 = time.time()
    px = download(list(IDX.values()) + syms, period="max")
    try:
        freshen(px, list(IDX.values()) + syms)
    except Exception as e:  # noqa: BLE001
        print(f"  네이버 보정 실패: {e}")
    print(f"  시세 {len(px)}/{len(syms) + 2} ({time.time() - t0:.0f}s)")
    ist = {m: idx_state(px[s]) for m, s in IDX.items() if s in px}
    meta = lst.set_index("symbol").to_dict("index")
    uni = set(universe_syms or [])
    rows = []
    for s in syms:
        if s not in px or meta[s]["market"] not in ist:
            continue
        try:
            r = analyze(s, px[s], ist[meta[s]["market"]], p)
        except Exception as e:  # noqa: BLE001
            print(f"  {s} 분석 실패: {e}")
            continue
        if not r:
            continue
        m = meta[s]
        r.update(name=m["name"], market=m["market"], cap=None if m["cap"] is None else round(m["cap"]),
                 in_universe=s in uni)
        tags = []
        if r["idx_weak"]:
            tags.append("지수약세")
        if r["ath"]:
            tags.append("역사적")
        if r["amt_max20"] >= p["hot_amt"]:
            tags.append("거래대금과열")
        if r["surge_x"] and r["surge_x"] >= p["surge_mult"]:
            tags.append("거래대금급증")
        if not r["in_universe"]:
            tags.append("유니버스밖")
        r["tags"] = tags
        rows.append(r)
    q = {**PB, **(p.get("pullback") or {})}
    pbs = []
    for s in syms:
        if s not in px:
            continue
        try:
            r = pullback(s, px[s], meta[s]["cap"], q)
        except Exception as e:  # noqa: BLE001
            print(f"  {s} 눌림 분석 실패: {e}")
            continue
        if r:
            m = meta[s]
            r.update(name=m["name"], market=m["market"], cap=None if m["cap"] is None else round(m["cap"]), in_universe=s in uni)
            pbs.append(r)
    rank = {"오늘 첫 이탈": 0, "첫 터치 대기": 1}
    pbs.sort(key=lambda r: (min(rank.get(r["kj"]["status"], 5), rank.get(r["env10"]["status"], 5), 2 if r["dd"]["on"] else 9), r["days"]))
    asof = max((r["asof"] for r in rows), default=None)
    # 등장 기록
    hist = {}
    try:
        hist = json.loads(hist_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    if asof:
        hist[asof] = sorted(r["symbol"] for r in rows)
    keep = sorted(hist)[-p["keep_days"]:]
    hist = {k: hist[k] for k in keep}
    for r in rows:
        seen = [k for k in keep if r["symbol"] in hist[k]]
        r["first_seen"], r["seen_days"] = (seen[0] if seen else asof), len(seen)
    rows.sort(key=lambda r: (not r["idx_weak"], r["days_since"], -r["rel60"]))
    idx_now = {}
    for m, st in ist.items():
        z = st.iloc[-1]
        idx_now[m] = {"close": round(float(z.c), 2), "dd": round(float(z.dd), 4), "below20": bool(z.c < z.e20),
                      "below60": bool(z.c < z.e60), "r20": round(float(z.r20), 4), "asof": str(st.index[-1].date())}
    out = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "asof": asof,
           "params": {k: v for k, v in p.items()}, "scanned": len(syms), "indexes": idx_now, "rows": rows,
           "pullback": pbs, "pb_params": q}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    hist_path.write_text(json.dumps(hist, ensure_ascii=False), encoding="utf-8")
    n_weak = sum(r["idx_weak"] for r in rows)
    return {"scanned": len(syms), "rows": len(rows), "idx_weak": n_weak, "pullback": len(pbs), "asof": asof}


if __name__ == "__main__":
    import csv
    uni = []
    for f in ("KOSPI200", "KOSDAQ150"):
        p = DATA / "constituents" / f"{f}.csv"
        if p.exists():
            uni += [r["symbol"] for r in csv.DictReader(p.open(encoding="utf-8-sig"))]
    info = build(universe_syms=uni)
    print("약세장 신고가:", info)
    d = json.loads(OUT.read_text(encoding="utf-8"))
    for r in d["rows"][:40]:
        print(f"{r['name']:<14}{r['symbol']:<11} 시총 {(r['cap'] or 0) / 1e8:>8,.0f}억 신고가 {r['nh_date']} "
              f"({r['days_since']}일전) 고가대비 {r['from_hi']:+.1%} rel60 {r['rel60']:+.1%} 급증 {r['surge_x']} {' '.join(r['tags'])}")
    print("\n신고가 눌림:", len(d["pullback"]))
    for r in d["pullback"][:40]:
        print(f"{r['name']:<14}{r['type']} 고점 {r['high_date']}({r['days']}일) 고점대비 {r['dd_now']:+.1%} 기준선 {r['kj']['status']}({r['kj']['gap']}) "
              f"엔벨10 {r['env10']['status']} 선반등 {r['pre_bounce']:.0%}/{r['legs20']} 분할 {r['dd']['on']} {r['flags']}")
    hit = [r for r in d["rows"] if r["symbol"].startswith("029460")]
    print("케이씨:", hit[0] if hit else "목록에 없음")
