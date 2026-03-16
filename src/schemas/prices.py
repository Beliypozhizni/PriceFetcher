from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class CoinPrices:
    last: float
    ask: float
    bid: float
    ts: int
