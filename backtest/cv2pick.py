"""관심종목 '전략 타점' 칸: 백테스트 장부의 확정 타점 세 가지에 지금 가까운 종목을 고른다 (GitHub Actions 전용, 주문 기능 없음)

python backtest/cv2pick.py kr|us <main 체크아웃 폴더> [자료 폴더]
- 결과: backtest/results_cv2pick/pick_kr.json · pick_us.json, codes_kr.txt · codes_us.txt (차트 일봉을 받을 종목)
- 전략 (Jin 확정 2026-12-22~23)
  e2020  엔벨 20-20: 역사적 신고가를 새로 쓴 뒤 20일선 −20% 선에 처음 닿는 자리. 테마 대장주(1년 상승률이나 60일 거래대금 1~3등)만, 3등은 비추천
  half   반토막 분할: 역사적 신고가 뒤 고점 −50%(대형)·−55%(소형 테마주)에 처음 닿은 가격부터 그 가격의 −10%까지. 하루 음봉이 고점의 40% 이상이면 뺀다
  ipo85  수직 낙하 신규상장주: 상장 뒤 고점에서 −85%까지 60거래일 넘게 걸린 종목. −85%부터 그 가격의 −10%까지 5분할, 10거래일. 미장은 본전이라 쓰지 않는다
- 대형 = 국장은 고점을 찍은 날 시가총액 200위 안 (Jin 확정 2026-12-26, 백테스트와 같은 기준). 5번, 소형은 10번 나눠 산다. 미장은 정한 것이 없어 지금 시가총액 200위를 임시로 쓴다
- 닿기 전에는 종가가 첫 매수가 위 SOON 안이면 넣는다. 닿은 뒤에는 첫 매수가의 −10%~+5% 사이이고 KEEP 거래일 안일 때만 남긴다
국장: 과거 일봉(marcap, 1995~)에 네이버 최근 봉을 이어 전 종목을 거르고, 걸린 종목만 네이버 전체 일봉으로 다시 판정한다
미장: 스크리너 docs/data/entry.json 의 후보(선 위 15% 안)를 야후 전체 일봉으로 다시 판정한다
"""
import json
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

H = Path(__file__).resolve().parent
OUT = H / "results_cv2pick"
NEAR, SOON, WIDE = 0.05, 0.15, 0.25
KEEP = {"e2020": 20, "half": 20, "ipo85": 10}
BIG, MIN_AMT, MIN_TH = 200, 10e8, 5
# Jin이 전략을 직접 정한 종목 {코드: {"s": 전략, "a": 그때 고점 날}}. 그 전략으로만 넣고 15%보다 멀어도 보인다. 고점 날이 바뀌면(새 신고가) 다시 자동으로 고른다
FORCE = json.loads((H / "cv2pick_force.json").read_text()) if (H / "cv2pick_force.json").exists() else {}


def forced(c, r):
    """이 자리에 정해 둔 전략이 있으면 그 전략, 없으면 None"""
    f = FORCE.get(c)
    return f["s"] if f and f["a"] == r["a"] else None


def sma(c, n):
    s = np.cumsum(np.insert(c, 0, 0.0))
    r = np.full(len(c), np.nan)
    r[n - 1:] = (s[n:] - s[:-n]) / n
    return r


def ath(h):
    """이평이 생긴 뒤 마지막으로 역사적 신고가를 쓴 봉"""
    a = np.flatnonzero(h[1:] > np.maximum.accumulate(h)[:-1]) + 1
    a = a[a >= 20]
    return int(a[-1]) if len(a) else None


def ipo(o, h, l, c):
    """상장 250봉 안에 −50%가 된 수직 낙하(5거래일 안, 또는 하루 음봉이 고점의 30% 이상). 고점을 다시 넘었으면 None"""
    pk, ip, hit = h[0], 0, None
    for i in range(1, min(len(c), 250)):
        if l[i] <= pk * 0.5:
            hit = i
            break
        if h[i] > pk:
            pk, ip = h[i], i
    if hit is None or h[ip + 1:].max() > pk:
        return None
    if hit - ip >= 5 and max((o[i] - c[i]) / pk for i in range(ip, hit + 1)) < 0.3:
        return None
    return ip


