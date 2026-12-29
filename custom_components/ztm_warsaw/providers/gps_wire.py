"""Read the Warsaw VehiclePositions snapshot without a static GTFS database.

Only the GTFS-RT fields needed for a position are decoded. Wire types 0, 1, 2
and 5 have bounded lengths. No recursion, groups, compression or schema imports.
See https://gtfs.org/documentation/realtime/reference/#message-vehicleposition
"""

from __future__ import annotations

import re
import struct
from collections.abc import Callable, Iterator
from copy import replace
from dataclasses import dataclass
from datetime import UTC, datetime

from .vehicles import GPS_ATTRIBUTION, Vehicle

MAX_BYTES = 1_048_576
MAX_AGE_SECONDS = 90
type Fields = dict[int, bytes | int]
type Match = tuple[str, str | None, int | None, tuple[str, ...]]
type Resolver = Callable[[Fields, Fields, int], Match]


class InvalidFeed(ValueError):
    """Stop parsing an unsafe or structurally invalid snapshot."""


class StaleFeed(InvalidFeed):
    """Report the age of a complete but expired feed without exposing any vehicle data."""

    def __init__(self, age: int, *, observation: bool = False) -> None:
        """Keep the age for diagnostics without trusting provider-supplied text."""
        self.age = age
        subject = "newest position" if observation else "snapshot"
        super().__init__(f"{subject} is {age}s old (limit {MAX_AGE_SECONDS}s)")


def _varint(data: bytes, offset: int) -> tuple[int, int]:
    """Accept only a terminated unsigned 64-bit protobuf integer."""
    value = 0
    for shift in range(0, 64, 7):
        if offset >= len(data):
            raise InvalidFeed
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128 and value.bit_length() <= 64:
            return value, offset
    raise InvalidFeed


def _fields(data: bytes, limit: int = 64) -> Iterator[tuple[int, bytes | int]]:
    """Walk one message, bounding both its field count and each slice."""
    offset = 0
    while offset < len(data):
        tag, offset = _varint(data, offset)
        number, wire = divmod(tag, 8)
        limit -= 1
        if not 0 < number < 2**29 or limit < 0:
            raise InvalidFeed
        if wire == 0:
            value, offset = _varint(data, offset)
            yield number, value
            continue
        if wire == 2:
            size, offset = _varint(data, offset)
        else:
            size = {1: 8, 5: 4}.get(wire, -1)
        if size < 0 or offset + size > len(data):
            raise InvalidFeed
        yield number, data[offset:offset + size]
        offset += size


def _bytes(fields: Fields, key: int) -> bytes:
    """Reject a number where the provider should have sent bytes."""
    value = fields.get(key, b"")
    if not isinstance(value, bytes):
        raise InvalidFeed
    return value


def _coordinate(fields: Fields, key: int) -> float:
    """Read an IEEE 754 little-endian GPS coordinate."""
    raw = _bytes(fields, key)
    if len(raw) != 4:
        raise InvalidFeed
    return float(struct.unpack("<f", raw)[0])


def _text(fields: Fields, key: int) -> str:
    """Restrict identifiers used in entities and trip matching to short ASCII tokens."""
    raw = _bytes(fields, key)
    if not re.fullmatch(rb"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", raw):
        raise InvalidFeed
    return raw.decode("ascii")


def _trip(fields: Fields) -> tuple[str, str | None]:
    """Recover the line and exact MOTIS key from mkuran's dated Warsaw trip ID."""
    raw = _text(fields, 1)
    match = re.fullmatch(r"(\d{4}-\d\d-\d\d):([A-Za-z0-9-]+):[A-Za-z0-9]+:[A-Za-z0-9]+:(\d\d)([0-5]\d)", raw)
    if not match or fields.get(4, 0) != 0:
        raise InvalidFeed
    day, line, hour, minute = match.groups()
    date = day.replace("-", "")
    start = f"{hour}:{minute}:00".encode()
    if fields.get(3) != date.encode() or fields.get(2, start) != start:
        return line.upper(), None
    # Keep 24:xx and later on the original service day, including the full duty ID.
    return line.upper(), f"{date}_{hour}:{minute}_pl-Warszawa_{raw}"


def _assignment(fields: Fields) -> tuple[str, str | None]:
    """Keep explicit route evidence for the map and fleet even when a trip cannot be confirmed."""
    route = _text(fields, 5).upper() if 5 in fields else None
    try:
        line, trip = _trip(fields)
    except InvalidFeed:
        if route is None:
            raise
        return route, None
    if route is not None and route != line:
        return route, None
    return line, trip


