"""주봉 엔벨로프 하단 근접 감시 (국장·미장) — 시가총액 1~200위

규칙 (Jin 2026-12-30)
  - 선: 주봉 10-10(10주 단순이평 -10%) · 20-20(20주 단순이평 -20%)
  - 근접: 종가가 선 위이고 5% 미만으로 남음. 신고가 조건 없음 (일봉 엔벨 탭과 다른 점)
  - 이미 선 아래로 내려간 종목은 따로 보여 준다
  - 선은 '지난주까지 끝난 주봉'의 이평으로 만든 가격 = 이번 주에 미리 걸 수 있는 값. 한 주가 끝나면 다음 주 선으로 바뀐다
  - 국장 순위: 코스피·코스닥 합친 시가총액. 우선주·ETF·스팩·리츠 제외
  - 미장 순위: S&P 500·나스닥 100 종목의 시가총액. 같은 회사의 둘째 주식(GOOG 등) 제외
출력: docs/data/week_env.json — 주문 기능 없음
실행: python -m screener.week_env KR US   (이 감시만 따로)
"""
import re
from datetime import datetime, timedelta, timezone

import pandas as pd

from .common import DATA, DOCS_DATA, load_config, num, read_json, write_json
from .universe import BROWSER

OUT = DOCS_DATA / "week_env.json"
LINES = {"w1010": (10, 0.90), "w2020": (20, 0.80)}
DEFAULTS = {"top": 200, "near": 0.05, "keep": 0.15}      # keep: 장중에 현재가를 다시 받아 볼 거리
OFF = {"01-01", "03-01", "05-01", "05-05", "06-06", "08-15", "10-03", "10-09", "12-25", "12-31"}   # 날짜가 고정된 휴장일

TWIN = {"GOOG", "FOX", "NWS"}      # 같은 회사 주식이 둘일 때 빼는 쪽
BASE = {"KR": "^KS11", "US": "^GSPC"}


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg.get("week_env") or {}).items() if not k.startswith("_")})
    return c


def top_caps(n):
    """코스피·코스닥 보통주를 시가총액 큰 순으로 n개 → [{sym, code, name, src, cap, rank}]"""
    import requests

    rows = {}
    for mkt, suf, src in (("KOSPI", ".KS", "코스피"), ("KOSDAQ", ".KQ", "코스닥")):
        got = 0
        for page in range(1, 9):
            r = requests.get(f"https://m.stock.naver.com/api/stocks/marketValue/{mkt}?page={page}&pageSize=100", headers=BROWSER, timeout=20)
            r.raise_for_status()
            items = r.json().get("stocks") or []
            for it in items:
                c, nm, cap = str(it.get("itemCode", "")), str(it.get("stockName", "")).strip(), num(it.get("marketValueRaw"))
                if it.get("stockEndType") not in (None, "stock") or not re.fullmatch(r"[0-9A-Z]{5}0", c) or not cap \
                        or nm.endswith("리츠") or "스팩" in nm:
                    continue
                rows[c] = {"sym": c + suf, "code": c, "name": nm, "src": src, "cap": cap}
                got += 1
            if len(items) < 100 or got >= n:
                break
    out = sorted(rows.values(), key=lambda r: -r["cap"])[:n]
    if len(out) < n:
        raise RuntimeError(f"시가총액 순위를 {len(out)}종목만 받음")
    return [{**r, "rank": i} for i, r in enumerate(out, 1)]


def top_caps_us(n, unis=None):
    """S&P 500·나스닥 100 종목을 시가총액 큰 순으로 n개. 시가총액은 스크리너 재무 캐시(며칠 간격으로 갱신) 값"""
    from . import universe

    fc = read_json(DATA / "fundamentals.json", {})
    unis = unis or {k: universe.get_constituents(k) for k in ("NASDAQ100", "SP500")}
    rows = {}
    for idx, (df, _) in unis.items():
        for r in df.itertuples():
            f = fc.get(r.symbol) or {}
            if r.symbol in rows:
                rows[r.symbol]["src"] += f"·{idx}"
            elif f.get("mktcap") and r.symbol not in TWIN:
                nm = r.name if isinstance(r.name, str) and r.name != "nan" else f.get("name")
                rows[r.symbol] = {"sym": r.symbol, "code": r.symbol, "name": nm or r.symbol, "src": idx, "cap": float(f["mktcap"])}
    out = sorted(rows.values(), key=lambda r: -r["cap"])[:n]
    if len(out) < n:
        raise RuntimeError(f"시가총액 순위를 {len(out)}종목만 받음")
    return [{**r, "rank": i} for i, r in enumerate(out, 1)]


