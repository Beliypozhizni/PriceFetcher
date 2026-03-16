from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class CoinInfo:
    name: str
    chain: str
    contract: str
    is_deposit_enabled: bool
    is_withdraw_enabled: bool
