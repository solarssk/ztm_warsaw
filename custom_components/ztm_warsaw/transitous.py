"""Fetch one MOTIS departure page on demand, without city credentials or a background poll."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import user_agent

_URL = "https://api.transitous.org/api/v6/stoptimes"
_MAX_BYTES = 8_000_000  # a two-day timetable at a busy station, not an unrestricted download


class TransitousError(Exception):
    """Distinguish a failed request or malformed timetable from a valid empty board."""


class _ResponseTooLarge(TransitousError):
    """Only a size limit warrants splitting a timetable into smaller requests."""


class StopNotFound(TransitousError):
    """Only an explicit stop lookup may treat a missing resource as no match."""


class ServiceUnavailable(TransitousError):
    """Keep a temporary outage local to the service that returned a retry instruction."""

    def __init__(self, retry_after: str) -> None:
        """Pass the delay to the caller without putting provider text in logs."""
        super().__init__("Provider HTTP 503")
        self.retry_after = retry_after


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
    wheelchair_confirmed: bool = False
    route_id: str | None = None
    agency_name: str | None = None
    mode: str | None = None
    agency_id: str | None = None
    platform_code: str | None = None
    from_zbiorkom: bool = False

    @property
    def operator(self) -> str:
        """Stable provider identity, falling back only to a declared operator name."""
        if self.agency_id:
            return f"id:{self.agency_id}"
        return f"name:{self.agency_name}" if self.agency_name else ""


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


def _optional_text(value: object) -> str | None:
    """Ignore absent or malformed optional provider metadata."""
    return value.strip() if isinstance(value, str) and value.strip() else None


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


def _metro_code(place: dict[str, Any]) -> str:
    """Require the current or legacy platform sign before sharing a metro station board."""
    code = place.get("stopCode") or (_optional_text(place.get("name")) or "").split(" ")[-1]
    if not isinstance(code, str) or not re.fullmatch(r"[A-Z]\d{1,2}", code, re.ASCII):
        raise TransitousError("Missing metro platform code")
    return code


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
        # MOTIS has no separate unknown value. Only a positive declaration is useful.
        wheelchair_confirmed=not cancelled and row.get("wheelchairAccessible") == "ACCESSIBLE",
        route_id=_optional_text(row.get("routeId")),
        agency_name=_optional_text(row.get("agencyName")),
        mode=_optional_text(row.get("mode")),
        agency_id=_optional_text(row.get("agencyId")),
        platform_code=_metro_code(place) if station and stop_id.startswith("pl-Warszawa_") else None,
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


def _scope(params: dict[str, str], ident: str, station: bool) -> None:
    """Exclude nearby street services without excluding metro or railway platforms."""
    if not station:
        params.update(radius="0", exactRadius="true")
    elif ident.startswith("pl-Warszawa_"):
        params["mode"] = "SUBWAY"


async def _street_board(hass: HomeAssistant, params: dict[str, str]) -> BoardPage:
    """Look back for late trips without spending the normal 20 upcoming slots on past departures."""
    now = datetime.now(UTC).replace(microsecond=0)
    start = now - timedelta(minutes=10)
    ident = params["stopId"]
    payload = await _request(hass, _URL, {**params, "n": "40", "time": start.isoformat()})
    page = parse_board(payload, ident)
    if sum(d.scheduled >= now for d in page.departures) >= 20:
        return page
    if not page.next_cursor and isinstance(payload, dict) and len(payload["stopTimes"]) < 40:
        return page

    # One bounded request restores the original horizon. Prefer newer predictions and cancellations.
    current = parse_board(await _request(hass, _URL, {**params, "time": now.isoformat()}), ident)
    seen = {(d.trip_id, d.scheduled) for d in current.departures}
    earlier = tuple(d for d in page.departures if (d.trip_id, d.scheduled) not in seen)
    return BoardPage(earlier + current.departures, current.next_cursor)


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
    _scope(params, stop_id, station)
    if when is None and cursor is None and not station and stop_id.startswith("pl-Warszawa_"):
        return await _street_board(hass, params)
    if when is not None:
        if when.tzinfo is None or cursor is not None:
            raise ValueError("Provide an aware time or a page cursor")
        params["time"] = when.astimezone(UTC).isoformat(timespec="seconds")
    if cursor is not None:
        params["pageCursor"] = _text(cursor)

    payload = await _request(hass, _URL, params)
    return parse_board(payload, stop_id, station=station)


async def async_nearby(hass: HomeAssistant, lat: float, lon: float, *, area: bool = False) -> list[dict[str, Any]]:
    """Find individual stops around a public boarding place without grouping opposite poles."""
    dy, dx = (0.0065, 0.0105) if area else (0.0015, 0.0025)
    payload = await _request(
        hass,
        "https://api.transitous.org/api/v6/map/stops",
        {
            "min": f"{lat - dy:.6f},{lon - dx:.6f}",
            "max": f"{lat + dy:.6f},{lon + dx:.6f}",
            "grouped": "false",
        },
    )
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise TransitousError("Invalid stop list")
    return payload


async def _request(hass: HomeAssistant, url: str, params: dict[str, str]) -> object:
    """Fetch JSON from fixed provider endpoints with no redirects or city credentials."""
    session = async_get_clientsession(hass)
    headers = {"User-Agent": await user_agent(hass), "Accept-Encoding": "identity"}
    try:
        async with (
            asyncio.timeout(12),
            session.get(url, params=params, headers=headers, allow_redirects=False, auto_decompress=False) as response,
        ):
            if response.status == 404:
                raise StopNotFound("Transitous HTTP 404")
            if response.status == 429:
                raise RateLimited(response.headers.get("Retry-After"))
            if response.status == 503 and (delay := response.headers.get("Retry-After")):
                raise ServiceUnavailable(delay)
            if response.status != 200:
                raise TransitousError(f"Transitous HTTP {response.status}")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise TransitousError("Unexpected Transitous response encoding")
            if response.content_type != "application/json":
                raise TransitousError("Invalid Transitous response type")
            body = bytearray()
            async for chunk in response.content.iter_chunked(32768):
                if len(body) + len(chunk) > _MAX_BYTES:
                    raise _ResponseTooLarge("Transitous response too large")
                body.extend(chunk)
            return await asyncio.to_thread(json.loads, body)
    except (aiohttp.ClientError, TimeoutError, ValueError, RecursionError):
        raise TransitousError("Transitous request failed") from None

async def async_sign(hass: HomeAssistant, group: str, pole: str) -> dict[str, Any] | None:
    """Locate a six-digit Warsaw sign, never substituting a nearby stop."""
    ident = f"pl-Warszawa_{group}{pole}"
    try:
        data = await _request(hass, _URL, {"stopId": ident, "n": "1", "realtimeMode": "OFF"})
    except StopNotFound:
        return None
    place = data.get("place") if isinstance(data, dict) else None
    if not isinstance(place, dict) or place.get("stopId") != ident or place.get("stopCode") != pole:
        raise TransitousError("Wrong boarding place")
    return place


async def async_search(hass: HomeAssistant, query: str) -> list[dict[str, Any]]:
    """Search transport stops near Warsaw without sending a user's home location."""
    rows = await _request(hass, "https://api.transitous.org/api/v1/geocode", {
        "text": query, "type": "STOP", "language": "pl", "numResults": "40",
        "min": "51.85,20.35", "max": "52.65,21.65",
    })
    if not isinstance(rows, list) or not all(isinstance(item, dict) for item in rows):
        raise TransitousError("Invalid stop search")
    return rows