def week_done(day, mkt="KR"):
    """day 가 그 주의 마지막 거래일인가"""
    if mkt == "US":
        from .step3_watch import us_next_day
        return us_next_day(day).to_period("W-SUN") > day.to_period("W-SUN")
    d = day + timedelta(days=1)
    while d.weekday() < 5:
        if d.strftime("%m-%d") not in OFF:
            return False
        d += timedelta(days=1)
    return True


def us_open(day):
    """day 의 미국 정규장이 아직 안 끝났나 (장중에 돌리면 마지막 일봉이 진행 중이다)"""
    now = pd.Timestamp.now(tz="America/New_York")
    return now.strftime("%Y-%m-%d") == day.strftime("%Y-%m-%d") and now.hour < 16


def scan(d, asof, done=None):
    """일봉 한 종목 → {선: {lv, dist, touch, below}}. below = 종가가 선 아래로 끝난 주가 이어진 수(이번 주 포함)"""
    w = d.groupby(d.index.to_period("W-SUN")).agg(Low=("Low", "min"), Close=("Close", "last"))
    cur = asof.to_period("W-SUN")
    done = week_done(asof) if done is None else done
    out = {}
    for k, (n, f) in LINES.items():
        ma = w["Close"].rolling(n).mean() * f
        used = ma.shift(1)                                  # 그 주에 쓴 선
        hist = w[(w.index < cur) | done]
        nxt = float(ma[hist.index].iloc[-1]) if len(hist) >= n else None
        if nxt is None:
            continue
        c = float(d["Close"].iloc[-1])
        below = 0
        if c < nxt:
            below = 1
            for i in range(len(w) - 1 - (0 if done else 1), -1, -1):
                if not w["Close"].iloc[i] < used.iloc[i]:
                    break
                below += 1
        out[k] = {"lv": nxt, "dist": c / nxt - 1, "touch": bool(not done and w["Low"].iloc[-1] <= nxt), "below": below}
    return out


def run(cfg, download, freshen=None, mkt="KR", unis=None):
    c, base = conf(cfg), BASE[mkt]
    top = top_caps(int(c["top"])) if mkt == "KR" else top_caps_us(int(c["top"]), unis)
    syms = [r["sym"] for r in top]
    px = download([base] + syms, period="1y", adjust=False)
    if mkt == "KR":
        freshen(px, [base] + syms, count=250)
    asof = px[base].index[-1]
    done = week_done(asof, mkt) and not (mkt == "US" and us_open(asof))
    rows, miss = [], []
    for r in top:
        d = px.get(r["sym"])
        if d is None or (asof - d.index[-1]).days > 5 or float(d["Volume"].iloc[-5:].fillna(0).sum()) == 0:
            miss.append(r["name"])
            continue
        ln = scan(d, asof, done)
        hi = float(d["High"].max())
        if ln:
            rows.append({**r, "close": float(d["Close"].iloc[-1]), "hi52": hi, "ln": ln})
    mon = (asof - timedelta(days=asof.weekday()) + timedelta(days=7 if done else 0)).strftime("%Y-%m-%d")
    doc = read_json(OUT, {})
    doc[mkt] = {"asof": asof.strftime("%Y-%m-%d"), "week": mon, "universe": len(rows), "missing": miss, "conf": c,
                "generated": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"), "rows": rows}
    write_json(OUT, doc)
    cnt = {k: [sum(0 <= r["ln"][k]["dist"] < c["near"] for r in rows if k in r["ln"]), sum(r["ln"][k]["dist"] < 0 for r in rows if k in r["ln"])] for k in LINES}
    return {"종목": len(rows), "빠짐": len(miss), "기준일": asof.strftime("%Y-%m-%d"), "선 적용 주": mon, "근접/아래": cnt}


def live(r, q, asof):
    """현재가 반영. 선은 그대로, 거리·닿음만 바뀐다. 반환: 바뀌었으면 True"""
    day, _, _, low, cl = q[:5]
    if day <= asof:
        return False
    r["close"] = cl
    for x in r["ln"].values():
        x["dist"] = cl / x["lv"] - 1
        x["touch"] = bool(x["touch"] or low <= x["lv"])
        x["below"] = max(1, x["below"]) if cl < x["lv"] else 0
    return True


def refresh_live(quotes, mkt="KR"):
    doc = read_json(OUT, {})
    b = doc.get(mkt)
    if not b:
        return "자료 없음"
    near = [r for r in b["rows"] if any(abs(x["dist"]) <= b["conf"]["keep"] for x in r["ln"].values())]
    qs = quotes([r["sym"] for r in near])
    n = sum(live(r, qs[r["sym"]], b["asof"]) for r in near if r["sym"] in qs)
    if n:
        b["live"] = {"at": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"), "updated": n}
        write_json(OUT, doc)
    return n


if __name__ == "__main__":
    import sys

    from . import prices
    for m in sys.argv[1:] or ["KR", "US"]:
        print(m, run(load_config(), prices.download, prices.kr_freshen, m.upper()))
