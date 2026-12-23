"""Fetch one MOTIS departure page on demand, without city credentials or a background poll."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import user_agent

_URL = "https://api.transitous.org/api/v6/stoptimes"


class TransitousError(Exception):
    """Distinguish a failed request or malformed timetable from a valid empty board."""


class RateLimited(TransitousError):
    """Preserve the server's retry instruction for the caller without retrying here."""

    def __init__(self, retry_after: str | None) -> None:
        """Keep both HTTP-date and seconds forms intact."""
        super().__init__("Transitous rate limit")
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class Departure:
    """One boarding event with separate scheduled and live times, both in UTC."""

    stop_id: str
    trip_id: str
    line: str
    headsign: str
    scheduled: datetime
    estimated: datetime | None
    cancelled: bool


@dataclass(frozen=True, slots=True)
class BoardPage:
    """A filtered page may be empty even when later pages contain the requested line."""

    departures: tuple[Departure, ...]
    next_cursor: str | None


def _text(value: object) -> str:
    """Reject missing identifiers rather than matching two empty fields."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError
    return value


def _flag(value: object) -> bool:
    """Prevent truthy strings such as 'false' from cancelling a departure."""
    if not isinstance(value, bool):
        raise ValueError
    return value


def _instant(value: object) -> datetime:
    """Require the provider's absolute timestamp, independent of the HA host's timezone."""
    moment = datetime.fromisoformat(_text(value))
    if moment.tzinfo is None:
        raise ValueError
    return moment.astimezone(UTC)


def _event(row: dict[str, Any], stop_id: str, station: bool) -> Departure | None:
    """Accept only the requested pole or, for a station, one of its own platforms."""
    place = row["place"]
    actual = _text(place["stopId"])
    if actual != stop_id and not (station and place.get("parentId") == stop_id):
        return None

    cancelled = _flag(row["cancelled"]) or _flag(row["tripCancelled"])
    pickup = row["pickupDropoffType"]
    if pickup not in ("NORMAL", "NOT_ALLOWED"):
        raise ValueError
    if pickup == "NOT_ALLOWED" and not cancelled:
        return None

    estimate = None
    if (
        _flag(row["realTime"])
        and not cancelled
        and place.get("departureTimestampReason") in ("PREDICTED", "PROPAGATED", "OBSERVED")
    ):
        estimate = _instant(place["departure"])
    return Departure(
        actual,
        _text(row["tripId"]),
        _text(row["routeShortName"]),
        _text(row["headsign"]),
        _instant(place["scheduledDeparture"]),
        estimate,
        cancelled,
    )


def parse_board(payload: object, stop_id: str, *, station: bool = False) -> BoardPage:
    """Keep the original page order and cursor even when excluding neighbouring stops."""
    try:
        if not isinstance(payload, dict) or not isinstance(payload.get("stopTimes"), list):
            raise ValueError
        cursor = payload.get("nextPageCursor")
        rows = (_event(row, stop_id, station) for row in payload["stopTimes"])
        return BoardPage(tuple(d for d in rows if d is not None), None if cursor is None else _text(cursor))
    except (ValueError, KeyError, TypeError, OverflowError):
        raise TransitousError("Invalid Transitous board") from None


async def async_board(
    hass: HomeAssistant,
    stop_id: str,
    *,
    station: bool = False,
    when: datetime | None = None,
    cursor: str | None = None,
) -> BoardPage:
    """Request a pole by default. Rail stations need the wider search to include their platforms."""
    params = {"stopId": _text(stop_id), "n": "20"}
    if not station:
        params.update(radius="0", exactRadius="true")
    if when is not None:
        if when.tzinfo is None or cursor is not None:
            raise ValueError("Provide an aware time or a page cursor")
        params["time"] = when.astimezone(UTC).isoformat(timespec="seconds")
    if cursor is not None:
        params["pageCursor"] = _text(cursor)

    payload = await _request(hass, _URL, params)
    return parse_board(payload, stop_id, station=station)


async def async_nearby(hass: HomeAssistant, lat: float, lon: float) -> list[dict[str, Any]]:
    """Find individual stops around a public boarding place without grouping opposite poles."""
    payload = await _request(
        hass,
        "https://api.transitous.org/api/v6/map/stops",
        {
            "min": f"{lat - 0.0015:.6f},{lon - 0.0025:.6f}",
            "max": f"{lat + 0.0015:.6f},{lon + 0.0025:.6f}",
            "grouped": "false",
        },
    )
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise TransitousError("Invalid stop list")
    return payload


async def _request(hass: HomeAssistant, url: str, params: dict[str, str]) -> object:
    """Identify this integration on both endpoints and never forward a city key."""
    session = async_get_clientsession(hass)
    headers = {"User-Agent": await user_agent(hass)}
    try:
        async with asyncio.timeout(12):
            async with session.get(url, params=params, headers=headers, allow_redirects=False) as response:
                if response.status == 429:
                    raise RateLimited(response.headers.get("Retry-After"))
                if response.status != 200:
                    raise TransitousError(f"Transitous HTTP {response.status}")
                return await response.json()
    except (aiohttp.ClientError, TimeoutError, ValueError):
        raise TransitousError("Transitous request failed") from None
