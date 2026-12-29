"""Vehicle observations and geographic calculations."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

GPS_ATTRIBUTION = "Miasto Stołeczne Warszawa (https://api.um.warszawa.pl/) · mkuran.pl"

POLL_EVERY = timedelta(seconds=30)  # how often the GPS feed is asked while a vehicle is wanted
MAX_AGE = timedelta(minutes=3)  # a position older than this is not shown (the median is ten seconds on a day)
WANTED_WITHIN = timedelta(minutes=15)  # a vehicle is followed when its departure is this near
Wanted = Callable[[], str | None]  # the line an entity wants a vehicle of now, or None


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    """The direction from the first place to the second in degrees from the north (0-359)."""
    phi1, phi2, delta = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(delta) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta)
    return round((math.degrees(math.atan2(y, x)) + 360) % 360) % 360


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """The distance in metres between two points on the Earth (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class Vehicle:
    """One position the GPS feed reported: the vehicle, the line and brigade it works, where it was and when."""

    number: str
    line: str
    brigade: str
    latitude: float
    longitude: float
    moment: datetime  # UTC
    trip_id: str | None = None  # exact service instance for GTFS-RT

    wheelchair: int = 0  # GTFS-RT VehicleDescriptor, 0 retains the timetable declaration

    attribution: str = GPS_ATTRIBUTION
    assignment_time: int | None = None  # earliest evidence for an indirect trip match
    upcoming_trips: tuple[str, ...] = ()  # explicitly assigned later trips, never the current direction
    disputed: bool = False  # never extend a position that first arrived with a competing match

    def age(self, now: datetime) -> timedelta:
        """How long ago the GPS feed saw it."""
        return now - self.moment
