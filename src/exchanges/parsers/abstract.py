from abc import ABC
from collections.abc import Callable
from typing import Any

from quotes import now_ms

from src.schemas import CoinInfo
from src.schemas import CoinPrices
from src.utils import logger


class BaseParser(ABC):
    def __init__(self, config: "ExchangeConfig"):
        self.config = config
        self._json_keys = config.json_keys

    def _get_nested_value(self, data: dict[str, Any], key_path: str | None) -> Any:
        if not key_path:
            return None

        keys = key_path.split(".")
        current: Any = data
        for key in keys:
            if isinstance(current, dict):
                current = current.get(key)
            else:
                return None
        return current

    def _get_processor(
        self, name: str, default: Callable[[Any], Any]
    ) -> Callable[[Any], Any]:
        return self.config.processors.get(name, default)

    def parse_info(self, data: dict[str, Any]) -> dict[str, list[CoinInfo]]:
        keys = self._json_keys.get("info", {})
        result: dict[str, list[CoinInfo]] = {}
        invalid_count = 0
        contract_processor = self._get_processor(
            "contract_processor",
            lambda value: value or "",
        )

        currencies = self._get_nested_value(data, keys.get("list_key"))
        if not isinstance(currencies, list):
            logger.error("%s: Expected list, got %s", self.config.name, type(currencies).__name__)
            return {}

        for currency in currencies:
            if not isinstance(currency, dict):
                invalid_count += 1
                continue

            name = currency.get(keys.get("coin_name"))
            chains = currency.get(keys.get("chains_key"))

            if not name or not chains or not isinstance(chains, list):
                invalid_count += 1
                continue

            valid_chains = []
            for chain_info in chains:
                if not isinstance(chain_info, dict):
                    continue

                chain = chain_info.get(keys.get("chain_name"))
                contract = contract_processor(chain_info.get(keys.get("contract"))) or "native"
                is_deposit = chain_info.get(keys.get("deposit_enabled"))
                is_withdraw = chain_info.get(keys.get("withdraw_enabled"))

                if not chain or is_deposit is None or is_withdraw is None:
                    continue

                valid_chains.append(
                    CoinInfo(
                        name=name,
                        chain=chain,
                        contract=contract,
                        is_deposit_enabled=is_deposit,
                        is_withdraw_enabled=is_withdraw,
                    )
                )

            if valid_chains:
                result[name] = valid_chains

        if invalid_count:
            logger.info("%s: Skipped %d invalid currencies", self.config.name, invalid_count)

        return result

    def parse_prices(self, data: dict[str, Any]) -> dict[str, CoinPrices]:
        keys = self._json_keys.get("prices", {})
        result: dict[str, CoinPrices] = {}
        skipped_count = 0
        symbol_processor = self._get_processor("symbol_processor", lambda value: value)

        tickers = self._get_nested_value(data, keys.get("list_key"))
        if not isinstance(tickers, list):
            logger.error("%s: Expected list, got %s", self.config.name, type(tickers).__name__)
            return {}

        for ticker in tickers:
            if not isinstance(ticker, dict):
                skipped_count += 1
                continue

            symbol = ticker.get(keys.get("symbol"), "")

            if "USDT" not in symbol:
                skipped_count += 1
                continue

            name = symbol_processor(symbol)

            last_str: str = ticker.get(keys.get("last_price"))
            ask_str: str = ticker.get(keys.get("ask_price"))
            bid_str: str = ticker.get(keys.get("bid_price"))
            ts_str: str = ticker.get(keys.get("ts")) or now_ms()

            if not last_str or not ask_str or not bid_str:
                skipped_count += 1
                continue

            try:
                last_price = float(last_str)
                ask_price = float(ask_str)
                bid_price = float(bid_str)
                ts = int(ts_str)

                if ask_price <= 0 or bid_price <= 0:
                    skipped_count += 1
                    continue

                result[name] = CoinPrices(
                    last=last_price, ask=ask_price, bid=bid_price, ts=ts
                )

            except (TypeError, ValueError):
                skipped_count += 1
                continue

        logger.info(
            "%s: Loaded %d prices, skipped %d tickers",
            self.config.name,
            len(result),
            skipped_count,
        )
        return result
