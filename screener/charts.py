"""차트 모아보기용 데이터 — 감시 탭에 걸린 종목의 일봉 + 선 + 타점을 시장별 JSON으로.

섹션
  sw  연속하락 감시   : 고정 감시 + 순위 감시 + 거래대금 급증·신고가 (streak.json)   선: EMA20·EMA60   타점: 3·4일+ 연속하락
  br  신고가 후 첫 이탈: EMA20·EMA60 첫 이탈 대기 (watch.json br.wait / wait60)       선: EMA20·EMA60   타점: 신고가, 첫 이탈
  kj  기준선 120      : 첫 이탈 근접 + 최근 첫 이탈 (watch.json kj.near / below)       선: 기준선120      타점: 신고가, 첫 이탈
  en  엔벨·반토막    : 역사적 신고가 뒤 첫 이탈 근접·이탈 (entry.json)            선: SMA10·SMA20 엔벨로프, 고점 -50/-55%   타점: 신고가, 첫 이탈
  dd  고점대비 급락   : -50%/-55% 근접 + 첫 도달 진행중 (watch.json dd)               선: -50/-55/-60%·손절·EMA240  타점: 첫 도달
  ld  주도주 후보·관찰 : 판정 '주도주 후보'·'관찰' (latest.json, 지수별, 점수 높은 순)                       선: EMA5·10·20·60 + 엔벨로프(SMA10 -10%, SMA20 -6%, SMA20 -20%)
타점 규칙은 스크리너와 같다: 52주 신고가(고가가 직전 250봉 최고가 이상)가 나면 다시 '첫'으로 센다.

출력: docs/data/charts_KR.json, docs/data/charts_US.json
"""
import json
import math
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import entry_watch
from .common import DOCS_DATA

BARS2 = 520         # 2년 보기용. BARS 이전 봉은 charts_{시장}_old.json 에 따로 (화면에서 2년을 눌렀을 때만 받음)
OLD_LAP = 20        # 두 파일이 겹치는 봉 수 (장중 갱신으로 앞 봉이 빠져도 이어지게)
BARS = 260          # 화면에 줄 최대 봉 수(약 1년)
SW_RECENT = 60      # 연속하락 타점은 최근 60봉만
STREAK_IDX = {"KR": ("KOSPI200", "KOSDAQ150"), "US": ("NASDAQ100", "SP500")}
EN_KEYS = ("sym", "name", "src", "cap", "close", "ath", "ln", "bear", "th")
EN_NAME = {"e206": "20-6", "e1010": "10-10", "e2020": "20-20", "m50": "-50%", "m55": "-55%"}
STOP_DD = {"실적": 0.34, "테마": 0.36}


def _rd(v, us):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    if us or abs(v) < 100:
        return round(float(v), 2)
    return round(float(v))


