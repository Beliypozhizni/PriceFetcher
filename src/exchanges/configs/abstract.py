from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Callable

JsonValueProcessor = Callable[[Any], Any]


class EndpointType(StrEnum):
    INFO = "info"
    PRICES_SPOT = "prices_spot"
    PRICES_FUTURES = "prices_futures"


@dataclass(slots=True, frozen=True)
class ExchangeConfig:
    name: str
    base_url: str
    endpoints: dict[EndpointType, str]
    api_keys_required: bool = False
    needs_signature: bool = False
    timeout: int = 30
    json_keys: dict[str, dict[str, str]] = field(default_factory=dict)
    processors: dict[str, JsonValueProcessor] = field(default_factory=dict)
