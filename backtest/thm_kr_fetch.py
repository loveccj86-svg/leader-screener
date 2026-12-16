"""국장 보안 테마 일봉(yfinance, 수정주가) → results_thm/kr_px.csv.gz"""
import json
from pathlib import Path
import pandas as pd
import yfinance as yf
OUT = Path(__file__).parent / "results_thm"; OUT.mkdir(exist_ok=True)
KR = {"053800": "안랩", "263860": "지니언스", "042510": "라온시큐어", "203650": "드림시큐리티", "150900": "파수", "067920": "이글루코퍼레이션",
      "136540": "윈스", "054920": "한컴위드", "192250": "케이사인", "158430": "아톤", "356680": "엑스게이트", "356890": "싸이버원",
      "434480": "모니터랩", "411080": "샌즈랩", "208350": "지란지교시큐리티", "049470": "SGA", "131090": "시큐브", "115500": "케이씨에스",
      "041460": "한국전자인증", "170790": "파이오링크", "053300": "한국정보인증", "050960": "수산아이앤티", "189330": "씨이랩", "042000": "카페24"}
KR.pop("189330"); KR.pop("042000")
fr, meta = [], {}
for code, nm in KR.items():
    for suf in (".KQ", ".KS"):
        T = yf.Ticker(code + suf)
        x = T.history(start="2015-01-01", auto_adjust=True).reset_index()
        if x.empty: continue
        x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d"); x["tk"] = code
        fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
        try: sh = T.get_shares_full(start="2025-01-01"); sh = float(sh.iloc[-1]) if sh is not None and len(sh) else None
        except Exception: sh = None  # noqa: E722
        meta[code] = {"name": nm, "suf": suf, "shares": sh}; print(code, nm, suf, len(x), sh); break
    else:
        print("empty", code, nm)
for b in ("^KQ11", "^KS11"):
    x = yf.Ticker(b).history(start="2015-01-01", auto_adjust=True).reset_index()
    x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d"); x["tk"] = b
    fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
pd.concat(fr).round(2).to_csv(OUT / "kr_px.csv.gz", index=False)
(OUT / "kr_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
