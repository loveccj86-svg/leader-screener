"""엔벨로프 반등 종목 백테스트용: 주도주 스크리너에 나온 종목(docs/data/charts_KR/US.json) 일봉(최대, 수정주가) → results_env/px_KR.csv.gz, px_US.csv.gz"""
import json
from pathlib import Path
import pandas as pd
import yfinance as yf

B = Path(__file__).parent
R = B.parent
OUT = B / "results_env"; OUT.mkdir(exist_ok=True)
EXTRA = {"US": ["LLY", "^GSPC", "^IXIC"], "KR": ["^KS11", "^KQ11"]}


def main():
    for m in ["KR", "US"]:
        tks = sorted(json.loads((R / f"docs/data/charts_{m}.json").read_text())["charts"].keys())
        fr = []
        for t in tks + [x for x in EXTRA[m] if x not in tks]:
            try:
                x = yf.Ticker(t).history(period="max", auto_adjust=True).reset_index()
                if x.empty:
                    print("empty", t); continue
                x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
                x = x[x.date >= "2004-01-01"]
                x["tk"] = t
                fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
                print(m, t, len(x), x.date.min(), x.date.max())
            except Exception as e:  # noqa: BLE001
                print("fail", t, e)
        pd.concat(fr).round(4).to_csv(OUT / f"px_{m}.csv.gz", index=False)


if __name__ == "__main__":
    main()
