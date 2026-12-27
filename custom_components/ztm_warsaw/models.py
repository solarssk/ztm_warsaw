"""Departure instants and calendar boundaries in Warsaw."""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo


WARSAW = ZoneInfo("Europe/Warsaw")

def next_warsaw_midnight(after: datetime) -> datetime:
    """The first second of the next day in Warsaw after ``after``, in UTC (when 'today' turns into 'yesterday')."""
    local = after.astimezone(WARSAW)
    return datetime.combine(local.date() + timedelta(days=1), time(0, 0, 1), WARSAW).astimezone(timezone.utc)


@dataclass
class ZTMDepartureDataReading:
    """A departure with an absolute timestamp and optional service identifiers."""

    kierunek: str = field(default="unknown")
    czas: Optional[str] = field(default=None)
    dt: Optional[datetime] = field(default=None)  # the moment it departs (UTC); None when the reading has no usable time

    trip_id: str | None = None  # Transitous only, kept in memory for GPS matching
    route_id: str | None = None
    agency_name: str | None = None
    mode: str | None = None
    wheelchair_confirmed: bool = False

    @property
    def moment(self) -> datetime:
        """The moment it departs, for the code that works on the departures of a timetable (all of which have one: see ``known``);
        ValueError for a reading without one."""
        if self.dt is None:
            raise ValueError("this reading has no usable time")
        return self.dt

@dataclass
class ZTMDepartureData:
    """Scheduled departures and public metadata for one boarding place."""

    departures: list[ZTMDepartureDataReading]
    stop_info: Optional[dict[str, Any]] = field(default_factory=dict)
    service_date: Optional[date] = None  # the service day of the answer; None only in tests that do not care
