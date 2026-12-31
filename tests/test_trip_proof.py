"""Exercise supplemental GPS and loop evidence with a synthetic Warsaw duty."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest

from custom_components.ztm_warsaw import board, gps, transitous
from custom_components.ztm_warsaw.providers import gps_backup, predictions, trip_proof
from tests.compat.gps_fixture import NOW, STAMP, TRIP, _assignment, _fleet, _header, _report


def _place(name, minute, pole):
    """Make an ordered Transitous stop on the 12:45 service."""
    stamp = (NOW + timedelta(minutes=minute)).isoformat()
    return dict(name=name, stopId="pl-Warszawa_" + pole, scheduledArrival=stamp, scheduledDeparture=stamp, cancelled=False)


def _leg():
    """Model the first passenger stop ten minutes after leaving the depot."""
    return dict(tripId=TRIP, mode="BUS", routeShortName="151", cancelled=False, headsign="Centre", **{
        "from": _place("Depot", -15, "R-1"),
        "intermediateStops": [_place("West", -5, "1"), _place("Loop", 1, "2"), _place("Centre", 3, "3")],
        "to": _place("Loop", 4, "4"),
    })


def _hint(sequence, name, minute):
    """Record the same service without the depot in its public stop sequence."""
    stamp = (STAMP + 60 * minute) * 1000
    return dict(sequence=sequence, name=name, scheduledArrival=stamp, scheduledDeparture=stamp)


def _page(hints, schedule=None):
    """Parse both wire reports, separating candidates from confirmed assignments."""
    raw = _header() + _assignment(start=b"12:55:00")
    checks = []
    page = gps_backup.parse_zbiorkom(
        raw, _fleet(_report(upcomingStops=hints)), {"151"}, STAMP, schedule or {(TRIP, "Centre")}, None, checks,
    )
    return page, checks


async def test_depot_match_requires_the_exact_leg_and_two_ordered_stops(monkeypatch):
    page, checks = _page([_hint(1, "Loop", 1), _hint(2, "Centre", 3)])
    assert page.positions[0].trip_id is None
    assert len(checks) == 1
    fetch = AsyncMock(return_value={"legs": [_leg()]})
    monkeypatch.setattr(transitous, "_request", fetch)
    boards = board.Boards()
    confirmed = await gps._confirm_depots(None, boards, page, checks)
    assert confirmed.positions[0].trip_id == TRIP
    assert confirmed.positions[0].assignment_time == STAMP
    assert confirmed.positions[0].moment == page.positions[0].moment
    assert await boards.journey(None, TRIP)
    fetch.assert_awaited_once_with(None, "https://api.transitous.org/api/v6/trip", {
        "tripId": TRIP, "joinInterlinedLegs": "false",
    })
    for bad in (checks * 2, [checks[0]._replace(position_time=STAMP - 1)], [checks[0]._replace(start="12:54:00")]):
        assert await gps._confirm_depots(None, boards, page, bad) == page
    assert await gps._confirm_depots(None, boards, confirmed, checks) == confirmed
    claimed = replace(page, positions=(replace(page.positions[0], upcoming_trips=(TRIP,)),))
    assert await gps._confirm_depots(None, boards, claimed, checks) == claimed


@pytest.mark.parametrize("second", [None, {}, _hint(3, "Centre", 3), _hint(True, "Centre", 3)])
def test_bad_sequence_keeps_only_the_map_position(second):
    page, checks = _page([_hint(1, "Loop", 1), second])
    assert not checks
    assert page.positions[0].trip_id is None


def test_conflicting_schedule_and_bad_legs_cannot_confirm_depot():
    hints = [_hint(1, "Loop", 1), _hint(2, "Centre", 3)]
    for other in (TRIP.replace("12:45", "12:46").replace("1245", "1246"), TRIP.replace("PcS", "Alt")):
        assert not _page(hints, {(TRIP, "Centre"), (other, "Centre")})[1]
    leg = _leg()
    for payload in [None, {"legs": [leg, leg]}, {"legs": [None, dict(leg, cancelled=True)]},
                    {"legs": [dict(leg, intermediateStops=None)]}, {"legs": [dict(leg, to=leg["from"])]},
                    {"legs": [dict(leg, to=dict(leg["to"], cancelled=True))]}]:
        assert trip_proof.journeys(payload) == {}
    route = trip_proof.journeys({"legs": [leg]})[TRIP]
    bad = ((1, "Loop", 1, 1), (2, "Centre", 3, 3))
    assert not route.depot("12:55:00", bad)
    assert not route.depot("12:55:00", ((10, "x", 1, 1), *bad))


@pytest.mark.parametrize("reply", [TimeoutError(), transitous.ServiceUnavailable("120"), {"legs": []}])
async def test_missing_optional_route_is_rate_limited(monkeypatch, reply):
    fetch = AsyncMock(side_effect=[reply])
    monkeypatch.setattr(transitous, "_request", fetch)
    boards = board.Boards()
    assert await boards.journey(None, TRIP) is None
    assert await boards.journey(None, TRIP) is None
    fetch.assert_awaited_once()


async def test_loop_requires_matching_duty_pole_order_and_terminal_time():
    dep = transitous.Departure("pl-Warszawa_1", TRIP, "151", "Centre", NOW - timedelta(minutes=5), None, False, mode="BUS")
    page = transitous.BoardPage((dep,), None)
    destination = dict(name="Loop", scheduledArrival=(STAMP + 240) * 1000)
    trip = dict(route=dict(name="151", type=3, agency="default"), headsign="Loop", brigade="001", destination=destination)
    row = dict(trip=trip, scheduledDeparture=(STAMP - 300) * 1000, delay=80000, isCancelled=False, isRealtime=True)
    fetch = AsyncMock(return_value={"departures": [row]})
    lookup = AsyncMock(return_value=trip_proof.journeys({"legs": [_leg()]})[TRIP])
    exact, rows = await predictions.enrich(fetch, "test", page)
    merged = await predictions.verify_loops(exact, rows, lookup)
    assert merged.departures == (replace(dep, detail_estimated=dep.scheduled + timedelta(seconds=80)),)
    for altered in [dict(trip, destination={"name": "Loop"}), dict(trip, brigade="2"), dict(trip, destination=None), dict(trip, destination=dict(destination, scheduledArrival=1))]:
        assert await predictions.verify_loops(page, [dict(row, trip=altered)], lookup) == page
    for other in (replace(dep, stop_id="pl-Warszawa_2"), replace(dep, headsign="Other"), replace(dep, estimated=NOW)):
        wrong = replace(page, departures=(other,))
        assert await predictions.verify_loops(wrong, [row], lookup) == wrong
    assert await predictions.verify_loops(page, [row, row], lookup) == page


async def test_live_feed_keeps_the_position_when_route_proof_is_offline(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    hass = SimpleNamespace(data={board.BOARDS_KEY: board.Boards()}, async_add_executor_job=asyncio.to_thread)
    monkeypatch.setattr(gps, "_schedule", lambda *_: {(TRIP, "Centre")})
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: NOW)
    hints = [_hint(1, "Loop", 1), _hint(2, "Centre", 3)]
    pair = [_header() + _assignment(start=b"12:55:00"), _fleet(_report(upcomingStops=hints))]
    monkeypatch.setattr(gps, "_download", AsyncMock(side_effect=pair * 2))
    monkeypatch.setattr(transitous, "_request", AsyncMock(side_effect=[TimeoutError(), {"legs": [_leg()]}]))
    first = await gps.fetch(hass, {"151"})
    assert first.positions[0].number == "TEST"
    assert first.positions[0].trip_id is None
    hass.data[board.BOARDS_KEY] = board.Boards()
    second = await gps.fetch(hass, {"151"})
    assert second.positions[0].trip_id == TRIP


def test_reject_invalid_legs_and_non_depot_variants():
    leg = _leg()
    reversed_stop = dict(leg["to"], scheduledDeparture=leg["from"]["scheduledDeparture"])
    assert not trip_proof.journeys({"legs": [dict(leg, to=reversed_stop)]})
    regular = dict(leg, **{"from": _place("West", -10, "4")})
    route = trip_proof.journeys({"legs": [regular]})[TRIP]
    assert not route.depot("12:55:00", ())
    assert not _page([_hint(1, "Loop", 1), _hint(2, "Centre", 3)], {(TRIP, "Elsewhere")})[1]
    exact = TRIP.replace("12:45", "12:55").replace("1245", "1255")
    assert not _page([_hint(1, "Loop", 1), _hint(2, "Centre", 3)], {(exact, "Elsewhere")})[1]
    disputed = {(exact, "Centre"), (exact, "Other"), (TRIP, "Centre")}
    assert not _page([_hint(1, "Loop", 1), _hint(2, "Centre", 3)], disputed)[1]


async def test_loop_timeout_preserves_other_exact_forecasts(monkeypatch):
    import asyncio

    dep = transitous.Departure("pl-Warszawa_1", TRIP, "151", "Centre", NOW - timedelta(minutes=5), None, False, mode="BUS")
    exact = replace(dep, scheduled=NOW, trip_id=TRIP + "-other")
    page = transitous.BoardPage((dep, exact), None)
    destination = dict(name="Loop", scheduledArrival=(STAMP + 240) * 1000)
    trip = dict(route=dict(name="151", type=3, agency="default"), headsign="Loop", brigade="001", destination=destination)
    row = dict(trip=trip, scheduledDeparture=(STAMP - 300) * 1000, delay=80000, isCancelled=False, isRealtime=True)
    other = dict(row, trip=dict(trip, headsign="Centre"), scheduledDeparture=STAMP * 1000)
    boards = board.Boards()
    monkeypatch.setattr(boards, "_forecast_pole", AsyncMock(return_value="test"))
    monkeypatch.setattr(transitous, "_request", AsyncMock(return_value={"departures": [row, other]}))
    deadline = asyncio.timeout(None)
    monkeypatch.setattr(asyncio, "timeout", lambda seconds: deadline)

    async def slow_route(hass, key):
        """Expire the shared budget after receiving both forecasts."""
        deadline.reschedule(asyncio.get_running_loop().time())
        await asyncio.Event().wait()

    lookup = AsyncMock(side_effect=slow_route)
    monkeypatch.setattr(boards, "journey", lookup)
    result, outcome = await boards._supplement(None, board.Stop(52, 21, "West", "01", False), page)
    lookup.assert_awaited_once_with(None, TRIP)
    assert result.departures == (dep, replace(exact, detail_estimated=NOW + timedelta(seconds=80)))
    assert outcome == "applied"


@pytest.mark.parametrize("failure", [TimeoutError(), {"legs": []}])
async def test_missing_first_route_leaves_the_next_lookup_slot_free(monkeypatch, failure):
    clock = 100
    monkeypatch.setattr(board, "monotonic", lambda: clock)
    fetch = AsyncMock(side_effect=[failure, {"legs": [_leg()]}, {"legs": []}])
    monkeypatch.setattr(transitous, "_request", fetch)
    boards = board.Boards()
    assert await boards.journey(None, "missing") is None
    clock += 30
    assert await boards.journey(None, "missing") is None
    assert await boards.journey(None, TRIP)
    assert fetch.await_count == 2
    clock += 120
    assert await boards.journey(None, "missing") is None
    assert fetch.await_count == 3
