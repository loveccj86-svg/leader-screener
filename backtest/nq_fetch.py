"""CME 나스닥100·S&P 500 E-mini 선물(NQ=F·ES=F 연속), 최근 월물, 두 지수 일봉 수집 (120주 기준선 백테스트용)"""
import time

import pandas as pd
import yfinance as yf

out = []
for tk in ("NQ=F", "NQH27.CME", "NQZ26.CME", "ES=F", "ESH27.CME", "^NDX", "^GSPC"):
    for k in range(3):
        try:
            d = yf.Ticker(tk).history(period="max", interval="1d", auto_adjust=False)
            if len(d):
                break
        except Exception as e:  # 야후가 가끔 막혀 재시도
            print(tk, "재시도", e)
        time.sleep(5)
    else:
        print(tk, "실패")
        continue
    d.index = [str(t.date()) for t in d.index]
    d = d[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
    d.insert(0, "date", d.index)
    d.insert(0, "tk", tk)
    out.append(d)
    print(tk, len(d), d.date.iloc[0], d.date.iloc[-1], d.Close.iloc[-1])
pd.concat(out).to_csv("backtest/results_idx/nq_daily.csv", index=False)
