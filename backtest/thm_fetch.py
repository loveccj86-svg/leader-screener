"""지수 약세 속 강한 테마(2010~) — 테마 구성군·섹터 ETF·지수 일봉(수정주가) → results_thm/"""
import json
from pathlib import Path
import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_thm"; OUT.mkdir(exist_ok=True)
# 테마: (대표 ETF, 구성 종목) — 현재 상장 종목 기준(생존편향)
THEMES = {
    "사이버보안": ("HACK", "PANW FTNT CHKP CRWD ZS OKTA NET QLYS TENB RPD VRNS S CYBR FFIV AKAM NTCT VRSN CVLT"),
    "반도체": ("SOXX", "NVDA AMD AVGO TXN QCOM INTC MU AMAT LRCX KLAC ADI MCHP NXPI ON MPWR TER MRVL SWKS QRVO TSM ASML"),
    "소프트웨어": ("IGV", "MSFT ORCL CRM ADBE NOW INTU WDAY ADSK CDNS SNPS TEAM HUBS DDOG TYL PTC MANH FICO ANSS"),
    "인터넷·플랫폼": ("FDN", "AMZN GOOGL META NFLX BKNG EBAY EXPE ETSY PINS SNAP UBER ABNB SHOP MELI"),
    "하드웨어·네트워크": ("XLK", "AAPL CSCO ANET HPQ HPE DELL NTAP STX WDC JNPR CIEN GLW APH TEL"),
    "바이오": ("IBB", "AMGN GILD BIIB REGN VRTX INCY ALNY BMRN EXEL NBIX UTHR SRPT IONS HALO"),
    "대형제약": ("PPH", "JNJ PFE MRK LLY ABBV BMY AZN NVS NVO GSK SNY"),
    "의료기기": ("IHI", "ISRG SYK BSX MDT ABT EW DXCM BDX ZBH RMD IDXX TFX STE"),
    "헬스케어서비스": ("IHF", "UNH CVS CI ELV HUM CNC MOH HCA UHS DVA"),
    "유틸리티": ("XLU", "NEE DUK SO D AEP EXC SRE XEL ED PEG WEC ES AEE DTE ETR"),
    "필수소비재": ("XLP", "PG KO PEP WMT COST MO PM CL KMB GIS MDLZ HSY KHC SYY CHD CLX"),
    "리츠": ("VNQ", "PLD AMT CCI EQIX PSA SPG O WELL AVB EQR DLR VTR ESS MAA"),
    "에너지": ("XLE", "XOM CVX COP EOG SLB OXY PSX MPC VLO HAL DVN HES APA FANG"),
    "금·금광": ("GDX", "NEM GOLD AEM KGC AU WPM FNV RGLD AGI HMY"),
    "은행": ("KBE", "JPM BAC WFC C USB PNC TFC MTB FITB KEY RF HBAN"),
    "증권·거래소": ("IAI", "GS MS SCHW ICE CME NDAQ CBOE RJF IBKR LPLA"),
    "보험": ("KIE", "BRK-B CB PGR TRV ALL AIG MET PRU AFL HIG MMC AON AJG"),
    "결제·핀테크": ("IPAY", "V MA PYPL AXP FIS GPN COF SYF DFS"),
    "방산·항공우주": ("ITA", "LMT NOC RTX GD LHX HII TDG HEI TXT BA"),
    "주택건설": ("ITB", "DHI LEN PHM NVR TOL KBH MTH TMHC HD LOW"),
    "산업기계·전력기기": ("XLI", "CAT DE ETN EMR PH ROK ITW CMI PCAR GE HON URI PWR"),
    "운송·항공": ("IYT", "UNP CSX NSC UPS FDX ODFL JBHT DAL UAL LUV AAL CHRW"),
    "소재·화학": ("XLB", "LIN APD SHW ECL DD DOW PPG NUE FCX STLD CF MOS ALB"),
    "소비재·리테일": ("XRT", "TJX ROST TGT DG DLTR BBY ULTA LULU NKE SBUX MCD CMG ORLY AZO"),
    "통신·미디어": ("XLC", "T VZ TMUS CMCSA CHTR DIS WBD TTWO EA"),
    "태양광·클린에너지": ("TAN", "FSLR ENPH SEDG RUN NEE BEP CWEN ORA"),
    "원전·우라늄·전력": ("URA", "CCJ UEC DNN NXE CEG VST NRG LEU BWXT"),
}
ETFS = "XLK XLV XLU XLP XLE XLF XLI XLB XLY XLRE XLC SOXX SMH IGV HACK CIBR IBB XBI IHI IHF PPH ITA ITB XHB KBE KRE IAI KIE IPAY GDX GLD URA TAN ICLN IYT XRT FDN XOP SLX XME VNQ MTUM USMV SPLV".split()
BENCH = ["^NDX", "^GSPC", "QQQ", "SPY", "^VIX"]


def main():
    tk = {}
    for th, (e, s) in THEMES.items():
        for t in s.split():
            tk.setdefault(t, th)
    allt = list(dict.fromkeys(list(tk) + ETFS + BENCH))
    fr, meta = [], {}
    for t in allt:
        try:
            T = yf.Ticker(t)
            x = T.history(start="2008-06-01", auto_adjust=True).reset_index()
            if x.empty:
                print("empty", t); continue
            x["date"] = pd.to_datetime(x["Date"]).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
            x["tk"] = t
            fr.append(x[["tk", "date", "Open", "High", "Low", "Close", "Volume"]])
            md = T.history_metadata or {}
            meta[t] = {"ex": md.get("fullExchangeName") or md.get("exchangeName"), "exc": md.get("exchangeName"),
                       "name": md.get("longName") or md.get("shortName"), "theme": tk.get(t)}
            print(t, len(x), x.date.min(), x.date.max())
        except Exception as e:  # noqa: BLE001
            print("fail", t, e)
    pd.concat(fr).round(4).to_csv(OUT / "px.csv.gz", index=False)
    (OUT / "meta.json").write_text(json.dumps({"themes": {k: {"etf": v[0], "tk": v[1].split()} for k, v in THEMES.items()},
                                               "tickers": meta}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
