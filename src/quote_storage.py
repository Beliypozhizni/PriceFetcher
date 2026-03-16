from typing import Iterable

import redis.asyncio as redis

from src.schemas import Quote


class QuoteStorage:
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        decode_responses: bool = True,
    ) -> None:
        self._redis = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=decode_responses,
        )
        self._stream_max_len = 10_000

    @classmethod
    def from_url(cls, url: str, db: int = 0) -> "QuoteStorage":
        obj = cls.__new__(cls)
        obj._redis = redis.from_url(url, db=db, decode_responses=True)
        obj._stream_max_len = 10_000
        return obj

    async def close(self) -> None:
        await self._redis.aclose()

    @staticmethod
    def quotes_key(exchange: str) -> str:
        return f"quotes:{exchange.lower()}"

    @staticmethod
    def events_key() -> str:
        return "quotes:events"

    async def upsert_quotes_batch(self, exchange: str, quotes: Iterable[Quote]) -> None:
        quotes_list = list(quotes)
        if not quotes_list:
            return

        mapping = {quote.asset_id: quote.to_json() for quote in quotes_list}
        async with self._redis.pipeline(transaction=True) as pipeline:
            pipeline.hset(self.quotes_key(exchange), mapping=mapping)

            for quote in quotes_list:
                pipeline.xadd(
                    self.events_key(),
                    fields=quote.to_event(exchange),
                    maxlen=self._stream_max_len,
                    approximate=True,
                )

            await pipeline.execute()

    async def list_exchanges(self) -> list[str]:
        keys = await self._redis.keys("quotes:*")
        return [key.removeprefix("quotes:") for key in keys]
