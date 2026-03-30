from src.exchanges.configs.bitmart_config import BitmartConfig
from src.exchanges.exchanges.base import BaseExchange
from src.exchanges.parsers.bitmart_parser import BitmartParser


class BitmartClient(BaseExchange):
    config = BitmartConfig
    parser_class = BitmartParser
