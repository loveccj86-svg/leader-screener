"""행사 전후 관련주 검증용 일봉: 미국 ETF·대표 종목 전 기간, 국내 테마 종목 최근 석 달(당일 장중 포함). evt_kr.txt = 야후 기호 목록"""
from pathlib import Path
import pandas as pd, yfinance as yf
B=Path(__file__).parent; O=B/"results_evt"; O.mkdir(exist_ok=True)
US="SPY QQQ XBI IBB XLV SMH SOXX CIBR HACK ITA XAR BOTZ ROBO LIT ESPO XRT IYZ NVDA AMD AVGO MU TSM ARM AAPL GOOGL MSFT META AMZN TSLA MBLY LLY NVO VKTX MRNA AMGN GILD REGN VRTX ISRG CRWD PANW ZS FTNT S OKTA NET TER ROK SYM SERV RR LMT RTX NOC GD EA TTWO RBLX LULU BABA NOK ERIC ALB QS ^GSPC ^IXIC ^SOX".split()
def grab(tks,**k):
    fr=[]
    for i in range(0,len(tks),80):
        p=tks[i:i+80]; d=yf.download(p,group_by="ticker",threads=4,progress=False,interval="1d",auto_adjust=True,**k)
        for t in p:
            try: y=d[t].dropna(subset=["Close"])[["Open","High","Low","Close","Volume"]].reset_index()
            except KeyError: continue
            if len(y): y.columns=["t","Open","High","Low","Close","Volume"]; y.insert(0,"tk",t); fr.append(y)
    return pd.concat(fr,ignore_index=True)
def run(tks,f,**k):
    a=grab(tks,**k); m=sorted(set(tks)-set(a.tk))
    if m:
        try: a=pd.concat([a,grab(m,**k)],ignore_index=True)
        except ValueError: pass
    a["t"]=pd.to_datetime(a.t).dt.tz_localize(None); a.to_parquet(O/f,index=False); print(f,len(tks),a.tk.nunique(),a.t.max(),sorted(set(tks)-set(a.tk))[:40])
run(US,"us.parquet",start="2009-06-01")
run((B/"evt_kr.txt").read_text().split()+["^KS11","^KQ11"],"kr_tail.parquet",period="3mo")
