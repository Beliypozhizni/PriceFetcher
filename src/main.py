import asyncio
from asyncio import CancelledError

from src.exchanges.exchanges.bitget import BitgetClient
from src.exchanges.exchanges.kucoin import KuCoinClient
from src.quote_storage import QuoteStorage
from src.utils import logger


async def main():
    quote_storage = QuoteStorage()
    bitget = BitgetClient(quote_storage=quote_storage, update_interval_ms=100)
    kucoin = KuCoinClient(quote_storage=quote_storage, update_interval_ms=100)

    try:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(bitget.start())
            tg.create_task(kucoin.start())
    except CancelledError:
        logger.info("Received cancellation signal")
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    finally:
        await bitget.stop()
        await kucoin.stop()
        await quote_storage.close()


if __name__ == "__main__":
    asyncio.run(main())
