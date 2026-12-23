"""Resolve configured departure sensors to unambiguous Transitous boards on demand."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import monotonic
from typing import Any, Mapping

from homeassistant.core import HomeAssistant

from . import transitous as api
from .vehicles import distance_m


@dataclass(frozen=True)
class Stop:
    """Only public stop metadata from a registered departure sensor can drive a lookup."""

    lat: float
    lon: float
    name: str
    pole: str
    station: bool

    @classmethod
    def from_sensor(cls, attrs: Mapping[str, Any]) -> Stop:
        """Reject missing metadata and invalid coordinates before contacting Transitous."""
        try:
            lat, lon = float(attrs["Stop, Latitude"]), float(attrs["Stop, Longitude"])
            name, pole = str(attrs["Stop, Name"]), str(attrs["Stop, Number"])
            line = str(attrs["Line, Number"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180 and name and pole.isdigit()):
                raise ValueError
            return cls(lat, lon, name, pole.zfill(2), line.startswith("S") and line[1:].isdigit())
        except (ValueError, KeyError, TypeError):
            raise api.TransitousError("Stop metadata unavailable") from None

    def resolve(self, candidates: list[dict[str, Any]]) -> str:
        """Match a named pole within 35 m, or a single railway parent across its platforms."""
        ids = set()
        for item in candidates:
            try:
                metres = distance_m(self.lat, self.lon, float(item["lat"]), float(item["lon"]))
                name = str(item["name"]).casefold()
                if self.station:
                    ident = item.get("parentId")
                    matches = name == self.name.casefold() and metres <= 150
                    prefix = "pl-Polish-Trains_"
                else:
                    ident = item["stopId"]
                    matches = name == f"{self.name} {self.pole}".casefold() and metres <= 35
                    prefix = "pl-Warszawa_"
                if matches and isinstance(ident, str) and ident.startswith(prefix):
                    ids.add(ident)
            except (TypeError, ValueError, KeyError):
                continue
        if len(ids) != 1:
            raise api.TransitousError("No unique boarding place")
        return ids.pop()


def _retry_seconds(value: str | None) -> float:
    """Accept both Retry-After formats and back off for a minute on malformed input."""
    if value:
        try:
            if value.isascii() and value.isdigit():
                return max(1, float(value))
            return max(1, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            pass
    return 60


class Boards:
    """Share short-lived pages across lines and dashboards, without a periodic task."""

    def __init__(self) -> None:
        """Keep data in memory for this HA instance only."""
        self._locations: dict[Stop, tuple[float, str]] = {}
        self._pages: dict[Stop, tuple[float, api.BoardPage]] = {}
        self._locks: dict[Stop, asyncio.Lock] = {}
        self._blocked_until = 0.0

    async def get(self, hass: HomeAssistant, stop: Stop) -> tuple[api.BoardPage, float]:
        """Coalesce simultaneous requests and return the page with its actual age in seconds."""
        async with self._locks.setdefault(stop, asyncio.Lock()):
            now = monotonic()
            cached = self._pages.get(stop)
            if cached and now - cached[0] < 60:
                return cached[1], now - cached[0]
            if now < self._blocked_until:
                raise api.TransitousError("Provider cooling down")
            try:
                saved = self._locations.get(stop)
                if saved and now - saved[0] < 86400:
                    ident = saved[1]
                else:
                    ident = stop.resolve(await api.async_nearby(hass, stop.lat, stop.lon))
                    self._locations[stop] = (now, ident)
                page = await api.async_board(hass, ident, station=stop.station)
            except api.RateLimited as err:
                self._blocked_until = max(self._blocked_until, monotonic() + _retry_seconds(err.retry_after))
                raise
            except api.TransitousError:
                self._locations.pop(stop, None)
                raise
            self._pages[stop] = (monotonic(), page)
            return page, 0.0
