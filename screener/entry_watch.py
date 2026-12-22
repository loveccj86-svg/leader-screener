"""엔벨로프·반토막 타점 감시 (국장/미장) — 역사적 신고가를 갱신한 뒤 '첫 이탈'만

규칙 (Jin 2026-12-23)
  - 대상: 역사적 신고가(상장 후 최고 고가) 갱신 뒤, 선마다 처음 닿는 자리만. 신고가를 다시 갱신하면 모든 선을 새로 센다
  - 선: 엔벨 20-6(20일 단순이평 -6%) · 10-10 · 20-20 · 고점 -50% · 고점 -55%
    엔벨은 '전날까지의 이평'으로 만든 가격 = 장 시작 전에 미리 걸 수 있는 가격. 표시하는 선(lv)은 다음 거래일에 쓸 가격이다
  - 근접: 아직 안 닿았고 종가가 선 위 near(5%) 안   이탈: 장중 저가가 선에 닿음
  - 이탈한 뒤 종가가 선 위로 올라오면 그날까지만 보여 주고 다음 날부터 뺀다
  - 반토막 매수 구간은 첫 도달 가격부터 그 가격의 -10%까지 (고점 100 이면 50→45, 45→40.5)
  - 주의 표시: 신고가 뒤 음봉 하루가 그날 고가에서 종가까지 고점의 40% 이상 떨어진 적이 있으면 bear (목록에서 빼지는 않음)
대장주: 테마(screener/themes.py) 안 1년 상승률 · 시가총액 · 60일 평균 거래대금 각각 1~3등
가격: 분할만 반영하고 배당은 되돌리지 않은 값 (배당 수정주가를 쓰면 옛 고점이 낮아져 신고가를 잘못 센다)
출력: docs/data/entry.json  — 주문 기능 없음
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np

from . import themes
from .common import DATA, DOCS_DATA, read_json, write_json

OUT = DOCS_DATA / "entry.json"
ENV = {"e206": (20, 0.94), "e1010": (10, 0.90), "e2020": (20, 0.80)}
HALF = {"m50": 0.50, "m55": 0.45}
LINES = [*ENV, *HALF]
DEFAULTS = {
    "near": 0.05,            # 근접: 종가가 선 위 5% 이내
    "keep": 0.15,            # 장중에 새로 근접할 수 있어 15% 이내까지 저장 (화면에는 near 안만)
    "broke_days": 20,        # 화면 기본: 이탈한 지 이 거래일 안
    "bear": 0.40,            # 하루 음봉 낙폭(고점 대비) 주의 표시
    "amt_days": 60,          # 평균 거래대금 기간
    "min_group_kr": 5, "min_group_us": 4,   # 이보다 작은 테마는 등수를 매기지 않음
    "min_amt_kr": 10e8,      # 지수 밖 테마 대장주를 넣을 최소 평균 거래대금
}


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg.get("entry_watch") or {}).items() if not k.startswith("_")})
    return c


def _sma(c, n):
    s = np.cumsum(np.insert(c, 0, 0.0))
    out = np.full(len(c), np.nan)
    out[n - 1:] = (s[n:] - s[:-n]) / n
    return out


def scan(d, keep=0.15, bear=0.40):
    """한 종목. 반환 {"ath": {...}, "bear": 비율|None, "ln": {선: {...}}} 또는 None(해당 없음)
    ln: st near|broke, lv 다음 거래일 선 가격, dist 종가/선-1, broke 면 hit(닿은 날) ago(거래일) entry(체결 추정가) rec(오늘 종가가 선 위로 회복)"""
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    n = len(c)
    if n < 25:
        return None
    prev = np.maximum.accumulate(h)[:-1]
    ath = np.flatnonzero(h[1:] > prev) + 1
    ath = ath[ath >= 20]                       # 이평이 생긴 뒤의 신고가만 (백테스트와 같은 기준)
    if not len(ath):
        return None
    a = int(ath[-1])
    dates = d.index
    peak = float(h[a])
    ln = {}
    for key in LINES:
        if key in ENV:
            w, f = ENV[key]
            nxt = _sma(c, w) * f               # nxt[i] = i일 종가까지로 만든, i+1일에 쓰는 선
        else:
            nxt = np.full(n, peak * HALF[key])
        lv = float(nxt[-1])
        dist = c[-1] / lv - 1
        hit = np.flatnonzero(l[a + 1:] <= nxt[a:-1])
        if not len(hit):
            if dist <= keep:
                ln[key] = {"st": "near", "lv": lv, "dist": dist}
            continue
        k = a + 1 + int(hit[0])
        used = nxt[k - 1:-1]                   # k일부터 각 날에 쓴 선
        above = np.flatnonzero(c[k:] > used)
        rec = bool(len(above))
        if rec and k + int(above[0]) < n - 1:  # 어제까지 이미 회복 → 끝난 자리
            continue
        ln[key] = {"st": "broke", "lv": lv, "dist": dist, "hit": dates[k].strftime("%Y-%m-%d"), "ago": n - 1 - k,
                   "entry": float(min(o[k], nxt[k - 1])), "rec": rec, "done": rec}   # done = 장 마감 때 이미 회복 → 다음 날 목록에서 빠짐
    if not ln:
        return None
    dn = np.where(c[a:] < o[a:], (h[a:] - c[a:]) / peak, 0.0)
    return {"ath": {"p": peak, "d": dates[a].strftime("%Y-%m-%d"), "ago": n - 1 - a}, "ln": ln,
            "bear": float(dn.max()) if dn.max() >= bear else None}


def metrics(d, cap, amt_days):
    c = d["Close"].to_numpy(float)
    v = d["Volume"].fillna(0).to_numpy(float)
    if len(c) < 60:
        return None
    base = c[-253] if len(c) >= 253 else c[0]   # 상장 1년 미만은 첫 종가부터
    return {"ret": float(c[-1] / base - 1), "cap": cap, "amt": float(np.mean(c[-amt_days:] * v[-amt_days:]))}


def splice(new, old):
    """네이버로 바꾼 일봉은 최근 봉뿐 → 그 앞을 야후로 이어 붙인다 (안 그러면 옛 고점이 사라져 신고가를 잘못 센다)"""
    import pandas as pd

    if old is None or new is None or not len(old) or old.index[0] >= new.index[0]:
        return new
    both = new.index.intersection(old.index)
    if len(both) < 20:
        return new
    head = old[old.index < new.index[0]].copy()
    near = both[:60]
    f = float(np.median(new.loc[near, "Close"] / old.loc[near, "Close"]))
    if abs(f - 1) > 0.005:                      # 한쪽만 분할이 반영된 경우
        for k in ("Open", "High", "Low", "Close"):
            head[k] = head[k] * f
    cols = ["Open", "High", "Low", "Close", "Volume"]
    return pd.concat([head[cols], new[cols]])


def broken_kr(d):
    """국장은 하루 ±30% 제한 → 그보다 큰 종가 변화는 분할 미반영 등 잘못된 자료 (상장 첫 며칠 제외)"""
    c = d["Close"].to_numpy(float)
    r = np.abs(c[6:] / c[5:-1] - 1) if len(c) > 6 else np.array([])
    return bool(len(r) and r.max() > 0.32)


def history(mkt, syms, download, freshen=None, naver=None):
    """상장 이후 전체 일봉"""
    px = download(syms, period="max", adjust=False)
    if mkt != "KR":
        return px
    old = dict(px)
    if freshen:
        freshen(px, syms, count=60)            # 최근 봉만 받아 아래에서 이어 붙인다
        for s in px:
            if s in old and px[s] is not old[s]:
                px[s] = splice(px[s], old[s])
    bad = [s for s in px if broken_kr(px[s])] if naver else []

    def one(s):
        try:                                    # 종가 보정(krx)은 조회가 많아 끄고, 최근 1년은 이미 받은 값을 쓴다
            d = naver(s.split(".")[0], 8000, krx=False)
        except Exception:  # noqa: BLE001
            return s, None
        if d is None or len(d) < 60 or d.index[0] > px[s].index[0] + timedelta(days=400):
            return s, None
        return s, next((x for x in (splice(px[s].iloc[-250:], d), d) if not broken_kr(x)), None)

    fixed = 0
    with ThreadPoolExecutor(8) as ex:
        for s, d in ex.map(one, bad):
            if d is not None:
                px[s] = d
                fixed += 1
    if bad:
        print(f"  하루 32% 넘게 변한 국장 자료 {len(bad)}종목 · 네이버로 교체 {fixed}")
    return px


def build(mkt, px, groups, caps, names, sources, cfg, year=None):
    """px: 목록에 넣을 종목의 전체 일봉. year: 등수 계산용 1년 일봉(px 에 없는 테마 구성 종목)"""
    c = conf(cfg)
    met = {}
    for src in (year or {}, px):
        for s, d in src.items():
            m = metrics(d, caps.get(s), c["amt_days"]) if not s.startswith("^") else None
            if m:
                met[s] = m
    lead = themes.rank_groups(groups, met, c["min_group_kr"] if mkt == "KR" else c["min_group_us"])
    for a, b in themes.SECOND_CLASS.items():
        if mkt == "US" and b in lead:
            lead[a] = lead[b]
    asof = max((d.index[-1] for s, d in px.items() if not s.startswith("^")), default=None)
    if asof is None:
        return None
    rows, uni = [], 0
    for s, d in px.items():
        if s.startswith("^") or s not in met or (asof - d.index[-1]).days > 5 or float(d["Volume"].iloc[-5:].fillna(0).sum()) == 0:
            continue                            # 거래정지·상장폐지
        uni += 1
        r = scan(d, c["keep"], c["bear"])
        if r:
            rows.append({"sym": s, "code": s.split(".")[0] if mkt == "KR" else s, "name": names.get(s) or s, "src": sources.get(s, ""),
                         "cap": caps.get(s), "close": float(d["Close"].iloc[-1]), "ret": met[s]["ret"], "amt": met[s]["amt"],
                         "th": lead.get(s, []), "since": d.index[0].strftime("%Y-%m-%d"), **r})
    rows.sort(key=lambda r: -(r["cap"] or 0))
    return {"asof": asof.strftime("%Y-%m-%d"), "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "universe": uni,
            "groups": len(groups), "conf": c, "rows": rows}


def run(mkt, cfg, unis, download, freshen=None, naver=None):
    from . import watch
    c = conf(cfg)
    fcache = read_json(DATA / "fundamentals.json", {})
    shares = read_json(watch.SHARES_FILE, {})
    names, sources = {}, {}
    for idx, (df, _) in unis.items():
        for r in df.itertuples():
            names.setdefault(r.symbol, r.name if isinstance(r.name, str) and r.name != "nan" else None)
            sources[r.symbol] = f"{sources[r.symbol]}·{idx}" if r.symbol in sources else idx
    for s, (nm, _) in watch.leaders_for(mkt).items():
        names[s] = names.get(s) or nm
        sources.setdefault(s, "과거주도주")
    syms = sorted(names)
    year = {}
    kr = themes.load_kr() if mkt == "KR" else {}
    if mkt == "KR":
        groups = themes.groups_kr(kr)
        extra = sorted({s for v in groups.values() for s in v} - set(syms))
        year = download(extra, period="1y", adjust=False) if extra else {}
        for s in extra:
            names[s] = kr["names"].get(s.split(".")[0])
            sources[s] = "테마 대장주"
    else:
        groups = themes.groups_us(syms, fcache)

    def cap_of(s, d):
        v = (kr.get("cap") or {}).get(s.split(".")[0])
        if v:
            return v
        if (fcache.get(s) or {}).get("mktcap"):
            return float(fcache[s]["mktcap"])
        return float(shares[s]) * float(d["Close"].iloc[-1]) if shares.get(s) else None

    px = history(mkt, syms, download, freshen, naver)
    if year:   # 지수 밖 종목은 테마 1~3등이면서 거래대금이 있는 것만 목록에 넣는다
        met = {s: metrics(d, cap_of(s, d), c["amt_days"]) for s, d in {**year, **px}.items()}
        met = {s: m for s, m in met.items() if m}
        lead = themes.rank_groups(groups, met, c["min_group_kr"])
        more = sorted(s for s in lead if s in year and met[s]["amt"] >= c["min_amt_kr"])
        px.update(history(mkt, more, download, freshen, naver) if more else {})
        print(f"  테마 {len(groups)}개 · 지수 밖 구성 종목 {len(extra)} 중 대장주 {len(more)}종목 추가")
    caps = {s: cap_of(s, d) for s, d in {**year, **px}.items()}
    block = build(mkt, px, groups, caps, names, sources, cfg, year)
    if not block:
        return None
    doc = read_json(OUT, {})
    doc[mkt] = block
    write_json(OUT, doc)
    n = {k: [sum(1 for r in block["rows"] if (r["ln"].get(k) or {}).get("st") == "near" and r["ln"][k]["dist"] <= c["near"]),
             sum(1 for r in block["rows"] if (r["ln"].get(k) or {}).get("st") == "broke" and r["ln"][k]["ago"] <= c["broke_days"])] for k in LINES}
    return {"universe": block["universe"], "groups": len(groups), "rows": len(block["rows"]), "근접/이탈": n}


def visible(r, c):
    """기본 화면에 보이는 선 (근접 near 안 · 이탈 broke_days 안)"""
    return [k for k, x in r["ln"].items() if (x["dist"] <= c["near"] if x["st"] == "near" else x["ago"] <= c["broke_days"])]


def live(row, q, asof, c):
    """장중 현재가 반영. q = (날짜, 시, 고, 저, 종, ...). 선 가격은 고정이고 거리·이탈만 바뀐다. 신고가를 새로 쓰면 False(목록에서 뺌)
    asof 와 같은 날의 값이면 선이 '다음 날' 것이라 닿음 판정을 하지 않는다"""
    day, o, h, l, cl = q[:5]
    if day <= asof:
        return True
    if h > row["ath"]["p"]:
        return False
    row["close"] = cl
    row["ln"] = {k: x for k, x in row["ln"].items() if not (x["st"] == "broke" and x["hit"] <= asof and x.get("done"))}
    for x in row["ln"].values():
        x["dist"] = cl / x["lv"] - 1
        if x["st"] == "near" and l <= x["lv"]:
            x.update(st="broke", hit=day, ago=0, entry=min(o, x["lv"]))
        if x["st"] == "broke":
            x["rec"] = cl > x["lv"]
    return True


def refresh_live(mkt, qs):
    doc = read_json(OUT, {})
    b = doc.get(mkt)
    if not b:
        return 0
    keep = [r for r in b["rows"] if r["sym"] not in qs or (live(r, qs[r["sym"]], b["asof"], b["conf"]) and r["ln"])]
    n = sum(1 for r in keep if r["sym"] in qs and qs[r["sym"]][0] > b["asof"])
    b["rows"] = keep
    if n:
        b["live"] = {"at": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"), "updated": n}
        write_json(OUT, doc)
    return n
