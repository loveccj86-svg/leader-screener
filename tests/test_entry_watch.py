"""엔벨로프·반토막 첫 이탈 판정 테스트 (네트워크 없음). 실행: python -m tests.test_entry_watch"""
import numpy as np
import pandas as pd

from screener import entry_watch as ew
from screener import themes


def mk(close, low=None, high=None, opn=None, start="2024-01-01"):
    c = np.asarray(close, float)
    o = c.copy() if opn is None else np.asarray(opn, float)
    h = np.maximum(o, c) if high is None else np.asarray(high, float)
    lo = np.minimum(o, c) if low is None else np.asarray(low, float)
    return pd.DataFrame({"Open": o, "High": h, "Low": lo, "Close": c, "Volume": 1e6}, index=pd.bdate_range(start, periods=len(c)))


UP = list(np.linspace(50, 100, 60))     # 60번째 봉(100)이 역사적 신고가


def slow(d, keep=0.15):
    """scan 을 하루씩 정의대로 다시 계산한 것 (대조용)"""
    o, h, l, c = (d[k].tolist() for k in ("Open", "High", "Low", "Close"))
    n, a, top = len(c), None, h[0]
    for i in range(1, n):
        if h[i] > top:
            top = h[i]
            a = i if i >= 20 else a
    if a is None:
        return {}
    out = {}
    for key in ew.LINES:
        def line(i):                     # i일에 쓰는 선 = i-1일 종가까지의 값
            if key in ew.ENV:
                w, f = ew.ENV[key]
                return sum(c[i - w:i]) / w * f
            return h[a] * ew.HALF[key]
        hit = next((i for i in range(a + 1, n) if l[i] <= line(i)), None)
        if hit is None:
            if c[-1] / line(n) - 1 <= keep:
                out[key] = ("near", None)
            continue
        back = next((i for i in range(hit, n) if c[i] > line(i)), None)
        if back is None or back == n - 1:
            out[key] = ("broke", d.index[hit].strftime("%Y-%m-%d"))
    return out


def test_near_then_break():
    r = ew.scan(mk(UP + [95, 93]))
    x = r["ln"]["e206"]
    assert x["st"] == "near" and abs(x["lv"] - np.mean((UP + [95, 93])[-20:]) * 0.94) < 1e-9, "다음 날 걸 가격 = 오늘 종가까지의 이평"
    d = mk(UP + [95, 93, 80])
    x = ew.scan(d)["ln"]["e206"]
    assert x["st"] == "broke" and x["ago"] == 0 and x["entry"] == 80, "갭하락이면 시가에 체결"


def test_second_break_excluded():
    base = UP + [95, 84, 97, 98, 97]     # 이탈 → 회복
    assert "e206" not in (ew.scan(mk(base)) or {"ln": {}})["ln"]
    assert "e206" not in (ew.scan(mk(base + [84])) or {"ln": {}})["ln"], "두 번째 이탈은 제외"
    assert ew.scan(mk(base + [101, 84]))["ln"]["e206"]["st"] == "broke", "신고가를 다시 쓰면 새로 셈"


def test_recovered_today_only():
    lows = UP + [84]
    c = UP + [97]
    x = ew.scan(mk(c, low=lows, opn=c))["ln"]["e206"]
    assert x["st"] == "broke" and x["rec"], "닿은 날 회복은 그날까지 표시"
    assert "e206" not in (ew.scan(mk(c + [97], low=lows + [97])) or {"ln": {}})["ln"]


def test_not_all_time_high():
    old = [200] * 5 + list(np.linspace(190, 40, 300)) + list(np.linspace(40, 100, 280)) + [80]
    assert ew.scan(mk(old)) is None, "52주 신고가여도 역사적 신고가가 아니면 제외"


def test_half():
    c = UP + list(np.linspace(98, 52, 40))
    x = ew.scan(mk(c))["ln"]["m50"]
    assert x["st"] == "near" and x["lv"] == 50 and abs(x["dist"] - 0.04) < 1e-9
    x = ew.scan(mk(c + [49]))["ln"]
    assert x["m50"]["st"] == "broke" and x["m55"]["st"] == "near"


def test_bear_flag():
    c, o = UP + [55], UP + [98]
    assert abs(ew.scan(mk(c, opn=o))["bear"] - 0.43) < 1e-9
    assert ew.scan(mk(UP + [80], opn=UP + [98]))["bear"] is None


def test_random_against_slow():
    rng = np.random.default_rng(1)
    seen = {"near": 0, "broke": 0}
    for _ in range(400):
        n = int(rng.integers(60, 400))
        c = 100 * np.exp(np.cumsum(rng.normal(0.001, 0.03, n)))
        o = c * np.exp(rng.normal(0, 0.01, n))
        d = mk(c, np.minimum(o, c) * (1 - rng.random(n) * .03), np.maximum(o, c) * (1 + rng.random(n) * .03), o)
        r = ew.scan(d)
        got = {k: (x["st"], x.get("hit")) for k, x in r["ln"].items()} if r else {}
        assert got == slow(d)
        for st, _ in got.values():
            seen[st] += 1
    assert min(seen.values()) > 10, seen


def test_splice_keeps_old_high():
    full = mk([300] * 30 + list(np.linspace(290, 50, 200)) + list(np.linspace(50, 100, 200)))
    new = full.iloc[-150:] / [2, 2, 2, 2, 1]          # 네이버 쪽만 1/2 분할이 반영됨
    s = ew.splice(new, full)
    assert len(s) == len(full) and s["High"].max() == 150 and ew.scan(s) is None


def test_live():
    c = ew.conf({})
    d = mk(UP + [95, 93])
    asof = d.index[-1].strftime("%Y-%m-%d")
    row = {"close": 93, **ew.scan(d)}
    lv = row["ln"]["e206"]["lv"]
    assert ew.live(row, (asof, 90, 90, 1, 90), asof, c) and row["ln"]["e206"]["st"] == "near", "같은 날 값으로는 판정 안 함"
    assert ew.live(row, ("2099-01-01", 92, 92, lv - 1, 92), asof, c)
    assert row["ln"]["e206"]["st"] == "broke" and row["ln"]["e206"]["entry"] == lv and row["ln"]["e206"]["rec"]
    assert not ew.live(row, ("2099-01-01", 92, 101, 90, 100), asof, c), "장중 신고가면 목록에서 뺌"


def test_ranks():
    met = {s: {"ret": r, "cap": k, "amt": a} for s, r, k, a in [("A", 3, 1, 5), ("B", 2, 9, 1), ("C", 1, 8, 2), ("D", 0, 7, 3), ("E", -1, 1, 4)]}
    r = themes.rank_groups({"T": list("ABCDE"), "small": ["A", "B"]}, met, 5)
    assert r["A"] == [["T", 5, 1, None, 1]] and r["B"] == [["T", 5, 2, 1, None]] and r["E"] == [["T", 5, None, None, 2]]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("통과", k)
