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

    def _get_nested_value(self, data: Any, key_path: str | None) -> Any:
        if key_path in {"__root__", "$"}:
            return data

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

    def _get_price_keys(self, market: str) -> dict[str, str]:
        if market == "spot":
            return self._json_keys.get("prices_spot") or self._json_keys.get(
                "prices", {}
            )
        return self._json_keys.get(f"prices_{market}", {})

    def _get_symbol_processor(self, market: str) -> Callable[[Any], Any]:
        if market == "spot":
            return self._get_processor(
                "symbol_processor_spot",
                self._get_processor("symbol_processor", lambda value: value),
            )
        return self._get_processor(f"symbol_processor_{market}", lambda value: value)

    @staticmethod
    def _normalize_timestamp(value: str | int | float) -> int:
        ts = int(float(value))
        if ts >= 10**18:
            return ts // 1_000_000
        if ts >= 10**15:
            return ts // 1_000
        if ts < 10**11:
            return ts * 1_000
        return ts

    @staticmethod
    def _to_bool(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "y"}:
                return True
            if normalized in {"false", "0", "no", "n"}:
                return False
        return bool(value)

    def parse_info(self, data: Any) -> dict[str, list[CoinInfo]]:
        keys = self._json_keys.get("info", {})
        result: dict[str, list[CoinInfo]] = {}
        invalid_count = 0
        contract_processor = self._get_processor(
            "contract_processor",
            lambda value: value or "",
        )
        deposit_enabled_processor = self._get_processor(
            "deposit_enabled_processor",
            self._to_bool,
        )
        withdraw_enabled_processor = self._get_processor(
            "withdraw_enabled_processor",
            self._to_bool,
        )

        currencies = self._get_nested_value(data, keys.get("list_key"))
        if not isinstance(currencies, list):
            logger.error(
                "%s: Expected list, got %s",
                self.config.name,
                type(currencies).__name__,
            )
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
                contract = (
                    contract_processor(chain_info.get(keys.get("contract"))) or "native"
                )
                is_deposit_raw = chain_info.get(keys.get("deposit_enabled"))
                is_withdraw_raw = chain_info.get(keys.get("withdraw_enabled"))

                if not chain or is_deposit_raw is None or is_withdraw_raw is None:
                    continue
                is_deposit = self._to_bool(
                    deposit_enabled_processor(self._to_bool(is_deposit_raw))
                )
                is_withdraw = self._to_bool(
                    withdraw_enabled_processor(self._to_bool(is_withdraw_raw))
                )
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
            logger.info(
                "%s: Skipped %d invalid currencies",
                self.config.name,
                invalid_count,
            )

        return result

    def parse_prices(
        self,
        data: Any,
        *,
        market: str = "spot",
    ) -> dict[str, CoinPrices]:
        keys = self._get_price_keys(market)
        if not keys:
            logger.error(
                "%s: Missing prices keys for %s market",
                self.config.name,
                market,
            )
            return {}

        result: dict[str, CoinPrices] = {}
        skipped_count = 0
        symbol_processor = self._get_symbol_processor(market)

        tickers = self._get_nested_value(data, keys.get("list_key"))
        if not isinstance(tickers, list):
            logger.error(
                "%s: Expected list, got %s",
                self.config.name,
                type(tickers).__name__,
            )
            return {}

        ts_fallback = (
            self._get_nested_value(data, keys.get("ts_fallback_path")) or now_ms()
        )

        for ticker in tickers:
            if not isinstance(ticker, dict):
                skipped_count += 1
                continue

            symbol = ticker.get(keys.get("symbol"), "")
            if not isinstance(symbol, str):
                skipped_count += 1
                continue

            if "USDT" not in symbol:
                skipped_count += 1
                continue

            name = symbol_processor(symbol)
            if not name:
                skipped_count += 1
                continue

            last_str: str = ticker.get(keys.get("last_price"))
            ask_str: str = ticker.get(keys.get("ask_price"))
            bid_str: str = ticker.get(keys.get("bid_price"))
            ts_value: str | int | float | None = None
            if keys.get("ts"):
                ts_value = ticker.get(keys.get("ts"))
            if ts_value in (None, ""):
                ts_value = ts_fallback

            if not last_str or not ask_str or not bid_str or ts_value in (None, ""):
                skipped_count += 1
                continue

            try:
                last_price = float(last_str)
                ask_price = float(ask_str)
                bid_price = float(bid_str)
                ts = self._normalize_timestamp(ts_value)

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
            "%s: Loaded %s prices: %d, skipped %d tickers",
            self.config.name,
            market,
            len(result),
            skipped_count,
        )
        return result