def _read(name):
    try:
        return json.loads((DOCS_DATA / name).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def collect(mkt):
    """섹션별 종목 목록 [(sec, item)]"""
    out = {"ld": [], "en": [], "sw": [], "br": [], "kj": [], "dd": []}
    # 주도주 후보 (판정 결과, 지수별 · 두 지수에 다 있으면 출처를 합침)
    lat = _read("latest.json")
    cand = {}
    for ix in STREAK_IDX[mkt]:
        for t in ((lat.get("indexes") or {}).get(ix) or {}).get("stocks") or []:
            if t.get("grade") not in ("주도주 후보", "관찰"):
                continue
            r = cand.get(t["symbol"])
            if r:
                r["src"] += "·" + ix
                continue
            cand[t["symbol"]] = {"sym": t["symbol"], "name": t.get("name"), "src": ix, "tag": f"{ix} {t.get('rank')}위",
                                 "grade": t.get("grade"),
                                 "score": t.get("score"), "rank": t.get("rank"), "rs": t.get("rs"),
                                 "from_hi52": t.get("from_hi52"), "chg": t.get("chg1d")}
    out["ld"] = sorted(cand.values(), key=lambda x: -(x.get("score") or 0))     # 등급과 무관하게 점수 높은 순
    # 엔벨로프·반토막: 기본 화면에 보이는 종목만 (시가총액 큰 순 그대로)
    eb = (_read("entry.json") or {}).get(mkt) or {}
    for r in eb.get("rows") or []:
        if entry_watch.visible(r, eb["conf"]):
            out["en"].append({k: r.get(k) for k in EN_KEYS})
    st = _read("streak.json")
    seen = set()
    us = mkt == "US"
    for t in st.get("always") or []:
        is_kr = str(t.get("symbol", "")).endswith((".KS", ".KQ"))
        if is_kr == (not us) and t["symbol"] not in seen:
            seen.add(t["symbol"])
            out["sw"].append({"sym": t["symbol"], "name": t.get("name"), "tag": "고정 감시", "src": "고정 감시", "streak": t.get("streak"),
                              "above_ma20": t.get("above_ma20"), "chg": t.get("chg")})
    for ix in STREAK_IDX[mkt]:
        ib = (st.get("indexes") or {}).get(ix) or {}
        for kind, rows in (("순위", ib.get("top") or []), ("급증·신고가", ib.get("surge") or [])):
            for t in rows:
                if t["symbol"] in seen:
                    continue
                seen.add(t["symbol"])
                out["sw"].append({"sym": t["symbol"], "name": t.get("name"), "tag": f"{ix} {kind}", "src": ix, "streak": t.get("streak"),
                                  "above_ma20": t.get("above_ma20"), "chg": t.get("chg")})
    out["sw"].sort(key=lambda x: (-(x.get("streak") or 0)))
    w = (_read("watch.json") or {}).get(mkt) or {}
    br, kj, dd = w.get("br") or {}, w.get("kj") or {}, w.get("dd") or {}
    got = {}
    for line, rows, key in (("EMA20", br.get("wait") or [], "dist20"), ("EMA60", br.get("wait60") or [], "dist60")):
        for r in rows:
            it = got.setdefault(r["sym"], {"sym": r["sym"], "name": r.get("name"), "src": r.get("src"), "lines": [], "runup3": r.get("runup3"), "dfh": r.get("dfh")})
            it["lines"].append(line)
            it[key] = r.get(key)
    for r in br.get("recent") or []:                # 이미 첫 이탈한 종목 (최근 신호) — 대기 종목 뒤에, 최근 이탈 순
        it = got.setdefault(r["sym"], {"sym": r["sym"], "name": r.get("name"), "src": r.get("src"), "lines": [], "runup3": r.get("runup3"), "dfh": r.get("dfh")})
        it.setdefault("broke", []).append({"line": r.get("line"), "date": r.get("date"), "entry": r.get("entry"),
                                           "now": r.get("now"), "cb": r.get("close_below")})
    for it in got.values():
        if it.get("broke"):
            it["broke"].sort(key=lambda b: b.get("date") or "", reverse=True)
    out["br"] = sorted(got.values(), key=lambda x: (0, min(x.get("dist20") if x.get("dist20") is not None else 9,
                                                            x.get("dist60") if x.get("dist60") is not None else 9), "")
                       if x["lines"] else (1, 0, "".join(chr(255 - ord(ch)) for ch in (x["broke"][0].get("date") or ""))))
    for r in (kj.get("near") or []):
        if (r.get("next_n") or 1) == 1:
            out["kj"].append({"sym": r["sym"], "name": r.get("name"), "src": r.get("src"), "tag": "첫 이탈 근접", "dist": r.get("dist"), "runup3": r.get("runup3"), "dfh": r.get("dfh")})
    for r in (kj.get("below") or []):
        if (r.get("kj_n") or 1) == 1:
            out["kj"].append({"sym": r["sym"], "name": r.get("name"), "src": r.get("src"), "tag": "최근 첫 이탈", "dist": r.get("dist"),
                              "ago": r.get("kj_last_ago"), "dfh": r.get("dfh")})
    for key, tag in (("near50", "실적 -50% 근접"), ("near55", "테마 -55% 근접")):
        for r in dd.get(key) or []:
            out["dd"].append({"sym": r["sym"], "name": r.get("name"), "src": r.get("src"), "tag": tag, "cls": r.get("cls"), "peak": r.get("peak"),
                              "dd_now": r.get("dd_now"), "left": r.get("left"), "e240_zone": r.get("e240_zone")})
    for r in dd.get("now") or []:
        if r.get("status") in (None, "진행중"):
            out["dd"].append({"sym": r["sym"], "name": r.get("name"), "src": r.get("src"), "tag": f"{r.get('cls')} 첫 도달 진행중", "cls": r.get("cls"),
                              "peak": r.get("peak"), "dd_now": r.get("dd_now"), "e240_zone": r.get("e240_zone_now") or r.get("e240_zone"),
                              "stop": r.get("stop"), "date": r.get("date")})
    return out


def series(d, us, secs, extra):
    """한 종목 차트 데이터 + 섹션별 타점"""
    d = d.dropna(subset=["Open", "High", "Low", "Close"])
    if len(d) < 60:
        return None
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    cs = d["Close"]
    e20 = cs.ewm(span=20, adjust=False).mean().to_numpy()
    e60 = cs.ewm(span=60, adjust=False).mean().to_numpy()
    e240 = cs.ewm(span=240, adjust=False).mean().to_numpy()
    kj = ((d["High"].rolling(120).max() + d["Low"].rolling(120).min()) / 2).to_numpy()
    h250 = pd.Series(h).rolling(250, min_periods=120).max().shift(1).to_numpy()
    n = len(c)
    s0 = max(0, n - BARS)
    dates = [x.strftime("%Y-%m-%d") for x in d.index]
    mk = {"ld": [], "en": [], "sw": [], "br": [], "kj": [], "dd": []}
    # 신고가 재무장 루프 (첫 이탈 / 첫 도달)
    armed, peak = False, None
    first = {}
    last_hi = None
    for k in range(1, n):
        if not np.isnan(h250[k]) and h[k] >= h250[k]:
            armed, peak, last_hi = True, h[k], k
            first = {"e20": False, "e60": False, "kj": False, "dd": False}
            continue
        if not armed or k < s0:
            continue
        for key, ln, lab in (("e20", e20, "E20 첫"), ("e60", e60, "E60 첫"), ("kj", kj, "기준 첫")):
            if not first[key] and not np.isnan(ln[k - 1]) and l[k] <= ln[k - 1]:
                first[key] = True
                mk["kj" if key == "kj" else "br"].append({"t": dates[k], "p": "belowBar", "s": "arrowUp", "x": lab, "c": key})
        if not first["dd"] and peak and l[k] <= peak * 0.5:
            first["dd"] = True
            mk["dd"].append({"t": dates[k], "p": "belowBar", "s": "circle", "x": "MDD -50%", "c": "dd"})
    # 신고가 표시: 화면 안의 마지막 52주 신고가
    if last_hi is not None and last_hi >= s0:
        for sec in ("br", "kj", "ld"):
            mk[sec].append({"t": dates[last_hi], "p": "aboveBar", "s": "arrowDown", "x": "신고가", "c": "hi"})
    # 연속하락 3·4일+
    run = 0
    for k in range(1, n):
        run = run + 1 if c[k] < c[k - 1] else 0
        # 최근 SW_RECENT 봉 안의 3일째·4일째만 (그 이상 이어지면 마지막 날에 일수 표시)
        if k >= n - SW_RECENT and run >= 3:
            last = k == n - 1 or not (c[k + 1] < c[k])
            if run in (3, 4) or last:
                mk["sw"].append({"t": dates[k], "p": "aboveBar", "s": "arrowDown", "x": f"{run}일 하락", "c": "s4" if run >= 4 else "s3"})
    for sec in mk:
        mk[sec].sort(key=lambda m: m["t"])
    sl = slice(s0, n)
    # 역사적 신고가: 최근 250봉 안에 상장 이후 최고 고가를 찍었는지 (데이터 시작 이후 기준)
    ia = int(np.nanargmax(h))
    ath = {"d": dates[ia], "p": _rd(float(h[ia]), us), "ago": n - 1 - ia, "since": dates[0]} if n - 1 - ia < 250 else None
    old = {"t": dates[max(0, n - BARS2):min(n, s0 + OLD_LAP)]} if s0 > 0 else None
    so = slice(max(0, n - BARS2), min(n, s0 + OLD_LAP))

    def ln(key, arr):
        if old is not None:
            old[key] = [_rd(v, us) for v in arr[so]]
        return [_rd(v, us) for v in arr[sl]]
    out = {"t": dates[s0:], "o": ln("o", o), "h": ln("h", h), "l": ln("l", l), "c": ln("c", c), "mk": {k: v for k, v in mk.items() if k in secs}}
    if ath:
        out["ath"] = ath
    if "Volume" in d:
        vol = d["Volume"].fillna(0).to_numpy(float)
        out["v"] = [int(x) for x in vol[sl]]
        if old is not None:
            old["v"] = [int(x) for x in vol[so]]
    if "sw" in secs or "br" in secs:
        out["e20"], out["e60"] = ln("e20", e20), ln("e60", e60)
    if "kj" in secs:
        out["kj"] = ln("kj", kj)
    if "ld" in secs:      # 주도주 후보: EMA5·10·20·60 + 엔벨로프 기준 SMA10·SMA20 (화면에서 -10%/-6%/-20%)
        out["e5"] = ln("e5", cs.ewm(span=5, adjust=False).mean().to_numpy())
        out["e10"] = ln("e10", cs.ewm(span=10, adjust=False).mean().to_numpy())
        out["e20"], out["e60"] = ln("e20", e20), ln("e60", e60)
        out["s10"] = ln("s10", cs.rolling(10).mean().to_numpy())
        out["s20"] = ln("s20", cs.rolling(20).mean().to_numpy())
    if "en" in secs:
        out["s10"] = ln("s10", cs.rolling(10).mean().to_numpy())
        out["s20"] = ln("s20", cs.rolling(20).mean().to_numpy())
        en = extra.get("en") or {}
        out["en"] = {"peak": _rd(en["ath"]["p"], us)} if en else None
        shown = set(out["t"])
        if en and en["ath"]["d"] in shown:
            out["mk"]["en"].append({"t": en["ath"]["d"], "p": "aboveBar", "s": "arrowDown", "x": "역사적 신고가", "c": "hi"})
        for k, x in (en.get("ln") or {}).items():
            if x["st"] == "broke" and x["hit"] in shown:
                out["mk"]["en"].append({"t": x["hit"], "p": "belowBar", "s": "arrowUp", "x": EN_NAME[k], "c": k})
        out["mk"]["en"].sort(key=lambda m: m["t"])
    if "dd" in secs:
        out["e240"] = ln("e240", e240)
        pk = extra.get("peak") or (float(h[last_hi]) if last_hi is not None else None)
        if pk:
            cls = extra.get("cls") or "실적"
            out["dd"] = {"peak": _rd(pk, us), "lv": [_rd(pk * f, us) for f in (0.5, 0.45, 0.4)], "stop": _rd(pk * STOP_DD.get(cls, 0.34), us), "cls": cls}
    if old is not None:
        out["_old"] = old         # build() 가 따로 떼어 저장
    return out


SHARES_DAYS = 7     # 상장주식수는 자주 안 바뀜 → 7일마다 다시 조회


def _kr_num(t):
    """'1,049조 4,070억' → 원"""
    import re
    t = str(t).replace(",", "")
    jo = re.search(r"([\d.]+)\s*조", t)
    ek = re.search(r"([\d.]+)\s*억", t)
    v = (float(jo.group(1)) * 1e12 if jo else 0) + (float(ek.group(1)) * 1e8 if ek else 0)
    return v or None


def _shares_one(sym, us):
    if us:
        import yfinance as yf
        return int(yf.Ticker(sym).fast_info["shares"] or 0) or None
    import requests
    code = sym.split(".")[0]
    h = {"User-Agent": "Mozilla/5.0"}
    j = requests.get(f"https://m.stock.naver.com/api/stock/{code}/integration", headers=h, timeout=10).json()
    mv = next((_kr_num(x.get("value")) for x in j.get("totalInfos") or [] if x.get("code") == "marketValue"), None)
    b = requests.get(f"https://m.stock.naver.com/api/stock/{code}/basic", headers=h, timeout=10).json()
    px = float(str(b.get("closePrice") or "0").replace(",", "") or 0)
    return int(mv / px) if mv and px else None


def shares(mkt, syms):
    """상장주식수 {sym: 주식수}. 화면에서 시가총액 = 주식수 × 최근 종가(장중이면 현재가).
    국장은 네이버 시총 ÷ 현재가(보통주 기준), 미장은 yfinance. docs/data/shares.json 캐시."""
    from concurrent.futures import ThreadPoolExecutor
    p = DOCS_DATA / "shares.json"
    try:
        cache = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cache = {}
    today = datetime.now(timezone.utc).date()
    old = lambda s: (s not in cache or (today - datetime.strptime(cache[s][1], "%Y-%m-%d").date()).days >= SHARES_DAYS)
    todo = [s for s in syms if not s.startswith("^") and old(s)]
    us = mkt == "US"

    def one(s):
        try:
            return s, _shares_one(s, us)
        except Exception:  # noqa: BLE001
            return s, None
    ok = 0
    with ThreadPoolExecutor(6) as ex:
        for s, n in ex.map(one, todo):
            if n:
                cache[s] = [n, today.isoformat()]
                ok += 1
    if todo:
        print(f"  상장주식수 {mkt}: {ok}/{len(todo)} 새로 조회")
        p.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return {s: cache[s][0] for s in syms if s in cache}


def build(mkt, download, freshen=None):
    secs = collect(mkt)
    syms = list(dict.fromkeys(x["sym"] for v in secs.values() for x in v))
    if not syms:
        return {"symbols": 0}
    px = download(syms, period="max")   # 역사적 신고가 판정에 상장 이후 전체가 필요 (화면에는 마지막 BARS봉만)
    if mkt == "KR" and freshen:
        try:
            freshen(px, syms)
        except Exception as e:  # noqa: BLE001
            print(f"  차트 네이버 보정 실패: {e}")
    us = mkt == "US"
    member = {}
    extra = {}
    for sec, rows in secs.items():
        for r in rows:
            member.setdefault(r["sym"], set()).add(sec)
            if sec == "dd":
                extra[r["sym"]] = {**r, "en": (extra.get(r["sym"]) or {}).get("en")}
            if sec == "en":
                extra.setdefault(r["sym"], {})["en"] = r
    charts, olds = {}, {}
    for s in syms:
        if s not in px:
            continue
        try:
            ch = series(px[s], us, member[s], extra.get(s, {}))
        except Exception as e:  # noqa: BLE001
            print(f"  차트 {s} 실패: {e}")
            continue
        if ch:
            od = ch.pop("_old", None)
            if od:
                olds[s] = od
            charts[s] = ch
    try:
        for s, n in shares(mkt, list(charts)).items():
            charts[s]["sh"] = n
    except Exception as e:  # noqa: BLE001
        print(f"  상장주식수 실패: {e}")
    for sec in secs:
        secs[sec] = [r for r in secs[sec] if r["sym"] in charts]
    asof = max((ch["t"][-1] for ch in charts.values()), default=None)
    lat = _read("latest.json")   # 스크리너 분석 화면(상세 패널)이 있는 종목 = 판정 결과에 있는 종목
    has = {t.get("symbol") for b in (lat.get("indexes") or {}).values() for t in (b.get("stocks") or [])}
    out = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "market": mkt, "asof": asof,
           "an": sorted(s for s in charts if s in has), "sections": secs, "charts": charts}
    p = DOCS_DATA / f"charts_{mkt}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    po = DOCS_DATA / f"charts_{mkt}_old.json"
    po.write_text(json.dumps({"generated": out["generated"], "charts": olds}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return {"symbols": len(charts), **{k: len(v) for k, v in secs.items()}, "kb": round(p.stat().st_size / 1024)}


if __name__ == "__main__":
    import sys
    from . import prices
    for m in (sys.argv[1:] or ["KR", "US"]):
        print(m, build(m, prices.download, prices.kr_freshen))