def _position(raw: bytes, now: float, attribution: str, resolve: Resolver | None) -> Vehicle | None:
    """Ignore deleted, unassigned, stale, future and out-of-area observations."""
    entity = dict(_fields(raw))
    if entity.get(2) or 4 not in entity:
        return None
    vehicle = dict(_fields(_bytes(entity, 4)))
    stamp = vehicle.get(5)
    if not isinstance(stamp, int) or stamp > now or 1 not in vehicle:
        return None
    if now - stamp >= MAX_AGE_SECONDS:
        raise StaleFeed(int(now - stamp), observation=True)
    journey = dict(_fields(_bytes(vehicle, 1)))
    pos = dict(_fields(_bytes(vehicle, 2)))
    lat, lon = _coordinate(pos, 1), _coordinate(pos, 2)
    if not (51.85 <= lat <= 52.65 and 20.35 <= lon <= 21.65):
        return None
    descriptor = dict(_fields(_bytes(vehicle, 8)))
    number = _text(descriptor, 2)
    access = descriptor.get(4, 0)
    if access not in (0, 1, 2, 3):
        raise InvalidFeed
    evidence = None
    upcoming: tuple[str, ...] = ()
    if resolve is None:
        line, trip = _assignment(journey)
    else:
        line, trip, evidence, upcoming = resolve(journey, descriptor, stamp)
    return Vehicle(number, line, "", lat, lon, datetime.fromtimestamp(stamp, UTC), trip, int(access), attribution, evidence, upcoming)


@dataclass(frozen=True)
class Snapshot:
    """One full feed, with counts for diagnostics and only requested lines in memory."""

    timestamp: int
    received: int
    usable: int
    positions: tuple[Vehicle, ...]
    assignment_error: str | None = None
    verified_lines: frozenset[str] = frozenset()
    reported_members: frozenset[tuple[str, str]] = frozenset()
    # Conflict evidence only. Never publish these as positions or registry membership.
    elsewhere: frozenset[str] = frozenset()
    duties: frozenset[tuple[str, str, str]] = frozenset()  # line, number, duty


def _header(raw: bytes, now: float) -> int:
    """Reject expired snapshots and incremental updates, which would need a different cache."""
    fields = dict(_fields(raw))
    stamp = fields.get(3)
    if _bytes(fields, 1) not in (b"1.0", b"2.0") or fields.get(2, 0) != 0:
        raise InvalidFeed
    if not isinstance(stamp, int) or stamp > now:
        raise InvalidFeed
    if now - stamp >= MAX_AGE_SECONDS:
        raise StaleFeed(int(now - stamp))
    return stamp


def _envelope(data: bytes, now: float, limit: int = MAX_BYTES, count: int = 10000) -> tuple[int, list[bytes]]:
    """Validate a single full feed header before decoding individual positions."""
    if len(data) > limit:
        raise InvalidFeed
    timestamp = None
    entities = []
    for key, raw in _fields(data, count + 1):
        if key == 1 and isinstance(raw, bytes) and timestamp is None:
            timestamp = _header(raw, now)
        elif key == 2 and isinstance(raw, bytes):
            entities.append(raw)
        else:
            raise InvalidFeed
    if timestamp is None:
        raise InvalidFeed
    return timestamp, entities


def parse(data: bytes, lines: set[str], now: float) -> Snapshot:
    """A full mkuran.pl snapshot covers the requested lines without a separate duty report."""
    timestamp, entities = _envelope(data, now)
    snapshot = parse_positions(timestamp, entities, lines, now, None, GPS_ATTRIBUTION)
    return replace(snapshot, verified_lines=frozenset(lines))


def parse_positions(
    timestamp: int, entities: list[bytes], lines: set[str], now: float, resolve: Resolver | None, source: str,
) -> Snapshot:
    """Count only position entities so trip updates cannot certify a fleet snapshot."""
    attribution = f"{source} · {datetime.fromtimestamp(timestamp, UTC).isoformat()} · HA {datetime.fromtimestamp(int(now), UTC).isoformat()}"
    usable = 0
    expired: list[int] = []
    positions = []
    elsewhere = set()
    for raw in entities:
        try:
            vehicle = _position(raw, now, attribution, resolve)
        except StaleFeed as err:
            expired.append(err.age)
            continue
        except InvalidFeed:
            continue
        if vehicle:
            usable += 1
            if vehicle.line in lines:
                positions.append(vehicle)
            else:
                elsewhere.add(vehicle.number)
    if entities and not usable:
        if expired:
            raise StaleFeed(min(expired), observation=True)
        raise InvalidFeed
    return Snapshot(timestamp, len(entities), usable, tuple(positions), elsewhere=frozenset(elsewhere))
