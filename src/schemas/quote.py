import json
from dataclasses import dataclass, asdict
from decimal import Decimal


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

    @property
    def bid_decimal(self) -> Decimal:
        return Decimal(str(self.bid))

    @property
    def ask_decimal(self) -> Decimal:
        return Decimal(str(self.ask))