def judge(p, key, big=lambda day: False):
    """한 종목·한 전략 → 자리 정보. 해당 없으면 None. big(고점 날) = 대형인지. st: hit 닿음 / near 5% 안 / soon 15% 안 / far 그보다 멂(가장 가까운 종목 안내용)"""
    o, h, l, c, D = p["o"], p["h"], p["l"], p["c"], p["t"]
    n = len(c)
    if n < 25:
        return None
    a = ipo(o, h, l, c) if key == "ipo85" else ath(h)
    if a is None or a >= n - 1:
        return None
    pk = float(h[a])
    big = key == "half" and big(D[a])
    f = {"half": 0.5 if big else 0.45, "ipo85": 0.15}.get(key)
    nxt = sma(c, 20) * 0.8 if key == "e2020" else np.full(n, pk * f)
    k = np.flatnonzero(l[a + 1:] <= nxt[a:-1])
    k = a + 1 + int(k[0]) if len(k) else None
    if key == "ipo85" and (n - 1 if k is None else k) - a <= 60:
        return None
    if key == "half" and ((h[a:] - c[a:]) / pk * (c[a:] < o[a:])).max() >= 0.4:
        return None
    line = float(nxt[-1] if k is None else nxt[k - 1])
    d = float(c[-1] / line - 1)
    r = {"s": key, "ln": line, "d": round(d, 4), "pk": pk, "a": D[a], "p": float(c[-1])}
    if key == "half":
        r["lv"] = 50 if big else 55
    if k is None:
        if d > WIDE * 4:
            return None
        return {**r, "st": "near" if d <= NEAR else "soon" if d <= SOON else "far"}
    if n - 1 - k > KEEP[key] or not -0.10 <= d <= NEAR:
        return None
    return {**r, "st": "hit", "hit": D[k], "ago": n - 1 - k, "lo": float(l[k:].min())}


def rank(th, met):
    """테마 안 1년 상승률·60일 거래대금 1~3등 → {코드: [[테마, 종목 수, 상승률 등수, 거래대금 등수]]}"""
    out = defaultdict(list)
    for t, cs in th.items():
        cs = [c for c in dict.fromkeys(cs) if c in met]
        if len(cs) < MIN_TH:
            continue
        rk = defaultdict(lambda: [None, None])
        for i in (0, 1):
            for n, c in enumerate(sorted(cs, key=lambda c: -met[c][i])[:3], 1):
                rk[c][i] = n
        for c, r in rk.items():
            out[c].append([t, len(cs), *r])
    for v in out.values():
        v.sort(key=lambda x: (min(q or 9 for q in x[2:]), sum(q or 9 for q in x[2:]), -x[1]))
    return out


def save(mk, rows, nx, last, extra):
    order = {"hit": 0, "near": 1, "soon": 2, "far": 3}
    rows.sort(key=lambda r: (order[r["st"]], abs(r["d"]) if r["st"] == "hit" else r["d"]))
    OUT.mkdir(exist_ok=True)
    made = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M")
    (OUT / f"pick_{mk}.json").write_text(json.dumps({"asof": last, "made": made, "rows": rows, "next": nx, **extra}, ensure_ascii=False, separators=(",", ":")))
    print(last, "고른 종목", len(rows))
    for r in rows + list(nx.values()):
        print(r["s"], r["st"], r["c"], r["n"], f"{r['d'] * 100:.1f}%", round(r["ln"], 2), r.get("hit", ""), r.get("ld", ""))


def collect(items):
    """[(정보, 자리)] → 넣을 줄과 전략마다 가장 가까운 종목(넣을 것이 없을 때 안내용)"""
    rows, nx = [], {}
    for info, r in items:
        r = {**info, **r}
        s = forced(r["c"], r)
        if s:
            if s != r["s"]:
                continue
            r["pin"] = 1
        if r["st"] != "far" or s:
            rows.append(r)
        elif r["s"] not in nx or r["d"] < nx[r["s"]]["d"]:
            nx[r["s"]] = r
    return rows, nx


