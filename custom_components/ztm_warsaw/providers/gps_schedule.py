"""Link Warsaw service days and duties to exact IDs from the loaded Transitous board."""

from __future__ import annotations

import re
from copy import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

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


# Clock differences between depot and passenger origins on Warsaw night routes
# can reach 19 minutes. This bound only rejects evidence, it never selects the
# closest trip. The exact departure at a verified pole is required first.
_MAX_ORIGIN_GAP = 20
_WARSAW = ZoneInfo("Europe/Warsaw")
type Boardings = set[tuple[str, str, str, str, datetime]]
type Entry = tuple[str, str]


def _minutes(start: str) -> int:
    """Compare service clocks without wrapping midnight or dropping the service date."""
    return int(start[:2]) * 60 + int(start[3:5])


def _boarding_minute(day: str, scheduled: datetime) -> int | None:
    """Express a verified stop time on the same extended Warsaw clock as its trip."""
    local = scheduled.astimezone(_WARSAW)
    minute = local.hour * 60 + local.minute
    if local.strftime("%Y%m%d") == day:
        return minute
    if (local.date() - timedelta(days=1)).strftime("%Y%m%d") == day:
        return minute + 1440
    return None


class ZbiorkomRuns:
    """Resolve both position and first-stop reports against one immutable poll's evidence."""

    def __init__(self, schedule: Schedule, boardings: Boardings) -> None:
        """Require one consistent boarding duty across all verified poles for each trip."""
        self.exact = timetable(schedule)
        self._confirmed: dict[Run, tuple[str, int] | None] = {}
        self._groups: dict[tuple[str, str], list[Run]] = {}
        for line, key, destination, duty, scheduled in boardings:
            run = _run(key)
            if not run or run[0] != line or self.exact.get(run) != (key, destination):
                continue
            minute = _boarding_minute(run[1], scheduled)
            if minute is None or minute < _minutes(run[2]):
                continue
            self._groups.setdefault(run[:2], [])
            previous = self._confirmed.get(run, (duty, minute))
            if previous and previous[0] == duty:
                self._confirmed[run] = duty, min(previous[1], minute)
            else:
                self._confirmed[run] = None
        for scheduled_run in self.exact:
            if scheduled_run[:2] in self._groups:
                self._groups[scheduled_run[:2]].append(scheduled_run)

    def depot_candidate(self, run: Run, destination: str) -> str | None:
        """Nominate a single earlier start on the same duty. Route proof is still required."""
        line, day, start, duty = run
        if run in self.exact or not duty.isdecimal():
            return None
        candidates = [
            entry for (route, date, origin, brigade), entry in self.exact.items()
            if (route, date, brigade) == (line, day, duty)
            and 0 < _minutes(start) - _minutes(origin) <= _MAX_ORIGIN_GAP
        ]
        if len(candidates) != 1 or not (entry := candidates[0]) or entry[1] != destination:
            return None
        return entry[0]

    def idle_nights(self, now: float) -> set[str]:
        """Only consider daytime housekeeping for night routes with a known later run."""
        local = datetime.fromtimestamp(now, _WARSAW)
        if not 9 <= local.hour < 18:
            return set()
        # Leave a three-hour margin on both sides of any scheduled start, including
        # service clocks beyond midnight. A missing timetable cannot confirm a break.
        later: set[str] = set()
        near: set[str] = set()
        for line, day, start, _ in self.exact:
            if not re.fullmatch(r"N\d{2}", line, re.ASCII):
                continue
            minute = _boarding_minute(day, local)
            if minute is None:
                continue
            gap = _minutes(start) - minute
            if abs(gap) <= 180:
                near.add(line)
            elif gap > 0:
                later.add(line)
        return later - near

    def get(self, run: Run) -> Entry | None:
        """Keep exact and ambiguous keys authoritative. Never repair two conflicting fields."""
        if run in self.exact:
            return self.exact[run]
        line, day, start, duty = run
        group = self._groups.get((line, day))
        if not group or not re.fullmatch(r"[0-4]\d:[0-5]\d:00", start):
            return None
        minute = _minutes(start)
        matches = [
            key for key in group
            if (key[3] == duty or key[2] == start)
            and abs(_minutes(key[2]) - minute) <= _MAX_ORIGIN_GAP
        ]
        if len(matches) != 1:
            return None
        key = matches[0]
        confirmed = self._confirmed.get(key)
        if not confirmed or confirmed[0] != duty or minute > confirmed[1]:
            return None
        return self.exact[key]


def parse_mkuran(data: bytes, lines: set[str], now: float, schedule: Schedule) -> Snapshot:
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
    duties = frozenset((v.line, v.number, run[3]) for v in snapshot.positions
                       if v.trip_id and (run := _run(v.trip_id)))
    return replace(snapshot, positions=tuple(positions), duties=duties)
