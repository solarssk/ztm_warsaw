"""Find a real boarding place before creating a keyless line or a stop subentry."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from . import transitous as api
from .board import WKD_PREFIX, Stop
from .entries import line_of
from .timetable import schedule
from .vehicles import distance_m


def _candidate(row: dict[str, Any]) -> Stop | None:
    """Geocoding IDs and coordinates can represent a group. Use them only to locate the area."""
    ident = str(row.get("id", ""))
    if row.get("type") != "STOP" or not isinstance(row.get("name"), str):
        return None
    try:
        lat, lon = float(row["lat"]), float(row["lon"])
    except (ValueError, KeyError, TypeError):
        return None
    if not (51.85 <= lat <= 52.65 and 20.35 <= lon <= 21.65):
        return None
    name = row["name"].strip()
    if name and ident.startswith(WKD_PREFIX):
        return Stop(lat, lon, name, "00", False, wkd=True)
    if name and ident.startswith("pl-Polish-Trains_"):
        return Stop(lat, lon, name, "00", True)
    match = re.fullmatch(r"(.+) ([A-Z]?\d{1,2})", name)
    if not match or not ident.startswith("pl-Warszawa_"):
        return None
    pole = match[2]
    return Stop(lat, lon, match[1], pole, pole[0].isalpha())


def _label(stop: Stop) -> str:
    """Show the actual number on the sign, omitting the internal rail placeholder."""
    return stop.name if stop.pole == "00" else f"{stop.name} {stop.pole}"


def _matching_names(hint: Stop) -> set[str]:
    """Allow the WKD operator label to move without loosening city or mainline matches."""
    names = {_label(hint)}
    if hint.wkd:
        # Geocoding and map stops can put the operator on opposite sides of the name.
        base = hint.name.removeprefix("WKD ").removesuffix(" WKD")
        names.update((base + " WKD", "WKD " + base))
    return names


def _exact(hint: Stop, candidates: list[dict[str, Any]]) -> Stop:
    """Require one ID by name and number and snap to its real coordinates."""
    matches: dict[str, Stop] = {}
    names = _matching_names(hint)
    for row in candidates:
        ident = row.get("parentId" if hint.station else "stopId")
        name = row.get("name")
        if not isinstance(ident, str) or not ident.startswith(hint.prefix) or not isinstance(name, str) or name not in names:
            continue
        try:
            lat, lon = float(row["lat"]), float(row["lon"])
        except (ValueError, KeyError, TypeError):
            continue
        if 51.85 <= lat <= 52.65 and 20.35 <= lon <= 21.65 and distance_m(lat, lon, hint.lat, hint.lon) <= 700:
            matches.setdefault(ident, Stop(lat, lon, name if hint.wkd else hint.name, hint.pole, hint.station, hint.wkd))
    if len(matches) != 1:
        raise api.TransitousError("No unique boarding place")
    return next(iter(matches.values()))


class Picker:
    """Offer only lines with scheduled departures at the exact selected place."""

    def __init__(self) -> None:
        """Keep choices in the current flow only. No raw search responses are stored."""
        self.choices: dict[str, Stop] = {}
        self.stop: Stop | None = None
        self.lines: dict[str, str] = {}
        self.routes: dict[str, tuple[str, str]] = {}

    async def search(self, hass: HomeAssistant, query: str) -> None:
        """Deduplicate equivalent stop results and ignore other networks."""
        self.choices.clear()
        if query.strip():
            for row in await api.async_search(hass, query.strip()):
                if stop := _candidate(row):
                    self.choices.setdefault(_label(stop), stop)

    async def select(self, hass: HomeAssistant, label: str) -> None:
        """Resolve the selected sign and show the actual destinations of its lines."""
        hint = self.choices[label]
        candidates = await api.async_nearby(hass, hint.lat, hint.lon, area=True)
        self.stop = _exact(hint, candidates)
        await self.refresh(hass)

    async def refresh(self, hass: HomeAssistant) -> None:
        """Recheck the shared window if a setup screen was left open overnight."""
        if self.stop is None:
            raise api.TransitousError("No boarding place selected")
        page = await schedule(hass, self.stop, dt_util.utcnow())
        destinations: dict[tuple[str, str], set[str]] = {}
        operators: dict[tuple[str, str], str] = {}
        for dep in page.departures:
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,15}", dep.line) and not dep.cancelled:
                route = (dep.line, dep.operator)
                destinations.setdefault(route, set()).add(dep.headsign)
                operators[route] = dep.agency_name or dep.agency_id or ""
        self._route_choices(destinations, operators)

    def _route_choices(
        self, destinations: dict[tuple[str, str], set[str]], operators: dict[tuple[str, str], str],
    ) -> None:
        """Keep choices separate without changing the configured short line code."""
        self.lines.clear()
        self.routes.clear()
        for route, names in destinations.items():
            line, operator = route
            siblings = [other for other in destinations if other[0] == line]
            # Do not offer an unidentifiable operator as a selectable alternative.
            if len(siblings) > 1 and not operator:
                continue
            key = line
            if len(siblings) > 1:
                key = f"{line}:{hashlib.sha256(operator.encode()).hexdigest()[:16]}"
            label = operators[route]
            if label and sum(operators[sibling] == label for sibling in siblings) > 1:
                label = f"{label} ({operator})"
            self.routes[key] = route
            self.lines[key] = f"{line} → {', '.join(sorted(names))}" + (f" · {label}" if label else "")


def stop_data(stop: Stop, line: str, operator: str = "") -> dict[str, Any]:
    """Namespace new local IDs separately from Warsaw numbers and volatile provider IDs."""
    local_id = hashlib.sha256(stop.name.casefold().encode()).hexdigest()[:16]
    return {
        "busstop_id": f"t{local_id}", "busstop_nr": stop.pole,
        "transitous": {
            "Stop, Name": stop.name, "Stop, Latitude": stop.lat, "Stop, Longitude": stop.lon,
            "Stop, Number": stop.pole, "Line, Number": line, "station": stop.station,
            **({"operator": operator} if operator else {}),
            **({"wkd": True} if stop.wkd else {}),
        },
    }


def configured(entry: ConfigEntry, stop: Stop, exclude: str | None = None) -> bool:
    """Recognise an upgraded numeric stop even though a new setup would have a local ID."""
    data = stop_data(stop, line_of(entry) or "")
    for sid, sub in entry.subentries.items():
        if sid == exclude:
            continue
        old = sub.data.get("transitous", {})
        if old.get("Stop, Number") == stop.pole and str(old.get("Stop, Name")).casefold() == stop.name.casefold():
            return True
        if sub.data.get("busstop_id") == data["busstop_id"] and sub.data.get("busstop_nr") == stop.pole:
            return True
    return False
