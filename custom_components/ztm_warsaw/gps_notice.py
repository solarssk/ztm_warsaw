"""Check Warsaw's public maintenance notice only during a shared GPS outage."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic

import aiohttp
from homeassistant.core import HomeAssistant

from .client import transport
from .providers.transport import UNKNOWN

INTERVAL = 600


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
            return UNKNOWN
        return self._result

    def clear(self) -> None:
        """Withdraw the notice on GPS recovery while preserving the portal retry deadline."""
        self.checked_at = None
        self._result = "not_checked"

    def _defer_retry(self, delay: float) -> None:
        """Respect the portal's deadline independently of the notice lifetime."""
        self._retry = max(self._retry, monotonic() + delay)

    async def check(self, hass: HomeAssistant) -> None:
        """Keep portal errors separate from fleet updates and provider retry timers."""
        if monotonic() < self._retry:
            return
        self.checked_at = datetime.now(UTC).isoformat()
        self._expires = self._retry = monotonic() + INTERVAL
        self._result = UNKNOWN
        try:
            async with asyncio.timeout(4):
                client = await transport(hass)
                self._result = await client.city_notice(self._defer_retry)
        except (TimeoutError, aiohttp.ClientError):
            return
