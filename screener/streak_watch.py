"""평균 순위 상위 N 종목의 3·4일 연속하락 감시.

- 순위 히스토리(data/history)에서 날짜별로, 그 날까지 최근 WINDOW 스크리닝의 평균 순위 상위 N을 고른다
  (그날 순위에 없던 날은 MISSING_RANK 로 계산 → 꾸준히 상위인 종목이 뽑힘). 미래 정보는 쓰지 않는다.
- 그 날 종가가 3일 연속 하락(종가 < 전일 종가)한 종목을 신호로 기록하고, 이후 가격으로 결과를 채운다.
- 결과 규칙
    원규칙  : MA20 위 → 3일째 1차, 4일째 하락 시 2차 / MA20 아래 → 4일째 하락 시 1차만.
              하락이 끊기는 날 종가 청산(마지막 매수 다음날도 하락이면 그다음 날 종가), 평단 +6% 지정가 익절
    개선안  : MA20 무관 3일째 1차, 4일째 하락 시 2차, 평단 +8% 익절, 가격 손절 없음,
              하락이 끊기는 날 종가 또는 1차 매수 후 2일째 종가 청산
- 출력: docs/data/streak.json
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

WINDOW = 20          # 평균 순위 계산에 쓰는 최근 스크리닝 횟수
TOP_N = 10
MISSING_RANK = 101   # 그날 상위 100에 없으면 101위로 계산
COST = 0.0023        # 국장 왕복 수수료+세금 근사 (미장은 0.001)
FNAME = re.compile(r"^(\d{4}-\d{2}-\d{2})_([A-Z]+)\.json$")
ALWAYS = [{"symbol": "000660.KS", "name": "SK하이닉스"}, {"symbol": "005930.KS", "name": "삼성전자"}]
ALWAYS_DAYS = 120   # 고정 감시 종목은 최근 120거래일 신호를 기록
INDEX_BENCH = {"KOSPI200": "^KS11", "KOSDAQ150": "^KQ11", "NASDAQ100": "^IXIC", "SP500": "^GSPC"}


# ------------------------------------------------------------------ 순위
def rank_table(hist_dir: Path) -> dict:
    """{index: DataFrame(index=날짜, columns=symbol, values=rank)} 와 이름표"""
    rows, names = {}, {}
    for p in sorted(hist_dir.glob("*.json")):
        m = FNAME.match(p.name)
        if not m:
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for idx, lst in (doc.get("top") or {}).items():
            for s in lst:
                rows.setdefault(idx, {}).setdefault(m.group(1), {})[s["symbol"]] = s.get("rank")
                names[s["symbol"]] = s.get("name") or s["symbol"]
    out = {}
    for idx, by_day in rows.items():
        df = pd.DataFrame.from_dict(by_day, orient="index").sort_index()
        out[idx] = df
    return out, names


def top_by_avg(df: pd.DataFrame, upto: int, window=WINDOW, n=TOP_N):
    """df 의 upto 번째 행(포함)까지 최근 window 행으로 평균 순위 상위 n"""
    part = df.iloc[max(0, upto - window + 1): upto + 1]
    avg = part.fillna(MISSING_RANK).mean()
    seen = part.notna().sum()
    avg = avg[seen > 0].sort_values()
    return [(sym, float(avg[sym]), int(seen[sym])) for sym in avg.index[:n]]


# ------------------------------------------------------------------ 매매 결과
def _down(c, k):
    return c[k] < c[k - 1]


def simulate(o, h, c, d3, above, rule):
    """d3: 3일째 인덱스. 반환 dict(status, ret, buys, exit_i) 또는 None(매수 없음)"""
    n = len(c)
    tp = 0.06 if rule == "orig" else 0.08
    if rule == "orig" and not above:
        if d3 + 1 >= n:
            return {"status": "대기", "buys": 0}
        if not _down(c, d3 + 1):
            return None
        buys = [d3 + 1]
        can_add = False
    else:
        buys = [d3]
        can_add = True
    k = buys[-1] + 1
    while True:
        if k >= n:
            return {"status": "보유중", "buys": len(buys), "avg": float(np.mean([c[b] for b in buys]))}
        avg = float(np.mean([c[b] for b in buys]))
        tgt = avg * (1 + tp)
        if h[k] >= tgt:
            return {"status": "익절", "ret": tgt / avg - 1, "buys": len(buys), "exit_i": k}
        if can_add and len(buys) == 1 and k == d3 + 1 and _down(c, k):
            buys.append(k)
            k += 1
            continue
        if rule == "new":
            if not _down(c, k) or k - buys[0] >= 2:
                return {"status": "청산", "ret": c[k] / avg - 1, "buys": len(buys), "exit_i": k}
        else:
            last = buys[-1]
            if k == last + 1 and _down(c, k):
                k += 1
                continue
            return {"status": "청산", "ret": c[k] / avg - 1, "buys": len(buys), "exit_i": k}
        k += 1


def streak_len(c, i):
    s = 0
    while i - s >= 1 and c[i - s] < c[i - s - 1]:
        s += 1
    return s


def _weak(o_, h_, l_, c, i):
    return bool(c[i] / o_[i] - 1 <= -0.05 and (h_[i] - l_[i]) > 0 and (c[i] - l_[i]) / (h_[i] - l_[i]) <= 0.2)


def _rs20(d, bench, s0):
    if bench is None or s0 - 20 < 0:
        return None
    c = d["Close"].to_numpy(float)
    b = bench["Close"].reindex(d.index).ffill().to_numpy(float)
    v = (c[s0] / c[s0 - 20] - 1) - (b[s0] / b[s0 - 20] - 1)
    return None if np.isnan(v) else round(float(v), 4)


def now_row(sym, name, d, bench):
    """현재 상태 한 줄 (가격 없으면 이름만)"""
    row = {"symbol": sym, "name": name}
    if d is None or len(d) <= 25:
        return row
    c = d["Close"].to_numpy(float)
    o_, h_, l_ = (d[k].to_numpy(float) for k in ("Open", "High", "Low"))
    i = len(c) - 1
    ma20 = c[-20:].mean()
    k = streak_len(c, i)
    row.update(asof=d.index[-1].strftime("%Y-%m-%d"), close=round(float(c[i]), 2),
               chg=round(float(c[i] / c[i - 1] - 1), 4), streak=k,
               above_ma20=bool(c[i] > ma20), ma20_gap=round(float(c[i] / ma20 - 1), 4),
               weak_candle=_weak(o_, h_, l_, c, i), rs20=_rs20(d, bench, i - k))
    return row


def make_signal(idx, day, sym, name, avg_rank, d, d3, bench, cost):
    c = d["Close"].to_numpy(float)
    o_, h_, l_ = (d[k].to_numpy(float) for k in ("Open", "High", "Low"))
    ma20 = c[d3 - 19: d3 + 1].mean()
    above = bool(c[d3] > ma20)
    sig = {"index": idx, "date": day, "symbol": sym, "name": name, "avg_rank": avg_rank,
           "close": round(float(c[d3]), 2), "above_ma20": above,
           "drop3": round(float(c[d3] / c[d3 - 3] - 1), 4), "weak_candle": _weak(o_, h_, l_, c, d3),
           "rs20": _rs20(d, bench, d3 - 3)}
    if d3 + 1 < len(c):
        sig["d4_high"] = round(float(h_[d3 + 1] / c[d3] - 1), 4)
        sig["d4_close"] = round(float(c[d3 + 1] / c[d3] - 1), 4)
        sig["d4_down"] = bool(c[d3 + 1] < c[d3])
    for rule in ("orig", "new"):
        r = simulate(o_, h_, c, d3, above, rule)
        if r is None:
            sig[rule] = {"status": "매수없음"}
            continue
        if "ret" in r:
            r["ret"] = round(r["ret"] - cost, 4)
            r["exit"] = d.index[r.pop("exit_i")].strftime("%Y-%m-%d")
        sig[rule] = r
    return sig


# ------------------------------------------------------------------ 메인
def build(hist_dir: Path, out_path: Path, download=None, window=WINDOW, top_n=TOP_N, always=None) -> dict:
    if download is None:
        from .prices import download  # noqa: PLC0415
    tables, names = rank_table(hist_dir)
    if not tables:
        return {"skipped": "히스토리 없음"}
    syms, benches = set(), set()
    for idx, df in tables.items():
        for i in range(len(df)):
            syms.update(s for s, _, _ in top_by_avg(df, i, window, top_n))
        if idx in INDEX_BENCH:
            benches.add(INDEX_BENCH[idx])
    always = ALWAYS if always is None else always
    syms.update(a["symbol"] for a in always)
    benches.add("^KS11")
    px = download(sorted(syms | benches), period="1y")

    out = {"generated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
           "window": window, "top_n": top_n, "indexes": {}, "signals": []}
    for idx, df in tables.items():
        bench = px.get(INDEX_BENCH.get(idx, ""))
        cost = COST if idx in ("KOSPI200", "KOSDAQ150") else 0.001
        # 현재 상위 N
        cur = []
        for sym, avg, seen in top_by_avg(df, len(df) - 1, window, top_n):
            row = now_row(sym, names.get(sym, sym), px.get(sym), bench)
            row.update(avg_rank=round(avg, 1), days=seen,
                       rank_now=None if pd.isna(df[sym].iloc[-1]) else int(df[sym].iloc[-1]))
            cur.append(row)
        out["indexes"][idx] = {"dates": [df.index[0], df.index[-1]], "top": cur}

        # 날짜별 신호 (그 날의 상위 N 기준)
        for i, day in enumerate(df.index):
            for sym, avg, seen in top_by_avg(df, i, window, top_n):
                d = px.get(sym)
                if d is None:
                    continue
                pos = np.where(d.index == pd.Timestamp(day))[0]
                if not len(pos):
                    continue
                d3 = int(pos[0])
                c = d["Close"].to_numpy(float)
                if d3 < 25 or streak_len(c, d3) != 3:
                    continue
                sig = make_signal(idx, day, sym, names.get(sym, sym), round(avg, 1), d, d3, bench, cost)
                out["signals"].append(sig)

    # 고정 감시 종목 (지수 순위와 무관하게 항상 표시)
    kbench = px.get("^KS11")
    out["always"] = []
    for a in always:
        sym, d = a["symbol"], px.get(a["symbol"])
        name = a.get("name") or names.get(sym, sym)
        out["always"].append(now_row(sym, name, d, kbench))
        if d is None or len(d) < 30:
            continue
        c = d["Close"].to_numpy(float)
        for d3 in range(max(25, len(c) - ALWAYS_DAYS), len(c)):
            if streak_len(c, d3) == 3:
                out["signals"].append(make_signal("고정 감시", d.index[d3].strftime("%Y-%m-%d"), sym, name,
                                                  None, d, d3, kbench, COST))
    out["signals"].sort(key=lambda s: (s["date"], s["index"]), reverse=True)
    for k, key, keep in [(k, f"summary_{k}", False) for k in ("orig", "new")] + \
                         [(k, f"summary_always_{k}", True) for k in ("orig", "new")]:
        done = [s[k] for s in out["signals"] if "ret" in s.get(k, {}) and (s["index"] == "고정 감시") == keep]
        pnl = [r["ret"] * r["buys"] for r in done]
        g, l = sum(x for x in pnl if x > 0), -sum(x for x in pnl if x < 0)
        out[key] = {"n": len(done), "win": round(float(sum(r["ret"] > 0 for r in done) / len(done)), 3) if done else None,
                               "avg": round(float(np.mean([r["ret"] for r in done])), 4) if done else None,
                               "pf": round(float(g / l), 2) if l else None}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8")
    return {"signals": len(out["signals"]), "indexes": list(out["indexes"]),
            "summary_new": out["summary_new"]}


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    print(build(base / "data" / "history", base / "docs" / "data" / "streak.json"))
