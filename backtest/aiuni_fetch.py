"""주간 상대강도 유니버스(aiuni_universe.json) 일봉(2년, 수정주가) + 기본 정보 → results_aiuni/"""
import json
from pathlib import Path
import pandas as pd
import yfinance as yf

B = Path(__file__).parent
OUT = B / "results_aiuni"; OUT.mkdir(exist_ok=True)
BENCH = ["^NDX", "^GSPC", "^SOX", "QQQ", "SPY"]


def main():
    uni = json.loads((B / "aiuni_universe.json").read_text())
    fr, info = [], {}
    for t in list(uni) + BENCH:
        try:
            x = yf.Ticker(t).history(period="2y", auto_adjust=True).reset_index()
            if x.empty:
                print("empty", t); continue
            x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
            x["tk"] = t
            fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
            print(t, len(x), x.date.max())
        except Exception as e:  # noqa: BLE001
            print("fail", t, e)
        if t in uni:
            try:
                i = yf.Ticker(t).info
                info[t] = {"name": i.get("shortName") or i.get("longName"), "industry": i.get("industry"),
                           "cap": i.get("marketCap"), "summary": (i.get("longBusinessSummary") or "")[:500]}
            except Exception as e:  # noqa: BLE001
                info[t] = {}; print("info fail", t, e)
    pd.concat(fr).round(4).to_csv(OUT / "px.csv.gz", index=False)
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
