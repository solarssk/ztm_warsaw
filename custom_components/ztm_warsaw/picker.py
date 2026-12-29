"""Find a real boarding place before creating a keyless line or a stop subentry."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from . import transitous as api
from .board import WKD_PREFIX, Stop, boarding_name, in_region, shared_boards
from .entries import line_of
from .timetable import schedule
from .providers.vehicles import distance_m


# Warsaw metropolitan mobility plan (SUMP MW). Only the nationwide feed needs
# county verification. Dedicated WTP and WKD networks already define their service.
_METROPOLIS = {
    "Warszawa", "powiat grodziski", "powiat legionowski", "powiat miński",
    "powiat nowodworski", "powiat otwocki", "powiat piaseczyński",
    "powiat pruszkowski", "powiat warszawski zachodni", "powiat wołomiński",
}


def _sign(row: dict[str, Any]) -> dict[str, Any]:
    """Reuse the legacy parser only after validating a map sign against its group."""
    return {**row, "type": "STOP", "id": row.get("stopId"), "name": boarding_name(row)}


def _city_group(row: dict[str, Any]) -> tuple[str, float, float] | None:
    """A geocoder hit can stand for all poles even when its ID ends in 01."""
    match = re.fullmatch(r"(pl-Warszawa_\d{4})(?:\d{2}|M)", str(row.get("id")), re.ASCII)
    if not match or row.get("type") != "STOP" or not isinstance(row.get("name"), str) or not row["name"].strip():
        return None
    try:
        lat, lon = float(row["lat"]), float(row["lon"])
    except (ValueError, KeyError, TypeError):
        return None
    return (match[1], lat, lon) if in_region(lat, lon) else None


def _candidate(row: dict[str, Any]) -> Stop | None:
    """Geocoding IDs and coordinates can represent a group. Use them only to locate the area."""
    ident = str(row.get("id", ""))
    if row.get("type") != "STOP" or not isinstance(row.get("name"), str):
        return None
    try:
        lat, lon = float(row["lat"]), float(row["lon"])
    except (ValueError, KeyError, TypeError):
        return None
    if not in_region(lat, lon):
        return None
    name = row["name"].strip()
    if name and ident.startswith(WKD_PREFIX):
        return Stop(lat, lon, name, "00", False, wkd=True)
    if name and ident.startswith("pl-Polish-Trains_"):
        return Stop(lat, lon, name, "00", True) if _area(row, 6) in _METROPOLIS else None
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
        name = boarding_name(row)
        if not isinstance(ident, str) or not ident.startswith(hint.prefix) or name not in names:
            continue
        try:
            lat, lon = float(row["lat"]), float(row["lon"])
        except (ValueError, KeyError, TypeError):
            continue
        if in_region(lat, lon) and distance_m(lat, lon, hint.lat, hint.lon) <= 700:
            matches.setdefault(ident, Stop(lat, lon, name if hint.wkd else hint.name, hint.pole, hint.station, hint.wkd))
    if len(matches) != 1:
        raise api.TransitousError("No unique boarding place")
    return next(iter(matches.values()))


def _regional(dep: api.Departure) -> bool:
    """The national feed also serves intercity trains. Only offer local rail operators."""
    if dep.agency_id:
        return dep.agency_id in {"SKM", "KM"}
    return dep.agency_name in {"SKM Warszawa", "Koleje Mazowieckie"}


def _area(row: dict[str, Any], level: int) -> str:
    """Read a county or municipality from a Transitous geocoding result."""
    areas = row.get("areas")
    if isinstance(areas, list):
        for area in areas:
            if isinstance(area, dict) and area.get("adminLevel") == level and isinstance(area.get("name"), str):
                return str(area["name"])
    return ""


def _name_matches(name: str, query: str) -> bool:
    """Match a name fragment, also when the passenger includes a pole number."""
    name, query = (" ".join(value.casefold().split()) for value in (name, query))
    if query in name:
        return True
    match = re.fullmatch(r"(.+) [a-z]?\d{1,2}", query, re.ASCII)
    return bool(match and match[1] in name)


def _needs_city_map(rows: list[dict[str, Any]], query: str) -> bool:
    """Geocoding can collapse identical names across transport networks."""
    matches = [
        row for row in rows
        if row.get("type") == "STOP" and isinstance(row.get("name"), str)
        and _name_matches(row["name"], query)
    ]
    return not any(
        str(row.get("id")).startswith("pl-Warszawa_") and (_city_group(row) or _candidate(row))
        for row in matches
    ) or any(
        "_" in str(row.get("id")) and not str(row.get("id")).startswith("pl-Warszawa_")
        for row in matches
    )


class Picker:
    """Offer only lines with scheduled departures at the exact selected place."""

    def __init__(self) -> None:
        """Keep choices in the current flow only. No raw search responses are stored."""
        self.groups: dict[str, tuple[str, float, float]] = {}
        self.choices: dict[str, Stop] = {}
        self.stop: Stop | None = None
        self.lines: dict[str, str] = {}
        self.routes: dict[str, tuple[str, str]] = {}

    async def search(self, hass: HomeAssistant, query: str) -> None:
        """Deduplicate equivalent stop results and ignore other networks."""
        self.choices.clear()
        self.groups.clear()
        query = query.strip()
        if not query:
            return
        boards = shared_boards(hass)
        async with boards.lookup_lock:
            with boards.request():
                if number := re.fullmatch(r"(\d{4})[ /-]?(\d{2})", query, re.ASCII):
                    place = await api.async_sign(hass, number[1], number[2])
                    if place:
                        self._group([_sign(place)], signs=True)
                    return
                rows = await api.async_search(hass, query)
                self._group(rows)
                if _needs_city_map(rows, query):
                    self._supplement(await api.async_city_stops(hass), query)
        if len(self.groups) == 1 and not self.choices:
            await self.expand(hass, next(iter(self.groups)))

    def _supplement(self, rows: list[dict[str, Any]], query: str) -> None:
        """Prefer genuine WTP groups from the map, never a foreign operator's stop ID."""
        city: dict[str, tuple[str, float, float]] = {}
        for row in rows:
            stop = _candidate(_sign(row))
            if stop is None or stop.prefix != "pl-Warszawa_" or not _name_matches(stop.name, query):
                continue
            ident = str(row.get("stopId")).split(":", 1)[0]
            group = _city_group({"id": ident, "type": "STOP", "name": stop.name, "lat": stop.lat, "lon": stop.lon})
            if group:
                city.setdefault(f"{stop.name} ({group[0][-4:]})", group)
        # A map hit is more relevant than the similar names returned by the geocoder.
        prefixes = {group[0] for group in city.values()}
        self.groups = {**city, **{label: group for label, group in self.groups.items() if group[0] not in prefixes}}

    async def expand(self, hass: HomeAssistant, label: str) -> None:
        """Fetch signs only for the chosen group, not for each autocomplete hit."""
        prefix, lat, lon = self.groups[label]
        boards = shared_boards(hass)
        async with boards.lookup_lock:
            with boards.request():
                nearby = await api.async_nearby(hass, lat, lon, area=True)
        signs = [_sign(row) for row in nearby if str(row.get("stopId")).startswith(prefix)]
        self.groups.clear()
        self.choices.clear()
        self._group(signs, signs=True)

    def _group(self, rows: list[dict[str, Any]], *, signs: bool = False) -> None:
        """Collapse duplicate geocodes but retain distinct places with the same sign."""
        groups: dict[str, dict[Stop, str]] = {}
        for row in rows:
            if not signs and (group := _city_group(row)):
                prefix, lat, lon = group
                self.groups.setdefault(f"{row['name']} ({prefix[-4:]})", (prefix, lat, lon))
            elif stop := _candidate(row):
                groups.setdefault(_label(stop), {})[stop] = _area(row, 8)
        for label, places in groups.items():
            self._add_choices(label, places)

    def _add_choices(self, label: str, places: dict[Stop, str]) -> None:
        """Distinguish identical signs by town or, when necessary, coordinates."""
        for stop, town in places.items():
            key = label
            if len(places) > 1:
                suffix = town if town and list(places.values()).count(town) == 1 else f"{stop.lat:.6f}, {stop.lon:.6f}"
                key = f"{label} ({suffix})"
            self.choices[key] = stop

    async def select(self, hass: HomeAssistant, label: str) -> None:
        """Resolve the selected sign and show the actual destinations of its lines."""
        hint = self.choices[label]
        boards = shared_boards(hass)
        async with boards.lookup_lock:
            with boards.request():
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
            if self.stop.prefix == "pl-Polish-Trains_" and not _regional(dep):
                continue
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
            self.lines[key] = f"{line} → {', '.join(sorted(names))}" + (f" ({label})" if label else "")


