"""새로 도는 테마 찾기 → docs/backtests/live/auto_themes.json (theme_live.py 가 감시 대상에 합친다)

python -m screener.theme_detect
- 테마 분류: 네이버 테마 (screener/themes.py), 시세: KRX 전 종목 하루치 (공개 저장소, 그날 밤에 올라옴)
- "테마가 돈다" = 아래 조건을 5거래일 연속으로 만족 (2026년 시세로 시험해 정한 값, HANDOFF_backtests.md)
    거래되는 종목(20일 평균 거래대금 10억 이상)이 5개 이상이고,
    그중 60% 이상·5종목 이상이 20거래일 동안 +20% 넘게 오름 (가장 많이 오른 하루를 빼도 +5% 이상 → 하루짜리 급등 제외)
    테마 중간값이 시장 중간값보다 +15%p 이상, 테마 거래대금이 그 전 60일 평균의 1.5배 이상
- 이미 감시 중인 테마와 오른 종목이 절반 이상 겹치면 같은 흐름으로 보고 넣지 않는다
- 조건에서 벗어나도 60거래일은 남겨 둔다 (고점 뒤 눌림을 보려고). 그 뒤 자동으로 뺀다. themes.json 의 테마는 빼지 않는다
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .theme_live import KRX_DAY, KRX_YEAR, KST, LIVE

DAYS, KEEP, TOP = 5, 60, 7                 # 연속 일수, 벗어난 뒤 남겨 두는 일수, 테마마다 싣는 종목 수
RISE, REST, SHARE, MIN_UP = 0.20, 0.05, 0.6, 5
EXCESS, VALUE, MIN_AMT = 0.15, 1.5, 10e8
NOT_THEME = re.compile(r"대표주|주요종목|밸류업|Value-up|SPAC|신규상장|상장 중국기업|지주사|^S7|일자리")   # 테마라기보다 묶음 이름
COLS = ["Date", "Code", "Name", "Close", "Changes", "Amount", "Volume"]


def market(last):
    """최근 약 100거래일 전 종목 시세 (연도별 묶음 + 그 뒤 하루치). 반환: 일별 수익률·거래대금 표, 종목 이름"""
    end = pd.Timestamp(last)
    parts = [pd.read_parquet(KRX_YEAR.format(y), columns=COLS)
             for y in sorted({(end - pd.Timedelta(days=170)).year, end.year}) if _exists(KRX_YEAR.format(y))]
    day = max(pd.to_datetime(p["Date"]).max() for p in parts) + timedelta(days=1)
    while day <= end:
        if day.weekday() < 5:
            try:
                x = pd.read_csv(KRX_DAY.format(day.date()), dtype={"Code": str})
                parts.append(x.assign(Date=day)[COLS])
            except Exception as e:  # noqa: BLE001
                print(f"  KRX {day.date()} 하루치 없음: {type(e).__name__}")
        day += timedelta(days=1)
    return table(pd.concat(parts), end)


def _exists(url):
    import requests

    return requests.head(url, allow_redirects=True, timeout=20).ok


def table(m, end):
    m = m.assign(Date=pd.to_datetime(m["Date"]), Code=m["Code"].astype(str))
    m = m[(m["Date"] > end - pd.Timedelta(days=170)) & (m["Date"] <= end) & m["Code"].str.endswith("0")]
    m = m.drop_duplicates(["Date", "Code"], keep="last")
    amt = m.pivot(index="Date", columns="Code", values="Amount").fillna(0)
    same = (amt == amt.shift(1)).mean(axis=1) > 0.9            # 휴장일 파일은 전날 값이 그대로 들어 있다
    prev = m["Close"] - m["Changes"]
    m = m.assign(r=np.where((m["Volume"] > 0) & (prev > 0), m["Close"] / prev.where(prev > 0) - 1, 0.0))
    m.loc[~m["r"].between(-0.35, 0.35), "r"] = 0.0
    ret = m.pivot(index="Date", columns="Code", values="r")
    names = m.drop_duplicates("Code", keep="last").set_index("Code")["Name"].to_dict()
    return ret[~same], amt[~same], names


def signals(ret, amt, groups):
    """테마마다 날짜별 조건 만족 여부와 그날 오른 종목. 반환 {테마: {"on": Series, "score", "up", "n", "ex", "codes"}}, c20"""
    f = ret.fillna(0)
    c20 = np.expm1(np.log1p(f).rolling(20).sum())
    rest = (1 + c20) / (1 + f.rolling(20).max()) - 1
    a20 = amt.rolling(20).mean()
    base = amt.shift(20).rolling(60).mean()
    live = (a20 >= MIN_AMT) & (ret.notna().rolling(20).sum() >= 15)
    up = live & (c20 >= RISE) & (rest >= REST)
    mid = c20.where(live).median(axis=1)
    out = {}
    for t, codes in groups.items():
        codes = [c for c in dict.fromkeys(codes) if c in ret.columns]
        if len(codes) < MIN_UP or NOT_THEME.search(t):
            continue
        n, u = live[codes].sum(axis=1), up[codes].sum(axis=1)
        ex = c20[codes].where(live[codes]).median(axis=1) - mid
        va = a20[codes].sum(axis=1) / base[codes].sum(axis=1).replace(0, np.nan)
        on = (n >= MIN_UP) & (u >= MIN_UP) & (u / n.clip(lower=1) >= SHARE) & (ex >= EXCESS) & (va >= VALUE)
        out[t] = {"on": on, "u": u, "n": n, "ex": ex, "up": up[codes], "codes": codes}
    return out, c20


def update(auto, manual, groups, ret, amt, names):
    """마지막 날 기준으로 목록을 고친다. auto: 이전 auto_themes.json 내용"""
    sig, c20 = signals(ret, amt, groups)
    days = ret.index
    d, day = days[-1], days[-1].strftime("%Y-%m-%d")
    keep, log = [], list(auto.get("log", []))
    skip = set(manual.get("skip", []))
    for t in auto.get("themes", []):
        s = sig.get(t["name"])
        if s is not None:
            hit = [i.strftime("%Y-%m-%d") for i in s["on"].index[s["on"]]]
            t = {**t, "last": max([t["last"], *hit])}
        t["off"] = int((days > pd.Timestamp(t["last"])).sum())
        if t["off"] >= KEEP or t["name"] in skip:
            log.append([day, "뺌", t["name"]])
            print(f"뺌: {t['name']}")
        else:
            keep.append(t)
    cover = {c for t in manual["themes"] for c, _ in t["stocks"]}
    for t in manual["themes"]:
        for g in t.get("covers", []):
            cover |= set(groups.get(g, []))
    for t in keep:
        cover |= {c for c, _ in t["stocks"]} | set(groups.get(t["name"], []))
    have = {t["name"] for t in keep} | {g for t in manual["themes"] for g in t.get("covers", [])} | skip
    new = [t for t, s in sig.items() if t not in have and len(s["on"]) >= DAYS and s["on"].iloc[-DAYS:].all()]
    for t in sorted(new, key=lambda t: -sig[t]["u"].iloc[-1] * sig[t]["ex"].iloc[-1]):
        s = sig[t]
        m = [c for c in s["codes"] if s["up"].at[d, c]]
        if sum(c in cover for c in m) / len(m) >= 0.5:
            print(f"겹쳐서 넘어감: {t} ({len(m)}종목)")
            continue
        top = sorted(m, key=lambda c: -c20.at[d, c])[:TOP]
        keep.append({"name": t, "kind": "자동 발견", "since": day, "last": day, "off": 0, "up": int(s["u"].iloc[-1]), "n": int(s["n"].iloc[-1]),
                     "ex": round(float(s["ex"].iloc[-1]) * 100), "stocks": [[c, names[c]] for c in top]})
        cover |= set(s["codes"])
        log.append([day, "추가", t])
        print(f"새 테마: {t} — {', '.join(names[c] for c in top)}")
    return {"asof": day, "themes": keep, "log": log[-200:]}


def run(live=LIVE, now=None):
    from . import themes

    path = live / "auto_themes.json"
    auto = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    manual = json.loads((live / "themes.json").read_text(encoding="utf-8"))
    # 오늘 하루치 파일은 장중 값일 때가 있어 어제까지만 본다
    last = ((now or datetime.now(KST)).astimezone(KST).date() - timedelta(days=1)).isoformat()
    if auto.get("asof", "") >= last:
        print("이미 확인한 날")
        return
    ret, amt, names = market(last)
    day = ret.index[-1].strftime("%Y-%m-%d")
    print(f"시세 {len(ret)}거래일 · 마지막 {day}")
    if len(ret) < 81:
        raise ValueError("시세가 81거래일보다 짧음")
    if day <= auto.get("asof", ""):
        print("새 시세가 아직 없음 → 다음 실행에서 다시")
        return
    groups = themes.load_kr().get("themes") or {}
    if not groups:
        raise ValueError("테마 분류를 받지 못함")
    out = update(auto, manual, groups, ret, amt, names)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


if __name__ == "__main__":
    sys.exit(run())
