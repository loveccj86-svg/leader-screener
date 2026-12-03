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
           "params": {k: v for k, v in p.items()}, "scanned": len(syms), "indexes": idx_now, "rows": rows}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    hist_path.write_text(json.dumps(hist, ensure_ascii=False), encoding="utf-8")
    n_weak = sum(r["idx_weak"] for r in rows)
    return {"scanned": len(syms), "rows": len(rows), "idx_weak": n_weak, "asof": asof}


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
    hit = [r for r in d["rows"] if r["symbol"].startswith("029460")]
    print("케이씨:", hit[0] if hit else "목록에 없음")