def kr(main, data):
    import pandas as pd
    import requests

    sys.path.insert(0, str(main))
    from screener import theme_live as TL
    from screener import themes
    from screener.prices import naver_daily

    last = TL.last_closed_day()
    cols = ["Date", "Code", "Name", "Market", "Open", "High", "Low", "Close", "Volume", "Amount", "Changes", "Marcap"]
    d = pd.concat([pd.read_parquet(f, columns=cols) for f in sorted(Path(data).glob("*.parquet"))])
    d["Code"], d["Name"] = d.Code.astype(str), d.Name.astype(str)
    end = d.Date.max()
    now = d[(d.Date == end) & d.Market.isin(["KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"]) & d.Code.str.endswith("0")
            & ~d.Name.str.contains("스팩|기업인수목적|리츠|맥쿼리|인프라|유전$|선박")].set_index("Code")
    q = d[d.Market.isin(["KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"]) & d.Code.str.endswith("0")]
    q = q[q.groupby("Date").Marcap.rank(ascending=False) <= BIG]
    top = {str(k)[:10]: set(v) for k, v in q.groupby("Date").Code}      # 그날의 시가총액 200위 안
    d = d[d.Code.isin(now.index) & (d.Volume > 0) & (d.Open > 0) & (d.Close > 0)].drop_duplicates(["Code", "Date"], keep="last").sort_values(["Code", "Date"])
    f = ((d.Close - d.Changes) / d.groupby("Code").Close.shift(1)).fillna(1.0)
    f = f.where((f - 1).abs() > 0.004, 1.0)
    f = f.where((f > 0.005) & (f < 200), 1.0)
    cf = f.groupby(d.Code).cumprod()
    d["adj"] = cf.groupby(d.Code).transform("last") / cf
    print("과거 자료", end.date(), len(now), "종목, 마감일", last)
    S = requests.Session()

    def recent(c):
        for _ in range(3):
            try:
                t = S.get("https://fchart.stock.naver.com/sise.nhn", params={"symbol": c, "timeframe": "day", "count": 60, "requestType": 0},
                          headers={"User-Agent": "Mozilla/5.0"}, timeout=10).text
                return c, [x.split("|") for x in re.findall(r'data="([^"]+)"', t)]
            except requests.RequestException:
                time.sleep(2)
        return c, []

    with ThreadPoolExecutor(8) as ex:
        rec = dict(ex.map(recent, now.index))
    seen = [f"{v[-1][0][:4]}-{v[-1][0][4:6]}-{v[-1][0][6:8]}" for v in rec.values() if v]
    last = max(t for t in set(seen) if t <= last and seen.count(t) > len(seen) / 4)      # 쉬는 날이면 그 앞의 마지막 거래일
    print("마지막 거래일", last)
    cut, px, met, bad = np.datetime64(end), {}, {}, 0
    for c, g in d.groupby("Code", sort=False):
        v = [x for x in rec.get(c, []) if len(x) > 5 and int(float(x[5])) > 0 and f"{x[0][:4]}-{x[0][4:6]}-{x[0][6:8]}" <= last]
        if not v:
            bad += 1
            continue
        a = g.adj.values
        P = {k: g[q].values.astype(float) * a for k, q in (("o", "Open"), ("h", "High"), ("l", "Low"), ("c", "Close"))}
        P["t"] = [str(x)[:10] for x in g.Date.values.astype("datetime64[D]")]
        N = {f"{x[0][:4]}-{x[0][4:6]}-{x[0][6:8]}": [float(q) for q in x[1:6]] for x in v}
        both = [i for i in range(max(0, len(P["t"]) - 60), len(P["t"])) if P["t"][i] in N and P["c"][i] > 0]
        if not both:                                   # 네이버 최근 봉과 겹치는 날이 없으면 이을 수 없다
            bad += 1
            continue
        m = float(np.median([N[P["t"][i]][3] / P["c"][i] for i in both]))
        new = [t for t in sorted(N) if t > str(cut)[:10] and min(N[t][:4]) > 0]
        for i, k in enumerate("ohlc"):
            P[k] = np.append(P[k] * m, [N[t][i] for t in new])
        P["t"] += new
        P["h"], P["l"] = np.maximum.reduce([P["h"], P["o"], P["c"]]), np.minimum.reduce([P["l"], P["o"], P["c"]])
        if P["t"][-1] != last:                         # 거래정지
            continue
        px[c] = P
        amt = np.append(g.Amount.values.astype(float), [N[t][3] * N[t][4] for t in new])[-60:].mean()
        q = P["c"]
        met[c] = (q[-1] / (q[-253] if len(q) >= 253 else q[0]) - 1, amt)
    cap = {c: float(now.Marcap[c]) * px[c]["c"][-1] / float(px[c]["c"][px[c]["t"].index(str(cut)[:10])] if str(cut)[:10] in px[c]["t"] else px[c]["c"][-1]) for c in px}
    big = set(sorted(cap, key=lambda c: -cap[c])[:BIG])
    th = themes.load_kr()["themes"]
    lead, inth = rank(th, met), defaultdict(list)
    for t, cs in th.items():
        for c in cs:
            inth[c].append(t)
    print("판정할 종목", len(px), "최근 봉 없음", bad, "대형 기준 시총(억)", round(min(cap[c] for c in big) / 1e8))

    def tries(c, P):
        """이 종목에 해당하는 전략마다 (안내 정보, 자리)"""
        if met[c][1] < MIN_AMT:
            return
        info = {"c": c, "n": now.Name[c], "m": "KOSPI" if now.Market[c] == "KOSPI" else "KOSDAQ", "mc": round(cap[c] / 1e8), "amt": round(met[c][1] / 1e8, 1)}
        for k in ("e2020", "half", "ipo85"):
            ld = lead.get(c)
            if k == "e2020" and not ld or k == "ipo85" and P["t"][0] < "2005-06-15":
                continue
            r = judge(P, k, lambda day: c in top.get(day, big))
            if r and not (k == "half" and r["lv"] == 55 and not inth.get(c)):      # 소형은 테마 종목만
                yield {**info, "th": ld[:3] if k == "e2020" else [[t] for t in inth.get(c, [])[:3]]}, r

    # 1차로 거른 뒤, 걸린 종목은 네이버 전체 일봉(수정주가)으로 다시 판정한다. 전략마다 가장 가까운 후보도 넉넉히 본다
    first = [(i["c"], r) for c, P in px.items() for i, r in tries(c, P)]
    cand = {c for c, r in first if r["st"] != "far" or r["d"] <= WIDE or forced(c, r)}
    for k in KEEP:
        cand |= {c for c, r in sorted((x for x in first if x[1]["s"] == k), key=lambda x: x[1]["d"])[:6]}

    def full(c):
        for _ in range(3):
            try:
                q = naver_daily(c, 12000)
                q = q[(q.index <= last) & (q.Volume > 0) & (q.Open > 0)]
                P = {k: q[n].to_numpy(float) for k, n in (("o", "Open"), ("h", "High"), ("l", "Low"), ("c", "Close"))}
                P["h"], P["l"], P["t"] = np.maximum.reduce([P["h"], P["o"], P["c"]]), np.minimum.reduce([P["l"], P["o"], P["c"]]), [i.strftime("%Y-%m-%d") for i in q.index]
                if px[c]["t"][0] < P["t"][0]:          # 네이버보다 앞선 봉은 과거 자료로 잇는다 (옛 고점을 놓치지 않게)
                    n = sum(t < P["t"][0] for t in px[c]["t"])
                    j = {t: i for i, t in enumerate(px[c]["t"])}
                    m = float(np.median([P["c"][i] / px[c]["c"][j[t]] for i, t in enumerate(P["t"][:30]) if t in j] or [1]))
                    P = {k: (px[c][k][:n] + P[k]) if k == "t" else np.append(px[c][k][:n] * m, P[k]) for k in P}
                return c, P
            except Exception as e:  # noqa: BLE001
                print("다시 받기", c, type(e).__name__, e)
                time.sleep(3)
        return c, px[c]

    with ThreadPoolExecutor(6) as ex:
        F = dict(ex.map(full, sorted(cand)))
    rows, nx = collect(x for c, P in F.items() if P["t"][-1] == last for x in tries(c, P))
    save("kr", rows, nx, last, {"uni": len(px), "bigcap": round(min(cap[c] for c in big) / 1e8), "base": str(end.date())})
    (OUT / "codes_kr.txt").write_text("\n".join(sorted({r["c"] for r in rows})) + "\n")


