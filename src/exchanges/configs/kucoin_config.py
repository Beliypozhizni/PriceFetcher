from src.exchanges.configs.abstract import ExchangeConfig, EndpointType

KuCoinConfig = ExchangeConfig(
    name="KuCoin",
    base_url="api.kucoin.com",
    endpoints={
        EndpointType.INFO: "/api/v3/currencies",
        EndpointType.PRICES_SPOT: "/api/v1/market/allTickers",
        EndpointType.PRICES_FUTURES: "/api/ua/v1/market/ticker?tradeType=FUTURES",
    },
    json_keys={
        "info": {
            "list_key": "data",
            "coin_name": "currency",
            "chains_key": "chains",
            "chain_name": "chainName",
            "contract": "contractAddress",
            "deposit_enabled": "isDepositEnabled",
            "withdraw_enabled": "isWithdrawEnabled",
        },
        "prices_spot": {
            "list_key": "data.ticker",
            "symbol": "symbol",
            "last_price": "last",
            "ask_price": "sell",
            "bid_price": "buy",
            "ts": "time",
        },
        "prices_futures": {
            "list_key": "data.list",
            "symbol": "symbol",
            "last_price": "lastPrice",
            "ask_price": "bestAskPrice",
            "bid_price": "bestBidPrice",
            "ts_fallback_path": "data.ts",
        },
    },
    processors={
        "symbol_processor_spot": lambda s: s.replace("-USDT", ""),
        "symbol_processor_futures": lambda s: s.removesuffix("USDTM"),
        "contract_processor": lambda c: c or "",
    },
)
