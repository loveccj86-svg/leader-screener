"""시황 일기 지수 갱신 점검 (인터넷 없이): python tests/test_diary_index.py"""
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from screener import diary_index as di  # noqa: E402

KST = ZoneInfo("Asia/Seoul")
bad = 0


def ck(name, ok):
    global bad
    bad += not ok
    print("OK " if ok else "실패", name)


def rows(*days, c=100.0):
    return [(d, c, c + 1, c - 1, c) for d in days]


with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "x" / "index_daily.json"
    eve = datetime(2026, 12, 17, 18, 10, tzinfo=KST)
    ck("첫 실행 성공", di.run(p, lambda s: rows("2026-12-16", "2026-12-17"), eve) == [])
    j = json.loads(p.read_text(encoding="utf-8"))
    ck("지수 4개", list(j) == ["kospi", "kosdaq", "nasdaq", "sp500"])
    ck("국장은 18시에 당일 봉 포함", j["kospi"][-1]["time"] == "2026-12-17")
    ck("미장은 아직 안 열린 날 제외", j["nasdaq"][-1]["time"] == "2026-12-16")
    before = p.read_bytes()

    def boom(s):
        raise RuntimeError("끊김")
    ck("모두 실패하면 파일 그대로", len(di.run(p, boom, eve)) == 4 and p.read_bytes() == before)

    def part(s):
        if s == "^KS11":
            raise RuntimeError("끊김")
        return rows("2026-12-16", c=200.0)
    ck("하나만 실패", di.run(p, part, eve) == ["kospi"])
    j = json.loads(p.read_text(encoding="utf-8"))
    ck("실패한 지수는 예전 값", [r["close"] for r in j["kospi"] if r["time"] > "2026"] == [100, 100])
    ck("받은 날은 새 값, 못 받은 날은 유지", [r["close"] for r in j["kosdaq"] if r["time"] > "2026"] == [200, 100])
    ck("빈 응답은 실패 처리", len(di.run(p, lambda s: [], eve)) == 4)
    mid = di.clean(rows("2026-12-16", "2026-12-17"), "Asia/Seoul", di.INDEXES["kospi"][2], datetime(2026, 12, 17, 10, 0, tzinfo=KST))
    ck("장중에는 오늘 봉 제외", list(mid) == ["2026-12-16"])
    odd = [("2026-12-10", float("nan"), 1, 1, 1), ("2026-12-11", 0, 1, 1, 1), ("2026-12-14", 5, 4, 3, 4)]
    ck("빈 값·0·고저 뒤집힘 제외", di.clean(odd, "Asia/Seoul", di.INDEXES["kospi"][2], eve) == {})
print("전체 통과" if not bad else f"실패 {bad}건")
sys.exit(bool(bad))