def stop_data(stop: Stop, line: str, operator: str = "") -> dict[str, Any]:
    """Namespace new local IDs separately from Warsaw numbers and volatile provider IDs."""
    local_id = hashlib.sha256(f"{stop.prefix}/{stop.name.casefold()}/{stop.lat:.5f}/{stop.lon:.5f}/{operator}".encode()).hexdigest()[:16]
    return {
        "busstop_id": f"t{local_id}", "busstop_nr": stop.pole,
        "transitous": {
            "Stop, Name": stop.name, "Stop, Latitude": stop.lat, "Stop, Longitude": stop.lon,
            "Stop, Number": stop.pole, "Line, Number": line, "station": stop.station,
            **({"operator": operator} if operator else {}),
            **({"wkd": True} if stop.wkd else {}),
        },
    }


def configured(entry: ConfigEntry, stop: Stop, exclude: str | None = None, operator: str = "") -> bool:
    """Recognise an upgraded numeric stop even though a new setup would have a local ID."""
    data = stop_data(stop, line_of(entry) or "", operator)
    for sid, sub in entry.subentries.items():
        if sid == exclude:
            continue
        old = sub.data.get("transitous", {})
        if old and _same_place(old, stop, operator):
            return True
        if sub.data.get("busstop_id") == data["busstop_id"] and sub.data.get("busstop_nr") == stop.pole:
            return True
    return False


def _same_place(old: dict[str, Any], stop: Stop, operator: str) -> bool:
    """Compare physical boarding places independently of legacy and generated IDs."""
    if operator and old.get("operator") and old["operator"] != operator:
        return False
    try:
        saved = Stop.from_sensor(old)
    except api.TransitousError:
        return False
    if saved.prefix != stop.prefix or saved.name.casefold() != stop.name.casefold():
        return False
    rail = stop.prefix == "pl-Polish-Trains_"
    return (rail or saved.pole == stop.pole) and distance_m(saved.lat, saved.lon, stop.lat, stop.lon) <= (150 if rail else 35)
