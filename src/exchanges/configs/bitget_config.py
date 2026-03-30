from src.exchanges.configs.abstract import ExchangeConfig, EndpointType

BitgetConfig = ExchangeConfig(
    name="Bitget",
    base_url="api.bitget.com",
    endpoints={
        EndpointType.INFO: "/api/v2/spot/public/coins",
        EndpointType.PRICES_SPOT: "/api/v2/spot/market/tickers",
        EndpointType.PRICES_FUTURES: "/api/v2/mix/market/tickers?productType=USDT-FUTURES",
    },
    json_keys={
        "info": {
            "list_key": "data",
            "coin_name": "coin",
            "chains_key": "chains",
            "chain_name": "chain",
            "contract": "contractAddress",
            "deposit_enabled": "rechargeable",
            "withdraw_enabled": "withdrawable",
        },
        "prices_spot": {
            "list_key": "data",
            "symbol": "symbol",
            "last_price": "lastPr",
            "ask_price": "askPr",
            "bid_price": "bidPr",
            "ts": "ts",
        },
        "prices_futures": {
            "list_key": "data",
            "symbol": "symbol",
            "last_price": "lastPr",
            "ask_price": "askPr",
            "bid_price": "bidPr",
            "ts": "ts",
        },
    },
    processors={
        "symbol_processor_spot": lambda s: s.replace("USDT", ""),
        "symbol_processor_futures": lambda s: s.replace("USDT", ""),
        "contract_processor": lambda c: c or "",
    },
)
