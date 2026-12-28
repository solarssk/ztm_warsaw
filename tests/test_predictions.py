"""Exercise the Warsaw stop-board fallback offline with synthetic poles, trips and times."""

from __future__ import annotations

import asyncio
from copy import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, call

import pytest

from custom_components.ztm_warsaw import board, predictions, transitous as api

AT = datetime(2026, 12, 28, 23, 12, tzinfo=UTC)
POLE = board.Stop(52.23, 21.01, "Test", "05", False)
PLACE = {"stopId": "pl-Warszawa_test", "name": "Test 05", "lat": POLE.lat, "lon": POLE.lon}
STOP = ["test-05", "warsaw", "TEST", "05", [21.01002, 52.23001], [3]]
TRIP = api.Departure(PLACE["stopId"], "night:03:2410", "N00", "Test A", AT, None, False, mode="BUS")
PAGE = api.BoardPage((TRIP,), "later")
SERVICE = "https://api.zbiorkom.live/api6-open/warsaw/stops"


def _event(**values):
    """Provide an explicitly live observation, in milliseconds even across midnight."""
    return {
        "trip": {"route": {"name": "N00", "agency": "default", "type": 3}, "headsign": "Test A", "brigade": "03"},
        "scheduledDeparture": int(AT.timestamp() * 1000), "isRealtime": True, "isCancelled": False,
        "delay": 0, **values,
    }


@pytest.mark.parametrize("delay", [0, -34000, 143000])
async def test_two_lines_share_one_stop_lookup_and_forecast(monkeypatch, delay):
    other = replace(TRIP, line="001")
    page = api.BoardPage((TRIP, other), "later")
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[PLACE]))
    monkeypatch.setattr(api, "async_board", AsyncMock(return_value=page))
    replies = AsyncMock(side_effect=[{"stops": [STOP]}, {"departures": [_event(delay=delay)]}, {"departures": []}])
    monkeypatch.setattr(api, "_request", replies)
    cache = board.Boards()
    first, second = await asyncio.gather(cache.get(None, POLE), cache.get(None, POLE))
    assert first == second
    assert first[0].next_cursor == "later"
    assert first[0].departures == (replace(TRIP, estimated=AT + timedelta(milliseconds=delay), from_zbiorkom=True), other)
    assert replies.await_args_list == [
        call(None, SERVICE, {"bbox": "21.009450,52.229650,21.010550,52.230350"}),
        call(None, SERVICE + "/test-05", {"limit": "50"}),
    ]
    clock[0] += 61
    assert (await cache.get(None, POLE))[0] == page
    assert replies.await_count == 3


@pytest.mark.parametrize("payload", [
    None, {"stops": {}}, {"stops": [STOP, ["test-other", *STOP[1:]]]},
    {"stops": [None, [], ["../bad", *STOP[1:]], [*STOP[:3], "01", *STOP[4:]],
               [*STOP[:4], [21.02, 52.23]], [*STOP[:4], [None, 52.23]], [*STOP[:4], [21.01, 100]]]},
])
async def test_wrong_ambiguous_or_malformed_stop_cannot_drive_a_request(monkeypatch, payload):
    replies = AsyncMock(return_value=payload)
    monkeypatch.setattr(api, "_request", replies)
    assert await board.Boards()._supplement(None, POLE, PAGE) == PAGE
    replies.assert_awaited_once()


@pytest.mark.parametrize("change", [
    {"isRealtime": False}, {"isRealtime": "true"}, {"delay": None}, {"delay": True}, {"delay": 86400000},
    {"isCancelled": "false"}, {"scheduledDeparture": int(AT.timestamp() * 1000) + 86400000},
])
def test_no_false_punctuality_from_schedule_or_invalid_data(change):
    assert predictions.merge(PAGE, {"departures": [_event(**change)]}) == PAGE


def test_cancellations_and_live_times_have_priority_over_ambiguous_updates():
    for payload in [None, {"departures": {}}, {"departures": [None, {}, {"trip": []}]},
                    {"departures": [_event(), _event(isRealtime=False)]}]:
        assert predictions.merge(PAGE, payload) == PAGE
    duplicate = replace(PAGE, departures=(TRIP, replace(TRIP, trip_id="other")))
    assert predictions.merge(duplicate, {"departures": [_event()]}) == duplicate
    for changes in [{"brigade": "02"}, {"headsign": "Test B"}, {"route": {"name": "N00", "agency": "other"}},
                    {"route": {"name": "N00", "agency": "default", "type": 0}}]:
        event = _event()
        event["trip"].update(changes)
        assert predictions.merge(PAGE, {"departures": [event]}) == PAGE
    for item in [replace(TRIP, cancelled=True), replace(TRIP, estimated=AT), replace(TRIP, stop_id="pl-Polish-Trains_1")]:
        original = replace(PAGE, departures=(item,))
        assert not predictions.needed(original)
        assert predictions.merge(original, {"departures": [_event(delay=123000)]}) == original
    cancelled = predictions.merge(PAGE, {"departures": [_event(isCancelled=True)]})
    assert cancelled.departures == (replace(TRIP, cancelled=True, from_zbiorkom=True),)


def test_tram_without_duty_and_extreme_timestamp():
    tram = replace(TRIP, mode="TRAM", line="1")
    event = _event()
    event["trip"]["route"].update(type=0, name="1")
    del event["trip"]["brigade"]
    assert predictions.merge(replace(PAGE, departures=(tram,)), {"departures": [event]}).departures[0].estimated == AT
    final = datetime(9999, 12, 31, 23, 59, tzinfo=UTC)
    far = replace(PAGE, departures=(replace(TRIP, scheduled=final),))
    huge = _event(scheduledDeparture=int(final.timestamp() * 1000), delay=120000)
    assert predictions.merge(far, {"departures": [huge]}) == far


@pytest.mark.parametrize("error", [TimeoutError(), api.TransitousError("failure"), api.RateLimited("180"), api.StopNotFound()])
async def test_failure_is_local_and_never_blanks_the_primary_page(monkeypatch, error):
    clock = [123]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    replies = AsyncMock(side_effect=[{"stops": [STOP]}, error])
    monkeypatch.setattr(api, "_request", replies)
    cache = board.Boards()
    assert await cache._supplement(None, POLE, PAGE) is PAGE
    assert replies.await_count == 2
    assert bool(cache._poles) != isinstance(error, api.StopNotFound)
    if not isinstance(error, api.StopNotFound):
        clock[0] += 120 if isinstance(error, api.RateLimited) else 30
        assert await cache._supplement(None, replace(POLE, pole="01"), PAGE) is PAGE
        assert replies.await_count == 2
    with cache.request(live=True):
        assert cache.boarding_id(POLE) is None


async def test_no_second_request_during_parallel_cooldown_or_for_other_modes(monkeypatch):
    cache = board.Boards()

    async def blocked(*args):
        """Another stop receives a rate limit while this pole is being resolved."""
        cache._predictions_after = float("inf")
        return {"stops": [STOP]}

    replies = AsyncMock(side_effect=blocked)
    monkeypatch.setattr(api, "_request", replies)
    for stop in [replace(POLE, station=True), replace(POLE, wkd=True)]:
        assert await cache._supplement(None, stop, PAGE) is PAGE
    replies.assert_not_awaited()
    assert await cache._supplement(None, POLE, PAGE) is PAGE
    replies.assert_awaited_once()
