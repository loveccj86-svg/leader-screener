"""주봉 엔벨 판정 테스트 (네트워크 없음). 실행: python -m tests.test_week_env"""
import numpy as np
import pandas as pd

from screener import week_env as we


def mk(close, end):
    c = np.asarray(close, float)
    return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1e6}, index=pd.bdate_range(end=end, periods=len(c)))


def test_week_done():
    t = lambda s: we.week_done(pd.Timestamp(s))
    assert t("2026-12-18") and not t("2026-12-17")
    assert t("2026-12-30") and not t("2026-12-29")     # 12/31·1/1 휴장 → 12/30(수)이 그 주 마지막
    assert t("2026-12-24")                              # 12/25 금 휴장


def test_us():
    t = lambda s: we.week_done(pd.Timestamp(s), "US")
    assert t("2026-12-18") and not t("2026-12-17") and not t("2026-12-30")
    assert t("2026-12-31") and t("2026-12-24") and not t("2026-11-25")      # 1/1·12/25 휴장, 추수감사절 다음 날은 개장
    df = pd.DataFrame({"symbol": [f"S{i}" for i in range(5)] + ["GOOG"], "name": "x"})
    keep, we.read_json = we.read_json, lambda *a: {**{f"S{i}": {"mktcap": i + 1} for i in range(5)}, "GOOG": {"mktcap": 99}}
    r = we.top_caps_us(3, {"NASDAQ100": (df, ""), "SP500": (df.iloc[:5], "")})
    we.read_json = keep
    assert [x["sym"] for x in r] == ["S4", "S3", "S2"] and r[0]["rank"] == 1 and r[0]["src"] == "NASDAQ100·SP500"


def test_midweek():
    """수요일: 지난주까지 10주 종가로 만든 선을 쓰고, 이번 주 하락은 선에 들어가지 않는다"""
    d = mk([100] * 150 + [100, 95, 93], "2026-12-16")
    r = we.scan(d, d.index[-1])["w1010"]
    assert abs(r["lv"] - 90) < 1e-9 and abs(r["dist"] - (93 / 90 - 1)) < 1e-9 and not r["touch"] and r["below"] == 0
    d.iloc[-2, d.columns.get_loc("Low")] = 89
    assert we.scan(d, d.index[-1])["w1010"]["touch"]


def test_friday_rolls():
    """금요일 장 마감 뒤에는 이번 주까지 넣은 다음 주 선"""
    d = mk([100] * 150 + [100, 95, 93, 92, 90], "2026-12-18")
    r = we.scan(d, d.index[-1])
    assert abs(r["w1010"]["lv"] - 99 * 0.9) < 1e-9 and abs(r["w2020"]["lv"] - 99.5 * 0.8) < 1e-9 and not r["w1010"]["touch"]


def test_below_count():
    d = mk([100] * 100 + [85] * 5 + [80] * 5 + [79] * 3, "2026-12-16")
    r = we.scan(d, d.index[-1])["w1010"]
    assert r["below"] == 3 and r["dist"] < 0, r      # 85(선 90) · 80(선 88.65) · 이번 주


def test_live():
    r = {"close": 93, "ln": {"w1010": {"lv": 90.0, "dist": 0.03, "touch": False, "below": 0}}}
    assert not we.live(r, ("2026-12-16", 1, 1, 80, 80), "2026-12-16") and r["close"] == 93
    assert we.live(r, ("2026-12-17", 93, 94, 89, 91), "2026-12-16")
    x = r["ln"]["w1010"]
    assert x["touch"] and x["below"] == 0 and abs(x["dist"] - 1 / 90) < 1e-9


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
