from src.exchanges.configs.abstract import ExchangeConfig, EndpointType


GateIOConfig = ExchangeConfig(
    name="GateIO",
    base_url="api.gateio.ws",
    endpoints={
        EndpointType.INFO: "/api/v4/spot/currencies",
        EndpointType.PRICES_SPOT: "/api/v4/spot/tickers",
        EndpointType.PRICES_FUTURES: "/api/v4/futures/usdt/tickers",
    },
    json_keys={
        "info": {
            "list_key": "__root__",
            "coin_name": "currency",
            "chains_key": "chains",
            "chain_name": "name",
            "contract": "addr",
            "deposit_enabled": "deposit_disabled",
            "withdraw_enabled": "withdraw_disabled",
        },
        "prices_spot": {
            "list_key": "__root__",
            "symbol": "currency_pair",
            "last_price": "last",
            "ask_price": "lowest_ask",
            "bid_price": "highest_bid",
        },
        "prices_futures": {
            "list_key": "__root__",
            "symbol": "contract",
            "last_price": "last",
            "ask_price": "lowest_ask",
            "bid_price": "highest_bid",
        },
    },
    processors={
        "symbol_processor_spot": lambda s: s.replace("_USDT", ""),
        "symbol_processor_futures": lambda s: s.replace("_USDT", ""),
        "contract_processor": lambda c: c or "",
        "deposit_enabled_processor": lambda disabled: not bool(disabled),
        "withdraw_enabled_processor": lambda disabled: not bool(disabled),
    },
)
