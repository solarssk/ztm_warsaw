"""One scheduled timetable per boarding place for the sensors, calendar and setup."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .board import Stop, shared_boards
from .models import WARSAW, ZTMDepartureData, ZTMDepartureDataReading
from .transitous import BoardPage, Departure, TransitousError


def window(now: datetime) -> tuple[datetime, datetime]:
    """Cover today and tomorrow in Warsaw, including both occurrences of a repeated hour."""
    start = datetime.combine(now.astimezone(WARSAW).date(), time.min, WARSAW)
    return start.astimezone(UTC), (start + timedelta(days=2)).astimezone(UTC)


async def schedule(hass: HomeAssistant, stop: Stop, now: datetime) -> BoardPage:
    """Request a whole window so a busy line cannot push a night line off the first page."""
    return await shared_boards(hass).timetable(hass, stop, *window(now))


def _unresolved_operator(dep: Departure, operator: str) -> bool:
    """A missing identifier cannot prove that a departure belongs to someone else."""
    if operator.startswith("id:"):
        return dep.agency_id is None
    return dep.agency_name is None or f"name:{dep.agency_name}" == operator


def _bound_departures(rows: list[Departure], operator: str) -> list[Departure]:
    """Distinguish a confirmed empty timetable from an unverified operator binding."""
    matching = [dep for dep in rows if dep.operator == operator]
    active = [dep for dep in rows if not dep.cancelled]
    if not any(not dep.cancelled for dep in matching) and any(
        dep.operator != operator and _unresolved_operator(dep, operator) for dep in (active or rows)
    ):
        raise TransitousError("Cannot confirm the saved operator for this line. Check the operator in the stop settings")
    return matching


def line_departures(
    page: BoardPage, line: str, operator: str = "", *, include_cancelled: bool = True,
) -> list[Departure]:
    """Scope a line without letting another operator's cancellation block running service."""
    rows = [dep for dep in page.departures if dep.line == line and (include_cancelled or not dep.cancelled)]
    if operator:
        return _bound_departures(rows, operator)
    active = [dep for dep in rows if not dep.cancelled]
    operators = {dep.operator for dep in (active or rows) if dep.operator}
    if len(operators) > 1:
        raise TransitousError("Multiple operators for this line; select the boarding place and operator again")
    if operators:
        return [dep for dep in rows if not dep.cancelled or dep.operator in operators]
    return rows


def _check_city_operator(page: BoardPage, line: str, operator: str) -> None:
    """Detect a changed Warsaw agency ID only on a complete schedule, including cancellations."""
    city = [d for d in page.departures if d.line == line and d.stop_id.startswith("pl-Warszawa_")]
    if any(not d.cancelled for d in city) and not any(d.operator == operator for d in city):
        raise TransitousError("Cannot confirm the saved operator for this line. Check the operator in the stop settings")


def readings(page: BoardPage, line: str, operator: str = "") -> list[ZTMDepartureDataReading]:
    """Keep actual instants and avoid inventing city route or brigade numbers."""
    if operator.startswith("id:"):
        _check_city_operator(page, line, operator)
    seen = set()
    rows = []
    for dep in sorted(line_departures(page, line, operator, include_cancelled=False), key=lambda d: d.scheduled):
        key = (dep.trip_id, dep.scheduled)
        if key in seen:
            continue
        seen.add(key)
        rows.append(ZTMDepartureDataReading(
            kierunek=dep.headsign, czas=dep.scheduled.astimezone(WARSAW).strftime("%H:%M:%S"),
            dt=dep.scheduled, trip_id=dep.trip_id,
            route_id=dep.route_id, agency_name=dep.agency_name, mode=dep.mode,
            wheelchair_confirmed=dep.wheelchair_confirmed,
        ))
    return rows


@dataclass(frozen=True)
class TransitousSource:
    """A public stop and line. No credentials or vehicle feed are accepted."""

    hass: HomeAssistant
    stop: Stop | None
    line: str
    operator: str = ""

    async def get(self) -> ZTMDepartureData:
        """Use scheduled departures for existing automations and leave predictions to the card."""
        if self.stop is None:
            raise TransitousError("The saved stop has no usable location. Find this stop again in Transitous")
        now = dt_util.utcnow()
        page = await schedule(self.hass, self.stop, now)
        trips = readings(page, self.line, self.operator)
        info = stop_info(self.stop)
        if ident := shared_boards(self.hass).boarding_id(self.stop):
            info["boarding_id"] = ident
        return ZTMDepartureData(trips, info, now.astimezone(WARSAW).date())


def stop_info(stop: Stop) -> dict[str, Any]:
    """Keep the original stop metadata keys used by sensors and map markers."""
    return {"nazwa_zespolu": stop.name, "szer_geo": str(stop.lat), "dlug_geo": str(stop.lon)}
