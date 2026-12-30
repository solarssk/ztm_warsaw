"""Small, optional Transitous itineraries for depot starts and loops in Warsaw."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from .transitous import Departure, _instant, _text

_WARSAW = ZoneInfo("Europe/Warsaw")


@dataclass(frozen=True, slots=True)
class Call:
    """Compare scheduled instants and the physical pole, independently of live estimates."""

    pole: str
    name: str
    arrival: int
    departure: int


def _call(place: dict[str, Any]) -> Call:
    """Terminal stops may only carry one of arrival and departure."""
    pole = _text(place["stopId"])
    if not pole.startswith("pl-Warszawa_") or place.get("cancelled") is not False:
        raise ValueError
    arrival = _instant(place.get("scheduledArrival", place.get("scheduledDeparture")))
    departure = _instant(place.get("scheduledDeparture", place.get("scheduledArrival")))
    if departure < arrival:
        raise ValueError
    return Call(pole, _text(place["name"]), int(arrival.timestamp() * 1000), int(departure.timestamp() * 1000))


@dataclass(frozen=True, slots=True)
class Journey:
    """One exact dated bus leg, never a concatenation of the day's duty."""

    line: str
    headsign: str
    calls: tuple[Call, ...]

    def loop(self, dep: Departure, destination: str, arrival: int) -> bool:
        """Require the alternate terminal before the advertised headsign and again at the end."""
        if (dep.line, dep.headsign) != (self.line, self.headsign):
            return False
        times = [c for c in self.calls if c.pole == dep.stop_id and c.departure == dep.scheduled.timestamp() * 1000]
        if len(times) != 1 or self.calls[-1].name != destination:
            return False
        if self.calls[-1].arrival != arrival:
            return False
        names = [c.name for c in self.calls[:-1] if c.arrival > times[0].departure]
        return destination in names and self.headsign in names[names.index(destination) + 1:]

    def depot(self, start: str, stops: tuple[tuple[int, str, int, int], ...]) -> bool:
        """Confirm the first passenger clock and consecutive calls after a single depot stop."""
        if not self.calls[0].pole.startswith("pl-Warszawa_R-") or len(stops) < 2:
            return False
        first = datetime.fromtimestamp(self.calls[1].departure / 1000, _WARSAW)
        if first.strftime("%H:%M:%S") != f"{int(start[:2]) % 24:02d}{start[2:]}":
            return False
        for seq, name, arrival, departure in stops:
            if not 0 <= seq < len(self.calls) - 1:
                return False
            call = self.calls[seq + 1]
            if (name, arrival, departure) != (call.name, call.arrival, call.departure):
                return False
        return True


def _leg(row: dict[str, Any]) -> Journey:
    """Reject malformed or reversed itineraries before admitting them to the shared cache."""
    middle = row["intermediateStops"]
    if not isinstance(middle, list) or len(middle) > 250:
        raise ValueError
    calls = tuple(_call(place) for place in [row["from"], *middle, row["to"]])
    if any(a.departure > b.arrival for a, b in zip(calls, calls[1:], strict=False)):
        raise ValueError
    return Journey(_text(row["routeShortName"]), _text(row["headsign"]), calls)


def journeys(payload: object) -> dict[str, Journey]:
    """Only keep unique, running Warsaw bus legs from this response."""
    result: dict[str, Journey] = {}
    seen: set[str] = set()
    if not isinstance(payload, dict) or not isinstance(payload.get("legs"), list):
        return result
    for row in payload["legs"][:128]:
        if not isinstance(row, dict) or not isinstance(key := row.get("tripId"), str):
            continue
        if key in seen:
            result.pop(key, None)
            continue
        seen.add(key)
        if row.get("mode") != "BUS" or row.get("cancelled") is not False or "_pl-Warszawa_" not in key:
            continue
        try:
            result[key] = _leg(row)
        except (ValueError, KeyError, TypeError, OverflowError, AttributeError):
            continue
    return result
