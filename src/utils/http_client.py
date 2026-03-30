from typing import Any

import aiohttp

from src.utils import logger


class HttpClient:
    def __init__(self, base_url: str = "", timeout: int = 10) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session: aiohttp.ClientSession | None = None

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def __aenter__(self) -> "HttpClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    async def get_json(self, endpoint: str, **kwargs) -> Any | None:
        if endpoint.startswith(("http://", "https://")):
            url = endpoint
        else:
            url = (
                f"https://{self.base_url}/{endpoint.lstrip('/')}"
                if self.base_url
                else endpoint
            )

        try:
            async with self.session.get(url, **kwargs) as response:
                if response.status == 200:
                    return await response.json()

                response_text = await response.text()
                logger.warning(
                    "GET %s returned %s: %s",
                    url,
                    response.status,
                    response_text[:300],
                )
        except aiohttp.ClientError:
            logger.exception("GET %s failed with client error", url)
        except Exception:
            logger.exception("GET %s failed", url)
        return None
