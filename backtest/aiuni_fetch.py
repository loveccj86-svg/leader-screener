"""미국 AI 연관 종목 유니버스 일봉(2년, 수정주가) + 기본 정보 → results_aiuni/"""
import json
from pathlib import Path
import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_aiuni"; OUT.mkdir(exist_ok=True)
THEMES = {
    "AI칩·반도체": "NVDA AMD AVGO MRVL ARM QCOM INTC TSM ASML AMAT LRCX KLAC SMCI MPWR ADI TXN NXPI MCHP ON",
    "메모리·스토리지": "MU WDC STX SNDK PSTG NTAP",
    "전력·원전·전력기기": "VST CEG TLN NRG OKLO SMR NNE CCJ LEU GEV ETN PWR BE HUBB",
    "냉각·광통신·네트워크": "VRT MOD NVT ANET CSCO CIEN COHR LITE AAOI CRDO ALAB FN CLS GLW HPE DELL",
    "보안·PQC": "CRWD PANW ZS FTNT NET OKTA S CYBR RMBS LSCC FFIV QLYS TENB CHKP RPD VRNS",
    "피지컬AI·로봇·자율주행": "TSLA ISRG TER ROK SYM SERV RR ZBRA CGNX MBLY AUR PONY ABBNY HON DE",
    "엣지·온디바이스": "SYNA CEVA SITM AAPL",
    "AI소프트웨어·에이전트": "PLTR MSFT NOW CRM SNOW DDOG MDB ORCL ADBE APP SOUN AI PATH TEAM INTU WDAY HUBS IBM",
    "양자컴퓨팅": "IONQ RGTI QBTS QUBT ARQQ",
    "클라우드·데이터센터": "GOOGL AMZN META CRWV NBIS EQIX DLR IREN CIFR APLD WULF CORZ",
}
BENCH = ["^NDX", "^GSPC", "^SOX", "QQQ", "SPY"]


def main():
    tk = {}
    for th, s in THEMES.items():
        for t in s.split():
            tk.setdefault(t, th)
    allt = list(tk) + BENCH
    fr, info = [], {}
    for t in allt:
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
        if t in tk:
            try:
                i = yf.Ticker(t).info
                info[t] = {"theme": tk[t], "name": i.get("shortName") or i.get("longName"),
                           "sector": i.get("sector"), "industry": i.get("industry"),
                           "cap": i.get("marketCap"), "summary": (i.get("longBusinessSummary") or "")[:700]}
            except Exception as e:  # noqa: BLE001
                info[t] = {"theme": tk[t]}; print("info fail", t, e)
    pd.concat(fr).round(4).to_csv(OUT / "px.csv.gz", index=False)
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
