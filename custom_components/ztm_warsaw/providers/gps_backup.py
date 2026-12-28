"""Bind fresh Warsaw positions to local schedules only with corroborating trip updates."""

from __future__ import annotations

import re
from collections import Counter
from copy import replace
from typing import NamedTuple

from .gps_wire import MAX_AGE_SECONDS, Fields, InvalidFeed, Snapshot, StaleFeed, _bytes, _envelope, _fields, _text, parse

POSITIONS = "https://api.zbiorkom.live/api6-open/warsaw/gtfsRealtime/default/vehiclePositions"
UPDATES = "https://api.zbiorkom.live/api6-open/warsaw/gtfsRealtime/default/tripUpdates"
UPDATE_LIMIT = 3 * 1024 * 1024
SOURCE = "Miasto Stołeczne Warszawa (https://api.um.warszawa.pl/) · Data: zbiorkom.live (https://zbiorkom.live/)"
type Schedule = set[tuple[str, str]]
type Slot = tuple[str, str, str]  # line, service date, time at origin
_DATED = re.compile(r"(\d{4})-(\d\d)-(\d\d):([A-Za-z0-9-]+):[A-Za-z0-9]+:[A-Za-z0-9]+:([0-4]\d)([0-5]\d)")


class Assignment(NamedTuple):
    """Keep both vehicle identifiers and the provider's own trip and direction together."""

    vehicle: str
    number: str
    trip: str
    direction: int


def _assignment(trip: Fields, vehicle: Fields) -> tuple[Slot, Assignment]:
    """Accept only scheduled service with an explicit direction, service day and origin time."""
    direction = trip.get(6)
    if not isinstance(direction, int) or direction not in (0, 1) or trip.get(4, 0) != 0:
        raise InvalidFeed
    slot = _text(trip, 5).upper(), _text(trip, 3), _text(trip, 2)
    return slot, Assignment(_text(vehicle, 1), _text(vehicle, 2), _text(trip, 1), int(direction))


def _update(raw: bytes, now: float, lines: set[str]) -> tuple[Slot, Assignment, int] | None:
    """Read assignment evidence only. The separate stop board supplies predictions."""
    entity = dict(_fields(raw))
    if entity.get(2) or 3 not in entity:
        return None
    update = dict(_fields(_bytes(entity, 3), 512))
    stamp = update.get(4)
    if not isinstance(stamp, int) or not 0 <= now - stamp < MAX_AGE_SECONDS:
        return None
    trip = dict(_fields(_bytes(update, 1)))
    if _text(trip, 5).upper() not in lines:
        return None
    slot, assignment = _assignment(trip, dict(_fields(_bytes(update, 3))))
    return slot, assignment, stamp


def _updates(data: bytes, now: float, lines: set[str]) -> dict[Slot, tuple[Assignment, int]]:
    """Reject repeated starts and IDs before using either end of a timetable match."""
    stamp, rows = _envelope(data, now, UPDATE_LIMIT, 20000)
    unique: dict[Slot, tuple[Assignment, int]] = {}
    seen: set[Slot] = set()
    occurrences: Counter[str] = Counter()
    for raw in rows:
        try:
            item = _update(raw, now, lines)
        except InvalidFeed:
            continue
        if item:
            slot, assignment, observed = item
            occurrences[assignment.trip] += 1
            if slot in seen:
                unique.pop(slot, None)
            else:
                unique[slot] = assignment, min(stamp, observed)
                seen.add(slot)
    return {slot: pair for slot, pair in unique.items() if occurrences[pair[0].trip] == 1}


def _slot(key: str) -> Slot | None:
    """Check both date/time representations, preserving post-midnight service hours."""
    raw = key.rsplit("_", 1)[-1]
    match = _DATED.fullmatch(raw)
    if not match:
        return None
    year, month, day, line, hour, minute = match.groups()
    date = year + month + day
    if key != f"{date}_{hour}:{minute}_pl-Warszawa_{raw}":
        return None
    return line.upper(), date, f"{hour}:{minute}:00"


def _matches(
    schedule: Schedule, updates: dict[Slot, tuple[Assignment, int]],
) -> dict[Slot, tuple[Assignment, str, int]]:
    """Require a second start on the same duty towards the same destination.

    Direction codes need only agree within Zbiorkom. They are not portable
    across publishers. A departure at multiple configured stops counts once.
    """
    starts: dict[Slot, list[tuple[str, str]]] = {}
    for key, destination in schedule:
        slot = _slot(key)
        if slot is not None and slot in updates:
            starts.setdefault(slot, []).append((key, destination))
    later: dict[tuple[str, str, str, str, int], int] = {}
    result = {}
    for slot in sorted(starts, reverse=True):
        if len(starts[slot]) != 1:
            continue
        key, destination = starts[slot][0]
        assignment, stamp = updates[slot]
        duty = key.rsplit("_", 1)[-1].rsplit(":", 1)[0]
        group = duty, destination, assignment.vehicle, assignment.number, assignment.direction
        if group in later:
            result[slot] = assignment, key, min(stamp, later[group])
        later[group] = stamp
    return result


def parse_backup(data: bytes, updates: bytes | None, lines: set[str], now: float, schedule: Schedule) -> Snapshot:
    """Keep unassigned vehicles on the line map without guessing a departure or distance."""
    problem = None
    try:
        assignments = _updates(updates, now, lines) if updates is not None else {}
    except InvalidFeed as err:
        problem = str(err) if isinstance(err, StaleFeed) else "invalid trip updates"
        assignments = {}
    matches = _matches(schedule, assignments)

    def resolve(trip: Fields, vehicle: Fields) -> tuple[str, str | None, int | None]:
        """Only the live position's own trip may claim a corroborated departure."""
        line = _text(trip, 5).upper()
        try:
            slot, assignment = _assignment(trip, vehicle)
        except InvalidFeed:
            return line, None, None
        match = matches.get(slot)
        if match and match[0] == assignment:
            return line, match[1], match[2]
        return line, None, None

    snapshot = parse(data, lines, now, resolve, SOURCE)
    if problem:
        snapshot = replace(snapshot, assignment_error=problem)
    return snapshot
