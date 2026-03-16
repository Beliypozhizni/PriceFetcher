from src.exchanges.exchanges.base import BaseExchange
from src.exchanges.configs.kucoin_config import KuCoinConfig
from src.exchanges.parsers.kucoin_parser import KuCoinParser


class KuCoinClient(BaseExchange):
    config = KuCoinConfig
    parser_class = KuCoinParser
