import json,urllib.request as u,pathlib
R={}
def g(x):
    try:
        r=u.urlopen(u.Request(x,headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read().decode();return r[:400]
    except Exception as e:return 'ERR '+str(e)[:150]
for n,x in {'bin_jst':'https://data-api.binance.vision/api/v3/klines?symbol=JSTUSDT&interval=1d&limit=2','bin_vvv':'https://data-api.binance.vision/api/v3/klines?symbol=VVVUSDT&interval=1d&limit=2','bybit':'https://api.bybit.com/v5/market/kline?category=spot&symbol=VVVUSDT&interval=D&limit=2','bytick':'https://api.bytick.com/v5/market/kline?category=spot&symbol=VVVUSDT&interval=D&limit=2','bybitlin':'https://api.bybit.com/v5/market/kline?category=linear&symbol=VVVUSDT&interval=D&limit=2','gate':'https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=VVV_USDT&interval=1d&limit=2','kucoin':'https://api.kucoin.com/api/v1/market/candles?type=1day&symbol=VVV-USDT','coinbase':'https://api.exchange.coinbase.com/products/VVV-USD/candles?granularity=86400','mexc':'https://api.mexc.com/api/v3/klines?symbol=VVVUSDT&interval=1d&limit=2','gecko_vvv':'https://api.coingecko.com/api/v3/coins/venice-token?localization=false&tickers=false&community_data=false&developer_data=false','bybitpub':'https://public.bybit.com/spot/VVVUSDT/'}.items():R[n]=g(x)
p=pathlib.Path(__file__).parent/'results_coin';p.mkdir(exist_ok=True);(p/'probe.json').write_text(json.dumps(R,indent=1))
