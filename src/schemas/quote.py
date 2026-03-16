import json
from dataclasses import dataclass, asdict
from decimal import Decimal
from typing import Any


@dataclass(slots=True, frozen=True)
class Quote:
    asset_id: str
    name: str
    address: str
    network: str
    bid: float
    ask: float
    last: float
    ts_exchange: int
    ts_written: int

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, separators=(",", ":"))

    def to_event(self, exchange: str) -> dict[str, Any]:
        return {
            "type": "quote_upserted",
            "exchange": exchange.lower(),
            "asset_id": self.asset_id,
            "quote": self.to_json(),
            "ts_exchange": self.ts_exchange,
            "ts_written": self.ts_written,
        }

    @property
    def bid_decimal(self) -> Decimal:
        return Decimal(str(self.bid))

    @property
    def ask_decimal(self) -> Decimal:
        return Decimal(str(self.ask))