def us(main, data):
    import yfinance as yf

    E = json.loads((Path(main) / "docs/data/entry.json").read_text())["US"]
    fund = json.loads((Path(main) / "data/fundamentals.json").read_text())
    caps = {s: float(v["mktcap"]) for s, v in fund.items() if isinstance(v, dict) and v.get("mktcap") and not s.endswith((".KS", ".KQ"))}
    for r in E["rows"]:
        if r["cap"]:
            caps[r["sym"]] = r["cap"]
    big = set(sorted(caps, key=lambda s: -caps[s])[:BIG])
    now = datetime.now(ZoneInfo("America/New_York"))
    end = (now if (now.hour, now.minute) >= (16, 15) else now - timedelta(days=1)).strftime("%Y-%m-%d")
    R = {r["sym"]: r for r in E["rows"] if any(k in r["ln"] for k in ("e2020", "m50", "m55"))}
    items, last = [], ""
    for s, r in R.items():
        d = None
        for _ in range(4):
            try:
                d = yf.Ticker(s).history(start="1962-01-01", interval="1d", auto_adjust=False, actions=False, raise_errors=True)
                break
            except Exception as e:  # noqa: BLE001
                print("다시 받기", s, type(e).__name__, e)
                time.sleep(5)
        if d is None or not len(d):
            continue
        d = d[(d.Close > 0) & (d.Open > 0)]
        P = {k: d[n].to_numpy(float) for k, n in (("o", "Open"), ("h", "High"), ("l", "Low"), ("c", "Close"))}
        P["t"] = [i.strftime("%Y-%m-%d") for i in d.index]
        n = sum(t <= end for t in P["t"])
        P = {k: v[:n] for k, v in P.items()}
        last = max(last, P["t"][-1])
        ex = "NYSE" if yf_ex(yf, s) == "N" else "NASDAQ"
        info = {"c": s.replace("-", "."), "n": re.sub(r",? (Inc\.?|Corporation|Corp\.?|Company|Common Stock|Ordinary Shares?|Class [A-C]|Incorporated|Ltd\.?|plc).*$", "", r["name"]),
                "k": "US", "x": ex, "m": "IXIC" if ex == "NASDAQ" else "SPX", "mc": round((caps.get(s) or 0) / 1e8), "amt": round(r["amt"] / 1e8, 1)}
        for k in ("e2020", "half"):
            q = judge(P, k, lambda day: s in big)
            if q:
                items.append(({**info, "th": [[t[0], t[1], t[2], t[4]] for t in r["th"][:3]] if k == "e2020" else [[t[0]] for t in r["th"][:3]]}, q, P["t"][-1]))
    rows, nx = collect((i, q) for i, q, t in items if t == last)
    save("us", rows, nx, last, {"uni": E["universe"], "bigcap": round(min(caps[s] for s in big) / 1e8)})
    (OUT / "codes_us.txt").write_text("\n".join(f"{c.replace('.', '-')} {c}" for c in sorted({r["c"] for r in rows})) + "\n")


def yf_ex(yf, s):
    try:
        return "N" if yf.Ticker(s).fast_info["exchange"] in ("NYQ", "ASE", "PCX") else "Q"
    except Exception:  # noqa: BLE001
        return "Q"


if __name__ == "__main__":
    {"kr": kr, "us": us}[sys.argv[1]](Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
