"""Fill gaps on a Warsaw street board without inferring times from vehicle locations."""

from __future__ import annotations

import re
from collections import Counter
from copy import replace
from datetime import timedelta
from typing import Any

from . import transitous as api
from .transport import Fetch, TransitousError
from .vehicles import distance_m

_STOPS = "https://api.zbiorkom.live/api6-open/warsaw/stops"
_TYPES = {"BUS": 3, "TRAM": 0}
type Key = tuple[str, str, float]  # line, destination, scheduled instant in epoch milliseconds


def needed(page: api.BoardPage) -> bool:
    """Keep metro, rail and boards with complete Transitous coverage off this service."""
    return any(
        item.stop_id.startswith("pl-Warszawa_") and item.mode in _TYPES
        and not item.cancelled and item.estimated is None
        for item in page.departures
    )


def _pole(row: Any, name: str, pole: str, lat: float, lon: float) -> str | None:
    """Accept an exact named Warsaw pole within 35 metres, with a safe single URL segment."""
    match row:
        case [str(code), "warsaw", str(label), str(number), [x, y], *_]:
            if label.casefold() != name.casefold() or pole != number or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", code):
                return None
            if type(x) in (float, int) and type(y) in (float, int) and 20 < x < 22 and 51 < y < 53:
                if distance_m(lat, lon, y, x) <= 35:
                    return code
    return None


async def locate(fetch: Fetch, name: str, pole: str, lat: float, lon: float) -> str | None:
    """Query a small public stop area and decline ambiguous boarding places."""
    bbox = f"{lon-0.00055:.6f},{lat-0.00035:.6f},{lon+0.00055:.6f},{lat+0.00035:.6f}"
    data = await fetch(_STOPS, {"bbox": bbox})
    if not isinstance(data, dict) or not isinstance(rows := data.get("stops"), list):
        raise TransitousError("Invalid stop response")
    ids = {code for row in rows if (code := _pole(row, name, pole, lat, lon))}
    return ids.pop() if len(ids) == 1 else None


def _index(rows: list[Any]) -> dict[Key, dict[str, Any] | None]:
    """Count even scheduled-only duplicates so a conflicting forecast cannot win by order."""
    result: dict[Key, dict[str, Any] | None] = {}
    for row in rows:
        match row:
            case {"scheduledDeparture": int(at), "trip": {
                "route": {"agency": "default", "name": str(line)}, "headsign": str(destination),
            }}:
                key = line, destination, at
                result[key] = None if key in result else row
    return result


def _apply(item: api.Departure, row: dict[str, Any]) -> api.Departure:
    """Require a live signal, a compatible mode and the same duty when supplied."""
    trip = row["trip"]
    kind = trip["route"].get("type")
    if not item.stop_id.startswith("pl-Warszawa_") or type(kind) is not int or kind != _TYPES.get(item.mode or ""):
        return item
    if row.get("isRealtime") is not True:
        return item
    if "brigade" in trip and item.trip_id.split(":")[-2:-1] != [trip["brigade"]]:
        return item
    if row.get("isCancelled") is True:
        return replace(item, detail_cancelled=True)
    delay = row.get("delay")
    if row.get("isCancelled") is not False or type(delay) is not int or abs(delay) >= 86400000:
        return item
    try:
        estimate = item.scheduled + timedelta(milliseconds=delay)
    except OverflowError:
        return item
    return replace(item, detail_estimated=estimate)


def _boarding_duty(item: api.Departure, row: dict[str, Any]) -> str | None:
    """Keep schedule evidence for GPS separate from realtime and delay claims."""
    trip = row["trip"]
    duty = trip.get("brigade")
    kind = trip["route"].get("type")
    if (
        item.mode == "BUS" and type(kind) is int and kind == 3
        and item.stop_id.startswith("pl-Warszawa_") and "_pl-Warszawa_" in item.trip_id
        and re.fullmatch(r"N\d{2}", item.line, re.ASCII) and row.get("isCancelled") is False
        and isinstance(duty, str) and re.fullmatch(r"\d{1,6}", duty, re.ASCII)
    ):
        return duty.lstrip("0") or "0"
    return None


def merge(page: api.BoardPage, payload: object) -> api.BoardPage:
    """Join one-to-one at this pole only, preserving original IDs, predictions and cancellations."""
    if not isinstance(payload, dict) or not isinstance(rows := payload.get("departures"), list):
        return page
    predictions = _index(rows)
    keys = [(d.line, d.headsign, d.scheduled.timestamp() * 1000) for d in page.departures]
    counts = Counter(keys)
    result = []
    for item, key in zip(page.departures, keys, strict=True):
        row = predictions.get(key)
        if row and counts[key] == 1 and not item.cancelled:
            if duty := _boarding_duty(item, row):
                item = replace(item, boarding_duty=duty)
            if item.estimated is None:
                item = _apply(item, row)
        result.append(item)
    return replace(page, departures=tuple(result))


async def enrich(fetch: Fetch, code: str, page: api.BoardPage) -> api.BoardPage:
    """One response covers all lines at the verified stop. Never send a user's line selection."""
    payload = await fetch(f"{_STOPS}/{code}", {"limit": "50"})
    if not isinstance(payload, dict) or not isinstance(payload.get("departures"), list):
        raise TransitousError("Invalid prediction response")
    return merge(page, payload)
