import asyncio
import time
from abc import ABC
from typing import Any

from src.exchanges.configs.abstract import ExchangeConfig, EndpointType
from src.exchanges.parsers.abstract import BaseParser
from src.schemas import CoinInfo
from src.schemas import CoinPrices
from src.schemas import Quote
from src.quote_storage import QuoteStorage
from src.utils import HttpClient
from src.utils import logger
from src.utils import now_ms


def make_quote(
    asset_id: str,
    name: str,
    address: str,
    network: str,
    bid: float,
    ask: float,
    last: float,
    ts: int,
) -> Quote:
    return Quote(
        asset_id=asset_id,
        name=name,
        address=address,
        network=network,
        bid=bid,
        ask=ask,
        last=last,
        ts_exchange=ts,
        ts_written=now_ms(),
    )


class BaseExchange(ABC):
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

        self._update_interval_ms = update_interval_ms
        self._is_running = False

    @property
    def name(self) -> str:
        return self.config.name

    async def start(self) -> None:
        if self._is_running:
            logger.warning("%s: Start was called, but the exchange is already running", self.name)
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
                asset_id = f"{info.contract}:{info.chain}"
                quotes.append(
                    make_quote(
                        asset_id=asset_id,
                        name=info.name,
                        address=info.contract,
                        network=info.chain,
                        bid=price.bid,
                        ask=price.ask,
                        last=price.last,
                        ts=price.ts,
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
            logger.info("%s: Update cycle completed in %.3f seconds", self.name, duration)

            next_run += interval_sec
            sleep_for = next_run - time.monotonic()

            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
            else:
                next_run = time.monotonic()

    async def _update_coins(self) -> None:
        try:
            async with asyncio.TaskGroup() as tg:
                prices_task = tg.create_task(self._get_prices())
                info_task = tg.create_task(self._get_info())

            prices = prices_task.result()
            info = info_task.result()

            if not prices:
                logger.error(
                    "%s: Failed to update quotes because prices data is empty",
                    self.name,
                )
                return

            if not info:
                logger.error(
                    "%s: Failed to update quotes because coin info data is empty",
                    self.name,
                )
                return

            quotes = self._create_quotes(coins_prices=prices, coins_info=info)

            if not quotes:
                logger.warning(
                    "%s: No quotes were created from the received data", self.name
                )
                return

            await self.quote_storage.upsert_quotes_batch(
                exchange=self.name,
                quotes=quotes,
            )

            logger.info("%s: Successfully updated %d quotes", self.name, len(quotes))

        except* Exception as eg:
            logger.exception(
                "%s: One or more errors occurred while fetching or processing exchange data: %s",
                self.name,
                eg,
            )

    async def _make_request(self, endpoint: str) -> dict[str, Any] | None:
        return await self.http.get_json(endpoint)

    async def _get_prices(self) -> dict[str, CoinPrices]:
        endpoint = self.config.endpoints[EndpointType.PRICES]
        data = await self._make_request(endpoint)

        if not data:
            logger.error("%s: Failed to fetch prices", self.name)
            return {}

        return self.parser.parse_prices(data)

    async def _get_info(self) -> dict[str, list[CoinInfo]]:
        endpoint = self.config.endpoints[EndpointType.INFO]
        data = await self._make_request(endpoint)

        if not data:
            logger.error("%s: Failed to fetch coin info", self.name)
            return {}

        return self.parser.parse_info(data)
