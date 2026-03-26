import os
from typing import Iterable

import redis.asyncio as redis
from quotes import Quote


class QuoteStorage:
    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        db: int | None = None,
        ttl_seconds: int | None = None,
        decode_responses: bool = True,
    ) -> None:
        resolved_host = host or os.getenv("REDIS_HOST", "localhost")
        resolved_port = (
            port if port is not None else int(os.getenv("REDIS_PORT", "6379"))
        )
        resolved_db = db if db is not None else int(os.getenv("REDIS_DB", "0"))
        resolved_ttl_seconds = (
            ttl_seconds
            if ttl_seconds is not None
            else int(os.getenv("QUOTES_TTL_SECONDS", "60"))
        )

        self._redis = redis.Redis(
            host=resolved_host,
            port=resolved_port,
            db=resolved_db,
            decode_responses=decode_responses,
        )
        self._ttl_seconds = max(1, resolved_ttl_seconds)
        self._stream_max_len = 1

    @classmethod
    def from_url(
        cls,
        url: str,
        db: int = 0,
        ttl_seconds: int | None = None,
    ) -> "QuoteStorage":
        obj = cls.__new__(cls)
        obj._redis = redis.from_url(url, db=db, decode_responses=True)
        resolved_ttl_seconds = (
            ttl_seconds
            if ttl_seconds is not None
            else int(os.getenv("QUOTES_TTL_SECONDS", "60"))
        )
        obj._ttl_seconds = max(1, resolved_ttl_seconds)
        obj._stream_max_len = 1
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

        exchange_name = exchange.lower()
        quotes_key = self.quotes_key(exchange_name)
        mapping = {quote.asset_id: quote.to_json() for quote in quotes_list}

        async with self._redis.pipeline(transaction=True) as pipeline:
            # Keep only the latest quote snapshot for each exchange.
            pipeline.delete(quotes_key)
            pipeline.hset(quotes_key, mapping=mapping)
            pipeline.expire(quotes_key, self._ttl_seconds)
            pipeline.xadd(
                self.events_key(),
                fields={
                    "type": "quotes_updated",
                    "exchange": exchange_name,
                    "quotes_count": len(quotes_list),
                },
                maxlen=self._stream_max_len,
                approximate=False,
            )
            pass
            await pipeline.execute()

    async def list_exchanges(self) -> list[str]:
        keys = await self._redis.keys("quotes:*")
        return [key.removeprefix("quotes:") for key in keys if key != self.events_key()]
