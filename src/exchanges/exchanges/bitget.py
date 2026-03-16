from src.exchanges.exchanges.base import BaseExchange
from src.exchanges.configs.bitget_config import BitgetConfig
from src.exchanges.parsers.bitget_parser import BitgetParser


class BitgetClient(BaseExchange):
    config = BitgetConfig
    parser_class = BitgetParser
