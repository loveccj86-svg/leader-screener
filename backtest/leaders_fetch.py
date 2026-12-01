"""스캔된 주도주(조건 통과 184구간) 종목의 상장 이후 전체 일봉 + 지수 저장."""
from pathlib import Path
import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_leaders"
ok = pd.read_csv(OUT / "scan_leaders.csv")
ok = ok[(ok.amt_eok >= 500) & (ok.rel >= 5) & (ok.months >= 6)]
ticks = sorted(set(ok.ticker)) + ["^KS11", "^KQ11"]
frames = []
for t in ticks:
    for a in range(3):
        try:
            d = yf.Ticker(t).history(period="max", auto_adjust=True)
            break
        except Exception as e:  # noqa: BLE001
            print("retry", t, e); d = pd.DataFrame()
    if d.empty:
        print("empty", t); continue
    d.index = d.index.tz_localize(None)
    d = d.reset_index()[["Date", "Open", "High", "Low", "Close", "Volume"]]
    d["ticker"] = t
    frames.append(d)
    print(t, len(d), d.Date.min().date())
pd.concat(frames).to_csv(OUT / "leaders_px.csv.gz", index=False)
ok.to_csv(OUT / "leaders_set.csv", index=False, encoding="utf-8-sig")
