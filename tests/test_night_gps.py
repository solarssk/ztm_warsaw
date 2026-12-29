"""Replay overnight origin and duty discrepancies without contacting a transport service."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.ztm_warsaw import board, gps
from custom_components.ztm_warsaw.providers import gps_backup, predictions, transitous
from tests.compat.gps_fixture import STAMP, _assignment, _field, _fleet, _header, _report


# Service clocks and duty mismatches observed on 28/29 December. The date,
# boarding place, destination, coordinates and vehicle in each replay are synthetic.
# Line, timetable start, timetable duty, Zbiorkom start, independently confirmed duty.
CASES = [
    ("N02", "23:02", "4", "23:16", "4"),
    ("N03", "23:55", "3", "24:02", "3"),
    ("N25", "27:15", "193", "27:08", "193"),
    ("N25", "26:15", "1", "26:08", "1"),
    ("N31", "27:45", "166", "27:43", "166"),
    ("N31", "28:45", "168", "28:43", "168"),
    ("N31", "25:45", "169", "25:43", "169"),
    ("N31", "23:15", "264", "23:13", "264"),
    ("N31", "26:45", "264", "26:43", "264"),
    ("N31", "23:45", "265", "23:43", "265"),
    ("N31", "24:45", "267", "24:43", "267"),
    ("N31", "28:15", "267", "28:13", "267"),
    ("N32", "28:13", "205", "28:10", "205"),
    ("N32", "26:43", "206", "26:40", "206"),
    ("N32", "25:13", "208", "25:10", "208"),
    ("N32", "27:43", "237", "27:40", "237"),
    ("N32", "25:43", "239", "25:40", "239"),
    ("N32", "24:13", "280", "24:10", "280"),
    ("N32", "26:13", "281", "26:10", "281"),
    ("N32", "28:43", "282", "28:40", "282"),
    ("N32", "27:13", "283", "27:10", "283"),
    ("N32", "24:43", "284", "24:40", "284"),
    ("N33", "22:54", "171", "22:51", "171"),
    ("N33", "26:15", "171", "26:11", "171"),
    ("N33", "27:45", "171", "27:41", "171"),
    ("N33", "23:54", "172", "23:49", "172"),
    ("N33", "27:15", "172", "27:11", "172"),
    ("N33", "28:45", "172", "28:41", "172"),
    ("N33", "23:24", "173", "23:21", "173"),
    ("N33", "24:15", "173", "24:11", "173"),
    ("N33", "28:15", "173", "28:11", "173"),
    ("N33", "25:15", "174", "25:11", "174"),
    ("N34", "23:45", "257", "23:45", "157"),
    ("N34", "24:52", "257", "24:52", "157"),
    ("N34", "26:45", "257", "26:45", "157"),
    ("N34", "27:52", "257", "27:52", "157"),
    ("N36", "25:45", "257", "25:45", "157"),
    ("N36", "26:14", "257", "26:14", "157"),
    ("N41", "22:51", "181", "23:10", "181"),
    ("N45", "26:45", "191", "26:38", "191"),
    ("N45", "25:45", "1", "25:38", "1"),
    ("N45", "27:45", "1", "27:38", "1"),
    ("N45", "24:45", "295", "24:38", "295"),
    ("N64", "23:38", "134", "23:36", "134"),
    ("N81", "25:15", "168", "25:13", "168"),
    ("N81", "27:15", "265", "27:13", "265"),
    ("N81", "26:15", "270", "26:13", "270"),
    ("N83", "23:45", "171", "23:41", "171"),
    ("N83", "24:45", "172", "24:41", "172"),
    ("N83", "25:45", "173", "25:41", "173"),
    ("N83", "26:45", "174", "26:41", "174"),
    ("N86", "28:45", "257", "28:45", "157"),
    ("N95", "25:15", "194", "25:08", "194"),
]
MIDNIGHT = datetime(2026, 12, 22, 23, tzinfo=UTC)


def _key(line, start, duty):
    """Keep 24:xx and later attached to the original service date."""
    return f"20261223_{start}_pl-Warszawa_2026-12-23:{line}:PcS:{duty}:{start.replace(':', '')}"


def _pole(line, key, duty, when):
    """Build the same scheduled boarding on two independent boards with no live forecast."""
    item = transitous.Departure("pl-Warszawa_test", key, line, "Centre", when, None, False, mode="BUS")
    page = transitous.BoardPage((item,), None)
    row = {
        "trip": {"route": {"agency": "default", "type": 3, "name": line}, "headsign": "Centre", "brigade": duty},
        "scheduledDeparture": int(when.timestamp() * 1000), "isRealtime": False, "isCancelled": False,
    }
    return page, row


def _upcoming(line, start):
    """Add an explicit later assignment with the same observation time and first stop."""
    trip = _field(2, start) + _field(3, b"20261223") + _field(5, line)
    vehicle = _field(1, b"3:TEST") + _field(2, b"TEST")
    update = _field(1, trip) + _field(2, _field(1, 0)) + _field(3, vehicle) + _field(4, STAMP)
    return _field(2, _field(3, update))


@pytest.mark.parametrize("line,origin,duty,reported,confirmed", CASES)
def test_current_and_explicit_later_assignments_at_verified_pole(line, origin, duty, reported, confirmed):
    key = _key(line, origin, duty)
    start = (reported + ":00").encode()
    latest = max(origin, reported)
    when = MIDNIGHT + timedelta(hours=int(latest[:2]), minutes=int(latest[3:]) + 3)
    page, row = _pole(line, key, confirmed, when)
    item, = predictions.merge(page, {"departures": [row]}).departures
    assert item.boarding_duty == confirmed
    assert not item.from_zbiorkom
    boardings = {(item.line, item.trip_id, item.headsign, item.boarding_duty, item.scheduled)}
    schedule = {(key, item.headsign)}
    route = line.lower().encode()
    fleet = _fleet(_report(routeName=line, brigade="0" + confirmed))
    raw = _header() + _assignment(line=route, start=start)
    unverified, = gps_backup.parse_zbiorkom(raw, fleet, {line}, STAMP, schedule).positions
    assert unverified.trip_id is None
    current, = gps_backup.parse_zbiorkom(raw, fleet, {line}, STAMP, schedule, boardings).positions
    assert (current.trip_id, current.assignment_time) == (key, STAMP)
    earlier = _header() + _assignment(line=route, start=b"21:00:00")
    future, = gps_backup.parse_zbiorkom(earlier + _upcoming(route, start), fleet, {line}, STAMP, schedule, boardings).positions
    assert future.trip_id is None
    assert future.upcoming_trips == (key,)


@pytest.mark.parametrize("problem", [
    "cancelled", "wrong time", "duplicate", "wrong mode", "wrong direction", "invalid duty", "non-ASCII duty", "day bus",
])
def test_unverified_boarding_is_never_gps_evidence(problem):
    line = "176" if problem == "day bus" else "N64"
    page, row = _pole(line, _key(line, "23:38", "134"), "134", MIDNIGHT + timedelta(days=1))
    if problem == "cancelled":
        row["isCancelled"] = True
    if problem == "wrong time":
        row["scheduledDeparture"] += 1000
    if problem == "wrong mode":
        row["trip"]["route"]["type"] = 0
    if problem == "wrong direction":
        row["trip"]["headsign"] = "Depot"
    if problem == "invalid duty":
        row["trip"]["brigade"] = "?"
    if problem == "non-ASCII duty":
        row["trip"]["brigade"] = "１３４"
    result = predictions.merge(page, {"departures": [row, row] if problem == "duplicate" else [row]})
    assert result.departures[0].boarding_duty is None


def test_conflicting_duties_and_nearby_runs_do_not_pick_the_nearest_vehicle():
    key = _key("N64", "23:38", "134")
    at = MIDNIGHT + timedelta(days=1)
    confirmation = ("N64", key, "Centre", "134", at)
    schedule = {(key, "Centre")}
    fleet = _fleet(_report(routeName="N64", brigade="134"))
    position = _header() + _assignment(line=b"n64", start=b"23:36:00")
    other = _key("N64", "23:55", "134")
    for boardings, trips in [
        ({confirmation, ("N64", key, "Centre", "135", at)}, schedule),
        ({confirmation}, schedule | {(other, "Centre")}),
        ({("N64", key, "Other", "134", at)}, schedule),
        ({("N64", key, "Centre", "134", at + timedelta(days=1))}, schedule),
        ({("N64", key, "Centre", "134", at - timedelta(hours=1))}, schedule),
        ({("N64", key, "Centre", "137", at)}, schedule),
    ]:
        bus, = gps_backup.parse_zbiorkom(position, fleet, {"N64"}, STAMP, trips, boardings).positions
        assert bus.trip_id is None
        assert bus.number == "TEST"


def test_reject_out_of_window_and_multiple_starts_for_one_departure():
    key = _key("N64", "23:38", "134")
    at = MIDNIGHT + timedelta(hours=23, minutes=42)
    boardings = {("N64", key, "Centre", "134", at)}
    fleet = _fleet(_report(routeName="N64", brigade="134"))
    first = _upcoming(b"n64", b"23:36:00")
    second = _upcoming(b"n64", b"23:37:00")
    for start, updates in [
        (b"23:17:00", b""), (b"23:43:00", b""), (b"23:36:00", second),
        (b"22:00:00", first + second), (b"23:36:10", b""),
    ]:
        raw = _header() + _assignment(line=b"n64", start=start) + updates
        bus, = gps_backup.parse_zbiorkom(raw, fleet, {"N64"}, STAMP, {(key, "Centre")}, boardings).positions
        assert bus.trip_id is None
        assert not bus.upcoming_trips


@pytest.mark.parametrize("line,origin,duty,reported,confirmed", CASES)
async def test_cold_start_and_board_expiry_without_dashboard(monkeypatch, line, origin, duty, reported, confirmed):
    key = _key(line, origin, duty)
    latest = max(origin, reported)
    when = MIDNIGHT + timedelta(hours=int(latest[:2]), minutes=int(latest[3:]) + 3)
    page, row = _pole(line, key, confirmed, when)
    stop = board.Stop(52.23, 21.01, "Test", "01", False)
    boards = board.Boards()
    hass = MagicMock(data={board.BOARDS_KEY: boards})
    hass.async_add_executor_job = asyncio.to_thread
    coordinator = MagicMock(line=line, walking_minutes=0)
    coordinator.known.return_value = [SimpleNamespace(dt=when, trip_id=key, kierunek="Centre")]
    unit = {"coordinator": coordinator, "client": SimpleNamespace(stop=stop)}
    entry = SimpleNamespace(runtime_data=unit, options={"gps_map": True})
    hass.config_entries.async_entries.return_value = [entry]
    elapsed = 0
    monkeypatch.setattr(board, "monotonic", lambda: elapsed)
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: when - timedelta(minutes=5) + timedelta(seconds=elapsed))
    monkeypatch.setattr(boards, "_resolve", AsyncMock(return_value="pl-Warszawa_test"))
    monkeypatch.setattr(boards, "_forecast_pole", AsyncMock(return_value="test-01"))
    live = AsyncMock(return_value=page)
    monkeypatch.setattr(board.api, "async_board", live)
    forecast = AsyncMock(return_value={"departures": [row]})
    monkeypatch.setattr(board.api, "_request", forecast)

    async def download(_hass, url, _limit):
        """Keep position and duty evidence fresh across the live board boundary."""
        stamp = int(gps.dt_util.utcnow().timestamp())
        if url == gps.POSITIONS:
            return _header(stamp) + _assignment(line=line.encode(), start=(reported + ":00").encode(), stamp=stamp)
        return _fleet(_report(routeName=line, brigade=confirmed, stamp=stamp))

    monkeypatch.setattr(gps, "_download", download)
    for elapsed in (0, 59, 60, 61):
        bus, = (await gps.fetch(hass, {line})).positions
        assert bus.trip_id == key
    assert live.await_count == forecast.await_count == 2
    elapsed = 120
    live.side_effect = board.api.TransitousError("offline")
    bus, = (await gps.fetch(hass, {line})).positions
    assert bus.trip_id is None


async def test_six_hours_without_cards_restart_and_timeout(monkeypatch):
    stop = board.Stop(52.23, 21.01, "Test", "01", False)
    hass = MagicMock(data={})
    coordinator = MagicMock(line="N64", walking_minutes=5)
    unit = {"coordinator": coordinator, "client": SimpleNamespace(stop=stop)}
    entry = SimpleNamespace(runtime_data={"units": {"a": unit, "b": unit}}, options={"gps_distance": True})
    hass.config_entries.async_entries.return_value = [entry]
    elapsed = 0
    monkeypatch.setattr(board, "monotonic", lambda: elapsed)
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: MIDNIGHT + timedelta(days=1, seconds=elapsed))
    monkeypatch.setattr(board.Boards, "_resolve", AsyncMock(return_value="pl-Warszawa_test"))
    monkeypatch.setattr(board.Boards, "_forecast_pole", AsyncMock(return_value="test-01"))
    live, forecast = AsyncMock(), AsyncMock()
    monkeypatch.setattr(board.api, "async_board", live)
    monkeypatch.setattr(board.api, "_request", forecast)
    boards = board.Boards()
    for elapsed in range(0, 6 * 3600, 30):
        if elapsed == 10830:
            boards = board.Boards()
        hour, minute = divmod(1440 + (elapsed // 1200) * 20, 60)
        key = _key("N64", f"{hour}:{minute:02}", "135")
        when = MIDNIGHT + timedelta(days=1, seconds=(elapsed // 1200 + 1) * 1200)
        coordinator.known.return_value = [SimpleNamespace(dt=when, trip_id=key, kierunek="Centre")]
        page, row = _pole("N64", key, "135", when)
        next_hour, next_minute = divmod(hour * 60 + minute + 20, 60)
        following = _key("N64", f"{next_hour}:{next_minute:02}", "135")
        later, next_row = _pole("N64", following, "135", when + timedelta(minutes=20))
        live.return_value = transitous.BoardPage(page.departures + later.departures, None)
        forecast.return_value = {"departures": [row, next_row]}
        await gps._refresh_night_stops(hass, boards, {"N64"})
        assert ("N64", key, "Centre", "135", when) in boards.night_boardings({"N64"})
        assert not boards._locks
        assert len(boards._pages) == 1
    assert live.await_count == forecast.await_count == 361
    elapsed += 60
    live.side_effect = TimeoutError
    await gps._refresh_night_stops(hass, boards, {"N64"})
    assert not boards.night_boardings({"N64"})
    assert not boards._locks
    entry.options.clear()
    await gps._refresh_night_stops(hass, boards, {"N64"})
    assert live.await_count == 362
