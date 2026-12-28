"""Link Warsaw service days and duties to exact IDs from the loaded Transitous board."""

from __future__ import annotations

import re
from copy import replace

from .gps_wire import Snapshot, parse

type Schedule = set[tuple[str, str]]
type Run = tuple[str, str, str, str]  # line, service day, start, duty
type Timetable = dict[Run, tuple[str, str] | None]
_DATED = re.compile(
    r"(\d{8})_([0-4]\d):([0-5]\d)_pl-Warszawa_"
    r"(\d{4}-\d\d-\d\d):([A-Za-z0-9-]+):[A-Za-z0-9]+:([A-Za-z0-9]+):([0-4]\d)([0-5]\d)"
)


def _run(key: str) -> Run | None:
    """Keep 24:xx on its service day. A 12:44:45 origin has a 12:44 prefix and a 1245 duty start."""
    match = _DATED.fullmatch(key)
    if not match:
        return None
    date, hour, minute, day, line, duty, hh, mm = match.groups()
    delta = (int(hh) - int(hour)) * 60 + int(mm) - int(minute)
    if day.replace("-", "") != date or delta not in (0, 1):
        return None
    return line.upper(), date, f"{hh}:{mm}:00", duty.lstrip("0") or "0"


def timetable(schedule: Schedule) -> Timetable:
    """Never let an ambiguous run or destination win by insertion order."""
    result: Timetable = {}
    for key, destination in schedule:
        run = _run(key)
        if run is not None:
            result[run] = None if run in result else (key, destination)
    return result


def parse_primary(data: bytes, lines: set[str], now: float, schedule: Schedule) -> Snapshot:
    """Use the exact published prefix only when the complete dated trip ID agrees."""
    snapshot = parse(data, lines, now)
    aliases: dict[str, str | None] = {}
    for key, _ in schedule:
        if _run(key) is None:
            continue
        raw = key.rsplit("_", 1)[1]
        aliases[raw] = key if aliases.get(raw, key) == key else None
    positions = []
    for vehicle in snapshot.positions:
        if vehicle.trip_id:
            raw = vehicle.trip_id.rsplit("_", 1)[1]
            vehicle = replace(vehicle, trip_id=aliases.get(raw, vehicle.trip_id))
        positions.append(vehicle)
    return replace(snapshot, positions=tuple(positions))
