"""Join the two Warsaw GPS reports by vehicle and the local timetable by service and duty."""

from __future__ import annotations

import json
import re
from collections import Counter
from copy import replace
from typing import NamedTuple

from .gps_schedule import ZbiorkomRuns, Boardings, Schedule
from .gps_wire import (
    MAX_AGE_SECONDS, Fields, InvalidFeed, Match, Snapshot, _bytes, _envelope, _fields, _text, parse_positions,
)

POSITIONS = "https://api.zbiorkom.live/api6-open/warsaw/gtfsRealtime/default/vehiclePositions,tripUpdates"
COMBINED_LIMIT = 4 * 1024 * 1024  # positions plus up to six trip updates per vehicle
DUTIES = "https://api.zbiorkom.live/api6-open/warsaw/positions/20.35,51.85,21.65,52.65?agencies=default"
DUTY_LIMIT = 3 * 1024 * 1024
SOURCE = "Miasto Stołeczne Warszawa (https://api.um.warszawa.pl/) · Data: zbiorkom.live (https://zbiorkom.live/)"
MAX_UPCOMING = 5
MAX_SKEW = 30  # one GPS polling interval


type StopTimes = tuple[tuple[int, str, int, int], ...]


def _stops(raw: object) -> StopTimes:
    """Require consecutive complete observations without rejecting the underlying fix."""
    if not isinstance(raw, list) or len(raw) not in (2, 3):
        return ()
    result: list[tuple[int, str, int, int]] = []
    for row in raw:
        match row:
            case {"sequence": seq, "name": str(name), "scheduledArrival": arrival, "scheduledDeparture": departure}:
                if any(type(n) is not int for n in (seq, arrival, departure)):
                    return ()
                if result and seq != result[-1][0] + 1:
                    return ()
                result.append((seq, name, arrival, departure))
            case _:
                return ()
    return tuple(result)


class Report(NamedTuple):
    """Keep the live destination separate from the scheduled start in VehiclePositions."""

    line: str
    number: str
    duty: str
    destination: str
    stamp: int
    stops: StopTimes


class DepotCheck(NamedTuple):
    """Carry a provisional match out of the parser for independent Transitous validation."""

    key: str
    report: Report
    start: str
    position_time: int


type Reports = dict[str, Report | None]


def _report(row: object, now: float) -> tuple[str, Report] | None:
    """Only a recent WTP bus or tram can contribute to the inventory."""
    match row:
        case {"vehicle": {"agency": "default", "type": ("0" | "3") as mode, "id": str(number)},
              "routeName": str(line), "timestamp": int(milliseconds), **metadata}:
            if not number or not line or not 0 <= now - milliseconds / 1000 < MAX_AGE_SECONDS:
                return None
            duty = metadata.get("brigade")
            destination = metadata.get("headsign")
            return f"{mode}:{number}", Report(
                line.upper(), number, duty if isinstance(duty, str) else "",
                destination if isinstance(destination, str) else "", milliseconds // 1000,
                _stops(metadata.get("upcomingStops")),
            )
    return None


def _reports(data: bytes, now: float) -> Reports:
    """Reject broken responses and withhold duplicate vehicles even across different lines."""
    payload = json.loads(data)
    if not isinstance(payload, dict) or not isinstance(rows := payload.get("positions"), list):
        raise InvalidFeed
    result: Reports = {}
    for row in rows:
        item = _report(row, now)
        if item:
            ident, report = item
            result[ident] = None if ident in result else report
    if not result:
        raise InvalidFeed
    return result


# The combined feed dates a vehicle position and its trip updates to the same observation.
type Updates = dict[tuple[str, str, int, str], set[tuple[str, str]]]


def _index_update(raw: bytes, reports: Reports, runs: ZbiorkomRuns, updates: Updates) -> None:
    """Accept an explicit first-stop assignment on the vehicle's duty, including 24:xx starts."""
    update = dict(_fields(raw))
    descriptor = dict(_fields(_bytes(update, 3)))
    ident = _text(descriptor, 1)
    report = reports.get(ident)
    stamp = update.get(4)
    if not report or not isinstance(stamp, int) or _text(descriptor, 2) != report.number:
        return
    trip = dict(_fields(_bytes(update, 1)))
    line = _text(trip, 5).upper()
    if line != report.line or trip.get(4, 0) != 0:
        return
    day, start = _text(trip, 3), _text(trip, 2)
    run = (line, day, start, report.duty.lstrip("0") or "0")
    entry = runs.get(run)
    if not entry:
        return
    stop = dict(_fields(_bytes(update, 2)))
    if stop.get(1) != 0 or stop.get(5, 0) != 0:
        return
    group = updates.setdefault((ident, line, stamp, day), set())
    if len(group) <= MAX_UPCOMING + 1:
        group.add((start, entry[0]))


