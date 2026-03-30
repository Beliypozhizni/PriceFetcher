from src.exchanges.configs.abstract import ExchangeConfig, EndpointType


BitmartConfig = ExchangeConfig(
    name="Bitmart",
    base_url="api-cloud.bitmart.com",
    endpoints={
        EndpointType.INFO: "/account/v1/currencies",
        EndpointType.PRICES_SPOT: "/spot/quotation/v3/tickers",
        EndpointType.PRICES_FUTURES: "https://api-cloud-v2.bitmart.com/contract/public/details",
    },
    processors={
        "symbol_processor_spot": lambda s: s.replace("_USDT", ""),
        "symbol_processor_futures": lambda s: s.replace("USDT", ""),
    },
)
