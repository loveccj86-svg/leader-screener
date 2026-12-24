"""진행 중인 테마 일봉 저장 검사 (네트워크 없음): python tests/test_theme_live.py"""
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from screener import theme_live as tl  # noqa: E402


def bars(end, n=5, c=1000):
    i = pd.bdate_range(end=end, periods=n)
    return pd.DataFrame({"Open": c, "High": c + 50, "Low": c - 50, "Close": c, "Volume": 10}, index=i, dtype=float)


def at(s):
    return datetime.fromisoformat(s).replace(tzinfo=tl.KST)


NO = lambda codes, new, today: {}  # noqa: E731


def setup():
    p = Path(tempfile.mkdtemp())
    (p / "themes.json").write_text(json.dumps({"themes": [{"name": "가", "kind": "정책", "stocks": [["000001", "하나"], ["000002", "둘"]]}]}), encoding="utf-8")
    return p, lambda: json.loads((p / "theme_live.json").read_text(encoding="utf-8"))


def test_today_only_after_close():
    p, rd = setup()
    f = lambda c: bars("2026-12-22")  # noqa: E731
    assert tl.run(p, f, lambda c: 100, NO, at("2026-12-22T15:20")) == []
    assert rd()["asof"] == "2026-12-21"
    tl.run(p, f, lambda c: 100, NO, at("2026-12-22T16:07"))
    assert rd()["asof"] == "2026-12-22"


def test_failure_keeps_old_and_holiday_no_write():
    p, rd = setup()
    tl.run(p, lambda c: bars("2026-12-22"), lambda c: 1000, NO, at("2026-12-22T16:07"))
    a = rd()
    tl.run(p, lambda c: bars("2026-12-22"), lambda c: 1002, NO, at("2026-12-25T16:07"))     # 휴장일 + 주식수 흔들림
    assert rd() == a

    def f(c):
        if c == "000002":
            raise OSError("막힘")
        return bars("2026-12-28", c=1100)
    assert tl.run(p, f, lambda c: 1000, NO, at("2026-12-28T16:07")) == ["000002"]
    b = rd()
    assert b["stocks"]["000002"] == a["stocks"]["000002"] and b["stocks"]["000001"]["t"][-1] == "2026-12-28"


def test_halt_and_ath():
    d = bars("2026-12-22", n=tl.BARS + 3)
    d.iloc[0, 1] = 9999
    d.iloc[-2] = [1000, 1000, 1000, 1000, 0]
    s = tl.pack(d, "2026-12-22")
    assert s["ath"] == 9999 and len(s["t"]) == tl.BARS and d.index[-2].strftime("%Y-%m-%d") not in s["t"]


def test_official_high_low_stays():
    p, rd = setup()
    k = lambda codes, new, today: {("000001", "2026-12-22"): (2040, 1980, 2000, 7_000_000, 10)}  # noqa: E731  원주가 2배 단위
    tl.run(p, lambda c: bars("2026-12-22"), lambda c: 1000, k, at("2026-12-22T22:30"))
    s = rd()["stocks"]
    assert (s["000001"]["h"][-1], s["000001"]["l"][-1]) == (1020, 990) and s["000002"]["h"][-1] == 1050
    tl.run(p, lambda c: bars("2026-12-23", n=6), lambda c: 1000, NO, at("2026-12-23T16:07"))     # 다음 날에도 유지
    s = rd()["stocks"]["000001"]
    assert s["h"][-2:] == [1020, 1050] and s["l"][-2:] == [990, 950]


def test_amount_official_then_kept():
    p, rd = setup()
    big = lambda n, e: bars(e, n=n).assign(Volume=100_000)  # noqa: E731
    tl.run(p, lambda c: big(5, "2026-12-22"), lambda c: 1000, NO, at("2026-12-22T16:07"))
    s = rd()["stocks"]["000001"]
    assert s["a"] == [100] * 5 and len(s["ae"]) == 5                         # 공식 값 전에는 어림값
    k = lambda codes, new, today: {("000001", "2026-12-22"): (1050, 950, 1000, 123_000_000, 100_000)}  # noqa: E731
    tl.run(p, lambda c: big(5, "2026-12-22"), lambda c: 1000, k, at("2026-12-23T06:40"))
    s = rd()["stocks"]["000001"]
    assert s["a"][-1] == 123 and "2026-12-22" not in s["ae"]
    tl.run(p, lambda c: big(6, "2026-12-23"), lambda c: 1000, NO, at("2026-12-23T16:40"))
    s = rd()["stocks"]["000001"]
    assert s["a"][-2:] == [123, 100] and s["ae"][-1] == "2026-12-23" and "2026-12-22" not in s["ae"]


def test_intraday_snapshot_not_official():
    p, rd = setup()
    f = lambda c: bars("2026-12-22").assign(Volume=100_000)  # noqa: E731
    part = lambda codes, new, today: {("000001", "2026-12-22"): (1010, 990, 1000, 60_000_000, 60_000)}  # noqa: E731
    tl.run(p, f, lambda c: 1000, part, at("2026-12-22T16:40"))
    s = rd()["stocks"]["000001"]
    assert (s["h"][-1], s["l"][-1], s["a"][-1], s["ae"][-1]) == (1050, 950, 100, "2026-12-22")
    d = rd()                                                                  # 장중 값이 공식 값으로 저장돼 있던 경우도 바로잡힌다
    d["stocks"]["000001"].update(a=[100] * 4 + [60], ae=[], h=[1050] * 4 + [1010])
    (p / "theme_live.json").write_text(json.dumps(d), encoding="utf-8")
    tl.run(p, f, lambda c: 1000, part, at("2026-12-22T17:00"))
    s = rd()["stocks"]["000001"]
    assert (s["h"][-1], s["a"][-1], s["ae"]) == (1050, 100, ["2026-12-22"])


def test_auto_theme_added():
    p, rd = setup()
    (p / "auto_themes.json").write_text(json.dumps({"themes": [{"name": "새", "since": "2026-12-22", "stocks": [["000003", "셋"], ["000001", "하나"]]}]}), encoding="utf-8")
    tl.run(p, lambda c: bars("2026-12-22"), lambda c: 1000, NO, at("2026-12-22T22:30"))
    d = rd()
    assert set(d["stocks"]) == {"000001", "000002", "000003"} and d["themes"][1]["auto"] == 1 and "auto" not in d["themes"][0]


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
