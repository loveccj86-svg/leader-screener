"""새 테마 찾기 검사 (네트워크 없음): python tests/test_theme_detect.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from screener import theme_detect as td  # noqa: E402

N = 100
DAYS = pd.bdate_range(end="2026-12-22", periods=N)
HOT = [f"0000{i}0" for i in range(1, 7)]
REST = [f"1000{i}0" for i in range(1, 10)] + [f"1001{i}0" for i in range(0, 10)]
GROUPS = {"뜨는 테마": HOT, "겹치는 테마": HOT[:5], "조용한 테마": REST[:6], "가나 대표주": HOT}
MANUAL = {"themes": [{"name": "보안", "stocks": [["900000", "보안주"]], "covers": []}]}


def world(hot):
    """hot: 마지막 30일 동안 HOT 종목의 하루 수익률 (길이 30)"""
    r = pd.DataFrame(0.0, index=DAYS, columns=HOT + REST)
    a = pd.DataFrame(20e8, index=DAYS, columns=HOT + REST)
    r.loc[DAYS[-30:], HOT] = np.repeat(np.array(hot)[:, None], len(HOT), axis=1)
    a.loc[DAYS[-30:], HOT] = 80e8
    return r, a, {c: "n" + c for c in r.columns}


def go(hot, auto=None, manual=MANUAL):
    return td.update(auto or {}, manual, GROUPS, *world(hot))


def test_new_theme_once():
    o = go([0.02] * 30)
    assert [t["name"] for t in o["themes"]] == ["뜨는 테마"], o          # 겹치는 테마·대표주 묶음은 안 들어감
    t = o["themes"][0]
    assert t["since"] == t["last"] == "2026-12-22" and len(t["stocks"]) == 6
    assert [x["name"] for x in go([0.02] * 30, o)["themes"]] == ["뜨는 테마"]


def test_one_day_spike_is_not_theme():
    assert go([0] * 20 + [0.29] + [0] * 9)["themes"] == []


def test_needs_five_days():
    assert go([0] * 20 + [0.03] * 10)["themes"] == []                    # +20% 를 넘은 지 4일
    assert len(go([0] * 19 + [0.03] * 11)["themes"]) == 1


def test_known_stocks_skip():
    m = {"themes": [{"name": "보안", "stocks": [[c, c] for c in HOT[:3]], "covers": []}]}
    assert go([0.02] * 30, manual=m)["themes"] == []
    assert go([0.02] * 30, manual={**MANUAL, "skip": ["뜨는 테마", "겹치는 테마"]})["themes"] == []


def test_cool_then_drop():
    t = {"name": "뜨는 테마", "kind": "자동 발견", "since": "2026-09-01", "last": DAYS[-60].strftime("%Y-%m-%d"), "stocks": [[HOT[0], "x"]]}
    o = go([0] * 30, {"themes": [t]})
    assert o["themes"][0]["off"] == 59
    t["last"] = DAYS[-61].strftime("%Y-%m-%d")
    o = go([0] * 30, {"themes": [t]})
    assert o["themes"] == [] and o["log"][-1][1:] == ["뺌", "뜨는 테마"]


def test_holiday_file_removed():
    m = pd.DataFrame([(d, c, c, 100, 1, 10 + i + (0 if d == "2026-12-25" else int(d[-2:])), 5)
                      for d in ("2026-12-23", "2026-12-24") for i, c in enumerate(HOT)], columns=td.COLS)
    m = pd.concat([m, m[m["Date"] == "2026-12-24"].assign(Date="2026-12-25")])
    assert len(td.table(m, pd.Timestamp("2026-12-25"))[0]) == 2


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
