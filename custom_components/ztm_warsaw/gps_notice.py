"""Check Warsaw's public maintenance notice only during a shared GPS outage."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .board import _retry_seconds
from .client import user_agent

PORTAL = "https://dane.um.warszawa.pl/"
INTERVAL = 600
_LIMIT = 32768
_UNKNOWN = "unknown"


async def _notice(response: aiohttp.ClientResponse) -> str:
    """Recognize only the municipal maintenance page, including its HTTP 200 variant."""
    if response.status not in (200, 503) or response.content_type != "text/html":
        return _UNKNOWN
    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
        return _UNKNOWN
    body = bytearray()
    async for chunk in response.content.iter_chunked(8192):
        if len(body) + len(chunk) > _LIMIT:
            return _UNKNOWN
        body.extend(chunk)
    text = " ".join(body.decode("utf-8", errors="replace").casefold().split())
    if "</html>" not in text:
        return _UNKNOWN
    if (
        "<title>niedostępność serwisu</title>" in text
        and "serwis chwilowo niedostępny" in text
        and "aktualnie prowadzone są prace serwisowe" in text
    ):
        return "maintenance"
    return "no_notice" if response.status == 200 else _UNKNOWN


@dataclass
class CityNotice:
    """Share one bounded check across lines. A portal notice cannot establish API health."""

    checked_at: str | None = None
    _result: str = "not_checked"
    _expires: float = 0
    _retry: float = 0

    @property
    def status(self) -> str:
        """Never attribute a later outage to an expired announcement."""
        if self.checked_at and monotonic() >= self._expires:
            return _UNKNOWN
        return self._result

    def clear(self) -> None:
        """Withdraw the notice on GPS recovery while preserving the portal retry deadline."""
        self.checked_at = None
        self._result = "not_checked"

    async def check(self, hass: HomeAssistant) -> None:
        """Keep portal errors separate from fleet updates and provider retry timers."""
        if monotonic() < self._retry:
            return
        self.checked_at = datetime.now(UTC).isoformat()
        self._expires = self._retry = monotonic() + INTERVAL
        self._result = _UNKNOWN
        try:
            async with asyncio.timeout(4):
                headers = {"User-Agent": await user_agent(hass), "Accept-Encoding": "identity", "Cache-Control": "no-cache"}
                async with async_get_clientsession(hass).get(
                    PORTAL, headers=headers, allow_redirects=False, auto_decompress=False,
                ) as response:
                    if response.status in (429, 503):
                        delay = _retry_seconds(response.headers.get("Retry-After"))
                        self._retry = max(self._retry, monotonic() + delay)
                    self._result = await _notice(response)
        except (TimeoutError, aiohttp.ClientError):
            return
