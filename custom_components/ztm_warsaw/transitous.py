"""Bind the timetable client to Home Assistant's shared session and integration identity."""

from __future__ import annotations

from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.core import HomeAssistant

from .client import transport
from .providers import transitous as provider
from .providers.transitous import BoardPage as BoardPage, Departure as Departure
from .providers.transport import (
    RateLimited as RateLimited,
    ServiceUnavailable as ServiceUnavailable,
    StopNotFound as StopNotFound,
    TransitousError as TransitousError,
)


async def _request(hass: HomeAssistant, url: str, params: dict[str, str]) -> object:
    """Resolve the shared HTTP session only when a cache miss reaches the network."""
    client = await transport(hass)
    return await client.get_json(url, params)


async def async_board(
    hass: HomeAssistant,
    stop_id: str,
    *,
    station: bool = False,
    when: datetime | None = None,
    cursor: str | None = None,
) -> BoardPage:
    """Request a pole by default. Rail stations need the wider search to include their platforms."""
    return await provider.async_board(partial(_request, hass), stop_id, station=station, when=when, cursor=cursor)


async def async_nearby(hass: HomeAssistant, lat: float, lon: float, *, area: bool = False) -> list[dict[str, Any]]:
    """Find individual stops around a public boarding place without grouping opposite poles."""
    return await provider.async_nearby(partial(_request, hass), lat, lon, area=area)


async def async_city_stops(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Recover Warsaw stop groups from the regional map, independently of geocoding."""
    return await provider.async_city_stops(partial(_request, hass))


async def async_sign(hass: HomeAssistant, group: str, pole: str) -> dict[str, Any] | None:
    """Locate a six-digit Warsaw sign, never substituting a nearby stop."""
    return await provider.async_sign(partial(_request, hass), group, pole)


async def async_search(hass: HomeAssistant, query: str) -> list[dict[str, Any]]:
    """Search transport stops near Warsaw without sending a user's home location."""
    return await provider.async_search(partial(_request, hass), query)


async def async_schedule(hass: HomeAssistant, ident: str, station: bool, start: datetime, end: datetime) -> BoardPage:
    """Get the entire requested window, including infrequent lines, in scheduled order."""
    return await provider.async_schedule(partial(_request, hass), ident, station, start, end)
