from typing import Any

from quotes import now_ms

from src.exchanges.parsers.abstract import BaseParser
from src.schemas import CoinInfo, CoinPrices
from src.utils import logger


class BitmartParser(BaseParser):
    def parse_info(self, data: Any) -> dict[str, list[CoinInfo]]:
        currencies = self._get_nested_value(data, "data.currencies")
        if not isinstance(currencies, list):
            logger.error(
                "%s: Expected list, got %s",
                self.config.name,
                type(currencies).__name__,
            )
            return {}

        result: dict[str, list[CoinInfo]] = {}
        skipped_count = 0

        for currency in currencies:
            if not isinstance(currency, dict):
                skipped_count += 1
                continue

            name = currency.get("currency")
            network = currency.get("network")
            contract = (currency.get("contract_address") or "native")
            is_deposit = currency.get("deposit_enabled")
            is_withdraw = currency.get("withdraw_enabled")

            if not name or not network or is_deposit is None or is_withdraw is None:
                skipped_count += 1
                continue

            result.setdefault(name, []).append(
                CoinInfo(
                    name=name,
                    chain=network,
                    contract=contract,
                    is_deposit_enabled=self._to_bool(is_deposit),
                    is_withdraw_enabled=self._to_bool(is_withdraw),
                )
            )

        if skipped_count:
            logger.info(
                "%s: Skipped %d invalid currencies",
                self.config.name,
                skipped_count,
            )

        return result

    def parse_prices(self, data: Any, *, market: str = "spot") -> dict[str, CoinPrices]:
        if market == "spot":
            return self._parse_spot_prices(data)
        if market == "futures":
            return self._parse_futures_prices(data)
        logger.error("%s: Unsupported market %s", self.config.name, market)
        return {}

    def _parse_spot_prices(self, data: Any) -> dict[str, CoinPrices]:
        tickers = self._get_nested_value(data, "data")
        if not isinstance(tickers, list):
            logger.error(
                "%s: Expected list, got %s",
                self.config.name,
                type(tickers).__name__,
            )
            return {}

        result: dict[str, CoinPrices] = {}
        skipped_count = 0
        symbol_processor = self._get_symbol_processor("spot")

        for ticker in tickers:
            if not isinstance(ticker, list) or len(ticker) < 13:
                skipped_count += 1
                continue

            symbol = str(ticker[0])
            if "USDT" not in symbol:
                skipped_count += 1
                continue

            name = symbol_processor(symbol)
            if not name:
                skipped_count += 1
                continue

            try:
                last_price = float(ticker[1])
                bid_price = float(ticker[8])
                ask_price = float(ticker[10])
                ts = self._normalize_timestamp(ticker[12])

                if ask_price <= 0 or bid_price <= 0:
                    skipped_count += 1
                    continue

                result[name] = CoinPrices(
                    last=last_price,
                    ask=ask_price,
                    bid=bid_price,
                    ts=ts,
                )
            except (TypeError, ValueError):
                skipped_count += 1
                continue

        logger.info(
            "%s: Loaded spot prices: %d, skipped %d tickers",
            self.config.name,
            len(result),
            skipped_count,
        )
        return result

    def _parse_futures_prices(self, data: Any) -> dict[str, CoinPrices]:
        symbols = self._get_nested_value(data, "data.symbols")
        if not isinstance(symbols, list):
            logger.error(
                "%s: Expected list, got %s",
                self.config.name,
                type(symbols).__name__,
            )
            return {}

        result: dict[str, CoinPrices] = {}
        skipped_count = 0
        symbol_processor = self._get_symbol_processor("futures")

        for symbol_info in symbols:
            if not isinstance(symbol_info, dict):
                skipped_count += 1
                continue

            status = symbol_info.get("status")
            if isinstance(status, str) and status.strip().lower() == "delisted":
                skipped_count += 1
                continue

            symbol = symbol_info.get("symbol")
            if not isinstance(symbol, str) or "USDT" not in symbol:
                skipped_count += 1
                continue

            name = symbol_processor(symbol)
            if not name:
                skipped_count += 1
                continue

            last_price_raw = symbol_info.get("last_price")
            if last_price_raw in (None, ""):
                skipped_count += 1
                continue

            try:
                last_price = float(last_price_raw)
                if last_price <= 0:
                    skipped_count += 1
                    continue

                ts = now_ms()
                # Bitmart futures details endpoint does not provide bid/ask.
                result[name] = CoinPrices(
                    last=last_price,
                    ask=last_price,
                    bid=last_price,
                    ts=ts,
                )
            except (TypeError, ValueError):
                skipped_count += 1
                continue

        logger.info(
            "%s: Loaded futures prices: %d, skipped %d tickers",
            self.config.name,
            len(result),
            skipped_count,
        )
        return result
