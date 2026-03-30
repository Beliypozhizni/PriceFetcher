from src.exchanges.exchanges.base import BaseExchange
from src.exchanges.configs.gateio_config import GateIOConfig
from src.exchanges.parsers.gateio_parser import GateIOParser


class GateIOClient(BaseExchange):
    config = GateIOConfig
    parser_class = GateIOParser