def _split(entities: list[bytes], reports: Reports, runs: ZbiorkomRuns) -> tuple[list[bytes], Updates]:
    """Isolate optional trip updates from positions regardless of their order on the wire."""
    positions: list[bytes] = []
    updates: Updates = {}
    for raw in entities:
        try:
            entity = dict(_fields(raw))
            if 3 not in entity:
                positions.append(raw)
            elif not entity.get(2) and 4 not in entity:
                _index_update(_bytes(entity, 3), reports, runs, updates)
        except InvalidFeed:
            continue
    return positions, updates


def _resolve(
    trip: Fields, vehicle: Fields, stamp: int, reports: Reports, runs: ZbiorkomRuns, updates: Updates,
    checks: list[DepotCheck] | None,
) -> Match:
    """Fail closed at a turnaround or on conflicting reports without losing a line pin."""
    line = _text(trip, 5).upper()
    unmatched: Match = line, None, None, ()
    try:
        ident = _text(vehicle, 1)
        report = reports.get(ident)
        if not report or report.line != line or report.number != _text(vehicle, 2):
            return unmatched
        if not report.duty or abs(report.stamp - stamp) > MAX_SKEW or trip.get(4, 0) != 0:
            return unmatched
        day, start = _text(trip, 3), _text(trip, 2)
    except InvalidFeed:
        return unmatched
    if not re.fullmatch(r"[0-4]\d:[0-5]\d:[0-5]\d", start):
        return unmatched
    run = (line, day, start, report.duty.lstrip("0") or "0")
    entry = runs.get(run)
    if checks is not None and not entry and report.stops and ident.startswith("3:"):
        if key := runs.depot_candidate(run, report.destination):
            checks.append(DepotCheck(key, report, start, stamp))
    current = entry[0] if entry and entry[1] == report.destination else None
    later = updates.get((ident, line, stamp, day), set())
    return _assignments(report, current, start, later)


def _assignments(report: Report, current: str | None, start: str, later: set[tuple[str, str]]) -> Match:
    """Discard competing and oversized assignments before they reach map consumers."""
    # At most the current trip and five following runs belong to one observation.
    upcoming = tuple(key for time, key in sorted(later) if time > start)
    # Different starts must never claim a single boarding, even on the same bus.
    if current in upcoming:
        current = None
        upcoming = ()
    if len(set(upcoming)) != len(upcoming) or len(upcoming) > MAX_UPCOMING or len(later) > MAX_UPCOMING + 1:
        upcoming = ()
    return report.line, current, report.stamp if current or upcoming else None, upcoming


def _day_service(city: set[tuple[str, str]], reports: Reports) -> bool:
    """Require two different daytime bus routes in both feeds and no night service in either."""
    listed = {(r.line, r.number) for r in reports.values() if r}
    if any(line.startswith("N") for line, _ in city | listed):
        return False
    return len({line for line, _ in city & listed if re.fullmatch(r"\d{3}", line, re.ASCII)}) >= 2


def _inventory(
    snapshot: Snapshot, reports: Reports, lines: set[str], city: set[tuple[str, str]], idle: set[str],
) -> tuple[frozenset[str], frozenset[tuple[str, str]]]:
    """Require every GPS pin in the duty list and protect buses between trips as well."""
    if None in reports.values():
        return frozenset(), frozenset()
    observed = Counter((v.line, v.number) for v in snapshot.positions)
    listed = Counter((r.line, r.number) for r in reports.values() if r and r.line in lines)
    verified = {vehicle.line for vehicle in snapshot.positions}
    for key, count in (observed | listed).items():
        if count != 1 or key not in listed:
            verified.discard(key[0])
    if idle and _day_service(city, reports):
        verified.update(lines & idle)
    return frozenset(verified), frozenset(listed)


def parse_zbiorkom(
    data: bytes, duties: bytes | None, lines: set[str], now: float, schedule: Schedule, boardings: Boardings | None = None,
    checks: list[DepotCheck] | None = None,
) -> Snapshot:
    """Use the exact run for the map, distance and board. Duty failures leave fresh pins intact."""
    problem = None
    try:
        reports = _reports(duties, now) if duties is not None else {}
    except (ValueError, RecursionError):
        problem = "invalid or stale duty reports"
        reports = {}
    runs = ZbiorkomRuns(schedule, boardings or set())

    timestamp, entities = _envelope(data, now, COMBINED_LIMIT, 32000)
    positions, updates = _split(entities, reports, runs)

    idle = runs.idle_nights(now) & lines
    city: set[tuple[str, str]] = set()

    def resolve(trip: Fields, vehicle: Fields, stamp: int) -> Match:
        """Resolve only against the two reports of this poll."""
        match = _resolve(trip, vehicle, stamp, reports, runs, updates, checks)
        if idle:
            city.add((match[0], _text(vehicle, 2)))
        return match

    snapshot = parse_positions(timestamp, positions, lines, now, resolve, SOURCE)
    verified, members = _inventory(snapshot, reports, lines, city, idle)
    fresh = [r for r in reports.values() if r]
    return replace(
        snapshot, assignment_error=problem, verified_lines=verified, reported_members=members,
        elsewhere=snapshot.elsewhere.union(r.number for r in fresh if r.line not in lines),
        duties=frozenset((r.line, r.number, r.duty) for r in fresh if r.line in lines and r.duty),
    )
