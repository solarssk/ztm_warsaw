"""Join the two Warsaw GPS reports by vehicle and the local timetable by service and duty."""

from __future__ import annotations

import json
from collections import Counter
from copy import replace
from typing import NamedTuple

from .gps_schedule import Schedule, Timetable, timetable
from .gps_wire import MAX_AGE_SECONDS, Fields, InvalidFeed, Snapshot, _text, parse

POSITIONS = "https://api.zbiorkom.live/api6-open/warsaw/gtfsRealtime/default/vehiclePositions"
DUTIES = "https://api.zbiorkom.live/api6-open/warsaw/positions/20.35,51.85,21.65,52.65?agencies=default"
DUTY_LIMIT = 3 * 1024 * 1024
SOURCE = "Miasto Stołeczne Warszawa (https://api.um.warszawa.pl/) · Data: zbiorkom.live (https://zbiorkom.live/)"
MAX_SKEW = 30  # one GPS polling interval


class Report(NamedTuple):
    """Keep the live destination separate from the scheduled start in VehiclePositions."""

    line: str
    number: str
    duty: str
    destination: str
    stamp: int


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


def _resolve(
    trip: Fields, vehicle: Fields, stamp: int, reports: Reports, runs: Timetable,
) -> tuple[str, str | None, int | None]:
    """Fail closed at a turnaround or on conflicting reports without losing a line pin."""
    line = _text(trip, 5).upper()
    unmatched: tuple[str, None, None] = line, None, None
    try:
        report = reports.get(_text(vehicle, 1))
        if not report or report.line != line or report.number != _text(vehicle, 2):
            return unmatched
        if not report.duty or abs(report.stamp - stamp) > MAX_SKEW or trip.get(4, 0) != 0:
            return unmatched
        run = line, _text(trip, 3), _text(trip, 2), report.duty.lstrip("0") or "0"
    except InvalidFeed:
        return unmatched
    entry = runs.get(run)
    if not entry or entry[1] != report.destination:
        return unmatched
    return line, entry[0], report.stamp


def _inventory(
    snapshot: Snapshot, reports: Reports, lines: set[str],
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
    return frozenset(verified), frozenset(listed)


def parse_backup(data: bytes, duties: bytes | None, lines: set[str], now: float, schedule: Schedule) -> Snapshot:
    """Use the exact run for the map, distance and board. Duty failures leave fresh pins intact."""
    problem = None
    try:
        reports = _reports(duties, now) if duties is not None else {}
    except (ValueError, RecursionError):
        problem = "invalid or stale duty reports"
        reports = {}
    runs = timetable(schedule)

    def resolve(trip: Fields, vehicle: Fields, stamp: int) -> tuple[str, str | None, int | None]:
        """Resolve only against the two reports of this poll."""
        return _resolve(trip, vehicle, stamp, reports, runs)

    snapshot = parse(data, lines, now, resolve, SOURCE)
    verified, members = _inventory(snapshot, reports, lines)
    return replace(snapshot, assignment_error=problem, verified_lines=verified, reported_members=members)