async def async_schedule(hass: HomeAssistant, ident: str, station: bool, start: datetime, end: datetime) -> BoardPage:
    """Get the entire requested window, including infrequent lines, in scheduled order."""
    start, end = start.astimezone(UTC), end.astimezone(UTC)
    try:
        return await _schedule_page(hass, ident, station, start, end)
    except _ResponseTooLarge:
        if end - start < timedelta(seconds=2):
            raise
    # Retry only once per half. Never cache or return an incomplete timetable.
    middle = start + timedelta(seconds=int((end - start).total_seconds()) // 2)
    first = await _schedule_page(hass, ident, station, start, middle)
    second = await _schedule_page(hass, ident, station, middle, end)
    return BoardPage(first.departures + second.departures, None)


async def _schedule_page(hass: HomeAssistant, ident: str, station: bool, start: datetime, end: datetime) -> BoardPage:
    """Keep the upper bound exclusive even when MOTIS returns a boundary event twice."""
    params = {
        "stopId": ident, "time": start.astimezone(UTC).isoformat(timespec="seconds"),
        "window": str(int((end - start).total_seconds())), "n": "1", "realtimeMode": "OFF",
    }
    _scope(params, ident, station)
    payload = await _request(hass, _URL, params)
    if not isinstance(payload, dict) or not isinstance(place := payload.get("place"), dict) or place.get("stopId") != ident:
        raise TransitousError("Wrong timetable location")
    page = parse_board(payload, ident, station=station)
    return BoardPage(tuple(d for d in page.departures if start <= d.scheduled < end), None)
