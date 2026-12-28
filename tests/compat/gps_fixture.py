"""Offline Warsaw GTFS-RT messages shared by native Core and unit tests."""

import json
import struct
from datetime import UTC, datetime

NOW = datetime(2026, 12, 23, 12, tzinfo=UTC)
STAMP = int(NOW.timestamp())
TRIP = "20261223_12:45_pl-Warszawa_2026-12-23:151:PcS:1:1245"


def _int(value):
    """Build unsigned protobuf integers for synthetic data."""
    data = bytearray()
    while value > 127:
        data.append((value & 127) | 128)
        value >>= 7
    return bytes(data) + bytes([value])


def _field(key, data):
    """Encode the three wire types used by the position fixture."""
    if isinstance(data, int):
        return _int(key << 3) + _int(data)
    if isinstance(data, float):
        return _int(key << 3 | 5) + struct.pack("<f", data)
    return _int(key << 3 | 2) + _int(len(data)) + data


def _header(stamp=STAMP, incremental=0):
    """Describe a full replacement by default."""
    return _field(1, _field(1, b"2.0") + _field(2, incremental) + _field(3, stamp))


def _event(number=b"TEST", stamp=STAMP, line=b"151", lat=52.23, start=b"1245", access=0, day=b"20261223", duty=b"1", relationship=0,
           *, extra_fields=b""):
    """Build a compact VehiclePosition using public field numbers only."""
    raw = b":".join((b"2026-12-23", line, b"PcS", duty, start))
    trip = _field(1, raw) + _field(3, day) + _field(4, relationship) + extra_fields
    pos = _field(1, lat) + _field(2, 21.01)
    vehicle = _field(1, trip) + _field(2, pos) + _field(5, stamp) + _field(8, _field(2, number) + _field(4, access))
    return _field(2, _field(1, number) + _field(4, vehicle))


LATER = TRIP.replace("12:45", "14:00").replace("1245", "1400")


def _assignment(*, start=b"12:45:00", key=b"first", number=b"TEST", vehicle=b"3:TEST",
                direction=0, stamp=STAMP, line=b"151", relationship=0, lat=52.23):
    """Keep the opaque trip token separate from the vehicle identifier."""
    trip = (_field(1, key) + _field(2, start) + _field(3, b"20261223")
            + _field(4, relationship) + _field(5, line) + _field(6, direction))
    descriptor = _field(1, vehicle) + _field(2, number)
    coords = _field(1, lat) + _field(2, 21.01)
    return _field(2, _field(4, _field(1, trip) + _field(2, coords) + _field(5, stamp) + _field(8, descriptor)))


def _report(number="TEST", *, stamp=STAMP, mode="3", **kwargs):
    """Report a fresh bus on the test duty, with independent vehicle and direction fields."""
    return {"vehicle": {"id": number, "type": mode, "agency": "default"}, "timestamp": stamp * 1000,
            "brigade": "1", "headsign": "Centre", "routeName": "151", **kwargs}


def _fleet(*reports):
    """Keep the live duty snapshot independent of the GTFS-RT position."""
    return json.dumps({"positions": reports}).encode()
