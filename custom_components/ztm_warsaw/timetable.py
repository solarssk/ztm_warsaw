"""One scheduled timetable per boarding place for the sensors, calendar and setup."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any, ClassVar

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .board import Stop, shared_boards
from .models import WARSAW, ZTMDepartureData, ZTMDepartureDataReading
from .transitous import BoardPage, TransitousError


def window(now: datetime) -> tuple[datetime, datetime]:
    """Cover today and tomorrow in Warsaw, including both occurrences of a repeated hour."""
    start = datetime.combine(now.astimezone(WARSAW).date(), time.min, WARSAW)
    return start.astimezone(UTC), (start + timedelta(days=2)).astimezone(UTC)


async def schedule(hass: HomeAssistant, stop: Stop, now: datetime) -> BoardPage:
    """Request a whole window so a busy line cannot push a night line off the first page."""
    return await shared_boards(hass).timetable(hass, stop, *window(now))


def readings(page: BoardPage, line: str) -> list[ZTMDepartureDataReading]:
    """Keep actual instants and avoid inventing city route or brigade numbers."""
    seen = set()
    rows = []
    for dep in sorted(page.departures, key=lambda d: d.scheduled):
        key = (dep.trip_id, dep.scheduled)
        if dep.line != line or dep.cancelled or key in seen:
            continue
        seen.add(key)
        rows.append(ZTMDepartureDataReading(
            kierunek=dep.headsign, czas=dep.scheduled.astimezone(WARSAW).strftime("%H:%M:%S"),
            dt=dep.scheduled, trip_id=dep.trip_id, trasa="Not available", brygada="Not available",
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
    retired: ClassVar[bool] = False
    uses_token: ClassVar[bool] = False

    async def get(self) -> ZTMDepartureData:
        """Use scheduled departures for existing automations and leave predictions to the card."""
        if self.stop is None:
            raise TransitousError("Select the boarding place again")
        now = dt_util.utcnow()
        page = await schedule(self.hass, self.stop, now)
        return ZTMDepartureData(readings(page, self.line), stop_info(self.stop), now.astimezone(WARSAW).date())


def stop_info(stop: Stop) -> dict[str, Any]:
    """Keep the original stop metadata keys used by sensors and map markers."""
    return {"nazwa_zespolu": stop.name, "szer_geo": str(stop.lat), "dlug_geo": str(stop.lon)}
