import asyncio
import os
import time
from abc import ABC
from typing import Any

from quotes import Quote
from quotes import create_quote

from src.exchanges.configs.abstract import ExchangeConfig, EndpointType
from src.exchanges.parsers.abstract import BaseParser
from src.schemas import CoinInfo
from src.schemas import CoinPrices
from src.quote_storage import QuoteStorage
from src.utils import HttpClient
from src.utils import logger


class BaseExchange(ABC):
    MARKET_SPOT = "spot"
    MARKET_FUTURES = "futures"
    ASSET_ID_MODE_ADDRESS_NETWORK = "address_network"
    ASSET_ID_MODE_ADDRESS = "address"

    config: ExchangeConfig
    parser_class: type[BaseParser]

    def __init__(
        self,
        quote_storage: QuoteStorage,
        *,
        update_interval_ms: int = 1000,
    ) -> None:
        self.quote_storage = quote_storage
        self.parser = self.parser_class(self.config)
        self.http = HttpClient(
            base_url=self.config.base_url,
            timeout=self.config.timeout,
        )
        raw_asset_id_mode = os.getenv(
            "QUOTE_ASSET_ID_MODE",
            self.ASSET_ID_MODE_ADDRESS_NETWORK,
        ).strip().lower()
        if raw_asset_id_mode not in {
            self.ASSET_ID_MODE_ADDRESS_NETWORK,
            self.ASSET_ID_MODE_ADDRESS,
        }:
            logger.warning(
                "%s: Unknown QUOTE_ASSET_ID_MODE=%r, falling back to %s",
                self.name,
                raw_asset_id_mode,
                self.ASSET_ID_MODE_ADDRESS_NETWORK,
            )
            raw_asset_id_mode = self.ASSET_ID_MODE_ADDRESS_NETWORK
        self._asset_id_mode = raw_asset_id_mode

        self._update_interval_ms = update_interval_ms
        self._is_running = False

    @property
    def name(self) -> str:
        return self.config.name

    def _market_exchange_name(self, market: str) -> str:
        if market == self.MARKET_SPOT:
            return self.name
        return f"{self.name}_{market}"

    def _build_asset_id(self, address: str, network: str) -> str:
        if self._asset_id_mode == self.ASSET_ID_MODE_ADDRESS:
            return address
        return f"{address}:{network}"

    async def start(self) -> None:
        if self._is_running:
            logger.warning(
                "%s: Start was called, but the exchange is already running", self.name
            )
            return

        self._is_running = True
        logger.info("%s: Exchange worker started", self.name)

        try:
            await self._run_update_coins_loop()
        finally:
            await self.stop()

    async def stop(self) -> None:
        was_running = self._is_running
        self._is_running = False
        await self.http.close()

        if was_running:
            logger.info("%s: Exchange worker stopped", self.name)

    def _create_quotes(
        self,
        coins_prices: dict[str, CoinPrices],
        coins_info: dict[str, list[CoinInfo]],
    ) -> list[Quote]:
        quotes: list[Quote] = []

        for coin_name, infos in coins_info.items():
            price = coins_prices.get(coin_name)
            if price is None:
                continue

            for info in infos:
                address = (info.contract or "").strip()
                if not address or address.lower() == "native":
                    address = info.name
                asset_id = self._build_asset_id(address=address, network=info.chain)
                quotes.append(
                    create_quote(
                        asset_id=asset_id,
                        name=info.name,
                        address=address,
                        network=info.chain,
                        bid=price.bid,
                        ask=price.ask,
                        last=price.last,
                        withdraw_status=info.is_withdraw_enabled,
                        deposit_status=info.is_deposit_enabled,
                        ts_exchange=price.ts,
                    )
                )

        return quotes

    async def _run_update_coins_loop(self) -> None:
        interval_sec = self._update_interval_ms / 1000
        next_run = time.monotonic()

        while self._is_running:
            started_at = time.monotonic()

            try:
                await self._update_coins()
            except Exception:
                logger.exception("%s: Unexpected error in update loop", self.name)

            finished_at = time.monotonic()
            duration = finished_at - started_at
            logger.info(
                "%s: Update cycle completed in %.3f seconds", self.name, duration
            )

            next_run += interval_sec
            sleep_for = next_run - time.monotonic()

            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
            else:
                next_run = time.monotonic()

    async def _update_coins(self) -> None:
        try:
            async with asyncio.TaskGroup() as tg:
                spot_prices_task = tg.create_task(
                    self._get_prices(
                        endpoint_type=EndpointType.PRICES_SPOT,
                        market=self.MARKET_SPOT,
                    )
                )
                futures_prices_task = tg.create_task(
                    self._get_prices(
                        endpoint_type=EndpointType.PRICES_FUTURES,
                        market=self.MARKET_FUTURES,
                    )
                )
                info_task = tg.create_task(self._get_info())

            spot_prices = spot_prices_task.result()
            futures_prices = futures_prices_task.result()
            info = info_task.result()

            if not info:
                logger.error(
                    "%s: Failed to update quotes because coin info data is empty",
                    self.name,
                )
                return

            updated_markets = 0
            market_prices = (
                (self.MARKET_SPOT, spot_prices),
                (self.MARKET_FUTURES, futures_prices),
            )

            for market, prices in market_prices:
                if not prices:
                    logger.warning(
                        "%s: Failed to update %s quotes because prices data is empty",
                        self.name,
                        market,
                    )
                    continue

                quotes = self._create_quotes(coins_prices=prices, coins_info=info)

                if not quotes:
                    logger.warning(
                        "%s: No %s quotes were created from the received data",
                        self.name,
                        market,
                    )
                    continue

                await self.quote_storage.upsert_quotes_batch(
                    exchange=self._market_exchange_name(market),
                    quotes=quotes,
                )

                logger.info(
                    "%s: Successfully updated %s quotes: %d",
                    self.name,
                    market,
                    len(quotes),
                )
                updated_markets += 1

            if not updated_markets:
                logger.error("%s: No markets were updated in this cycle", self.name)

        except* Exception as eg:
            logger.exception(
                "%s: One or more errors occurred while fetching or processing exchange data: %s",
                self.name,
                eg,
            )

    async def _make_request(self, endpoint: str) -> Any | None:
        return await self.http.get_json(endpoint)

    async def _get_prices(
        self,
        *,
        endpoint_type: EndpointType,
        market: str,
    ) -> dict[str, CoinPrices]:
        endpoint = self.config.endpoints.get(endpoint_type)
        if not endpoint:
            logger.error("%s: Missing %s endpoint in config", self.name, endpoint_type)
            return {}

        data = await self._make_request(endpoint)

        if not data:
            logger.error("%s: Failed to fetch %s prices", self.name, market)
            return {}

        return self.parser.parse_prices(data, market=market)

    async def _get_info(self) -> dict[str, list[CoinInfo]]:
        endpoint = self.config.endpoints[EndpointType.INFO]
        data = await self._make_request(endpoint)

        if not data:
            logger.error("%s: Failed to fetch coin info", self.name)
            return {}

        return self.parser.parse_info(data)
