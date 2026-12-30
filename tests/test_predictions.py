"""Exercise the Warsaw stop-board fallback offline with synthetic poles, trips and times."""

from __future__ import annotations

import asyncio
from copy import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, call

import pytest

from custom_components.ztm_warsaw import board, transitous as api
from custom_components.ztm_warsaw.providers import predictions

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
    assert cache.diagnostics(POLE) == {
        "transitous": "received", "zbiorkom": "applied", "age_seconds": 0,
        "departures": 2, "estimates": 1, "supplemented": 1,
        "transitous_retry_seconds": 0, "zbiorkom_retry_seconds": 0,
    }
    assert first[0].next_cursor == "later"
    assert first[0].departures == (replace(TRIP, detail_estimated=AT + timedelta(milliseconds=delay)), other)
    assert replies.await_args_list == [
        call(None, SERVICE, {"bbox": "21.009450,52.229650,21.010550,52.230350"}),
        call(None, SERVICE + "/test-05", {"limit": "50"}),
    ]
    clock[0] += 61
    assert (await cache.get(None, POLE))[0] == page
    assert replies.await_count == 3
    assert cache.diagnostics(POLE)["zbiorkom"] == "no_match"


@pytest.mark.parametrize("payload", [
    None, {"stops": {}}, {"stops": [STOP, ["test-other", *STOP[1:]]]},
    {"stops": [None, [], ["../bad", *STOP[1:]], [*STOP[:3], "01", *STOP[4:]],
               [*STOP[:4], [21.02, 52.23]], [*STOP[:4], [None, 52.23]], [*STOP[:4], [21.01, 100]]]},
])
async def test_wrong_ambiguous_or_malformed_stop_cannot_drive_a_request(monkeypatch, payload):
    replies = AsyncMock(return_value=payload)
    monkeypatch.setattr(api, "_request", replies)
    page, status = await board.Boards()._supplement(None, POLE, PAGE)
    assert page is PAGE
    assert status == ("unconfirmed_pole" if isinstance((payload or {}).get("stops"), list) else "unavailable")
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
    for item in [replace(TRIP, cancelled=True), replace(TRIP, estimated=AT, line="151"), replace(TRIP, stop_id="pl-Polish-Trains_1")]:
        original = replace(PAGE, departures=(item,))
        assert not predictions.needed(original)
        assert predictions.merge(original, {"departures": [_event(delay=123000)]}) == original
    accessible = replace(TRIP, wheelchair_confirmed=True)
    cancelled = predictions.merge(replace(PAGE, departures=(accessible,)), {"departures": [_event(isCancelled=True)]})
    assert cancelled.departures == (replace(accessible, detail_cancelled=True),)


def test_tram_without_duty_and_extreme_timestamp():
    tram = replace(TRIP, mode="TRAM", line="1")
    event = _event()
    event["trip"]["route"].update(type=0, name="1")
    del event["trip"]["brigade"]
    assert predictions.merge(replace(PAGE, departures=(tram,)), {"departures": [event]}).departures[0].detail_estimated == AT
    final = datetime(9999, 12, 31, 23, 59, tzinfo=UTC)
    far = replace(PAGE, departures=(replace(TRIP, scheduled=final),))
    huge = _event(scheduledDeparture=int(final.timestamp() * 1000), delay=120000)
    assert predictions.merge(far, {"departures": [huge]}) == far


@pytest.mark.parametrize("error", [
    TimeoutError(), api.TransitousError("failure"), api.StopNotFound(), api.ServiceUnavailable("120"),
])
async def test_failure_is_local_and_never_blanks_the_primary_page(monkeypatch, error):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    other = replace(POLE, pole="01")
    places = [PLACE, dict(PLACE, name="Test 01", stopId="pl-Warszawa_other")]
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=places))
    monkeypatch.setattr(api, "async_board", AsyncMock(return_value=PAGE))
    locate = AsyncMock(side_effect=lambda hass, name, pole, lat, lon: pole)
    monkeypatch.setattr(predictions, "locate", locate)
    forecast = {"departures": [_event()]}
    replies = AsyncMock(side_effect=[error, forecast, forecast])
    monkeypatch.setattr(api, "_request", replies)
    cache = board.Boards()
    assert (await cache.get(None, POLE))[0] is PAGE
    if isinstance(error, TimeoutError):
        assert cache.diagnostics(POLE)["zbiorkom"] == "timeout"
    if isinstance(error, api.ServiceUnavailable):
        assert cache.diagnostics(POLE)["zbiorkom_retry_seconds"] == 120
    assert (POLE in cache._poles) != isinstance(error, api.StopNotFound)
    clock[0] = 30
    assert (await cache.get(None, POLE))[0] is PAGE
    assert (await cache.get(None, other))[0].departures[0].detail_estimated == AT
    assert replies.await_count == 2
    clock[0] = 60
    if isinstance(error, api.ServiceUnavailable):
        assert (await cache.get(None, POLE))[0] is PAGE
        assert replies.await_count == 2
        clock[0] = 120
    assert (await cache.get(None, POLE))[0].departures[0].detail_estimated == AT
    assert replies.await_count == 3


async def test_forecast_rate_limit_is_shared_bounded_and_separate_from_transitous(monkeypatch):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    monkeypatch.setattr(predictions, "locate", AsyncMock(return_value="test-05"))
    replies = AsyncMock(side_effect=[api.RateLimited("999999"), {"departures": [_event()]}])
    monkeypatch.setattr(api, "_request", replies)
    cache = board.Boards()
    assert await cache._supplement(None, POLE, PAGE) == (PAGE, "rate_limited")
    clock[0] = 599
    other = replace(POLE, pole="01")
    assert await cache._supplement(None, other, PAGE) == (PAGE, "cooldown")
    replies.assert_awaited_once()
    with cache.request(live=True):
        assert cache.boarding_id(POLE) is None
    clock[0] = 600
    assert (await cache._supplement(None, other, PAGE))[0].departures[0].detail_estimated == AT


async def test_no_second_request_during_parallel_cooldown_or_for_other_modes(monkeypatch):
    cache = board.Boards()

    async def blocked(*args):
        """Another stop receives a rate limit while this pole is being resolved."""
        cache._predictions_after = float("inf")
        return {"stops": [STOP]}

    replies = AsyncMock(side_effect=blocked)
    monkeypatch.setattr(api, "_request", replies)
    for stop in [replace(POLE, station=True), replace(POLE, wkd=True)]:
        assert await cache._supplement(None, stop, PAGE) == (PAGE, "not_needed")
    replies.assert_not_awaited()
    assert await cache._supplement(None, POLE, PAGE) == (PAGE, "cooldown")
    replies.assert_awaited_once()


async def test_live_diagnostics_expire_and_do_not_cache_failures_or_poll(monkeypatch):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[PLACE]))
    fetch = AsyncMock(side_effect=[api.RateLimited("30"), PAGE])
    monkeypatch.setattr(api, "async_board", fetch)
    replies = AsyncMock(side_effect=[{"stops": [STOP]}, {"departures": "bad"}])
    monkeypatch.setattr(api, "_request", replies)
    cache = board.Boards()
    assert cache.diagnostics(POLE)["transitous"] == "no_recent_request"
    with pytest.raises(api.RateLimited):
        await cache.get(None, POLE)
    report = cache.diagnostics(POLE)
    assert report["transitous"] == "unavailable"
    assert report["zbiorkom"] == "not_requested"
    assert report["transitous_retry_seconds"] == 30
    assert "departures" not in report
    clock[0] = 30
    assert (await cache.get(None, POLE))[0] is PAGE
    assert cache.diagnostics(POLE)["zbiorkom"] == "unavailable"
    assert cache.diagnostics(POLE)["transitous"] == "received"
    clock[0] = 90
    assert cache.diagnostics(POLE)["transitous"] == "no_recent_request"
    assert "supplemented" not in cache.diagnostics(POLE)
    assert fetch.await_count == replies.await_count == 2


@pytest.mark.parametrize("duty", ["3", "03", "003", "０３", "", 3, "0000003", "04"])
def test_forecast_duty_padding(duty):
    event = _event(delay=900000)
    event["trip"]["brigade"] = duty
    item, = predictions.merge(PAGE, {"departures": [event]}).departures
    assert item.detail_estimated == (AT + timedelta(minutes=15) if duty in ("3", "03", "003") else None)


def test_literal_alphanumeric_duties_and_independent_night_confirmation():
    event = _event(delay=90000)
    item = replace(TRIP, trip_id="run:01A:2410")
    page = replace(PAGE, departures=(item,))
    event["trip"]["brigade"] = "1A"
    assert predictions.merge(page, {"departures": [event]}) == page
    event["trip"]["brigade"] = "01A"
    updated, = predictions.merge(page, {"departures": [event]}).departures
    assert updated.detail_estimated == AT + timedelta(seconds=90)
    predicted = replace(TRIP, trip_id="20261228_24:10_pl-Warszawa_2026-12-28:N00:PcS:03:2410", estimated=AT)
    page = replace(PAGE, departures=(predicted,))
    assert predictions.needed(page)
    event["trip"]["brigade"] = "003"
    confirmed, = predictions.merge(page, {"departures": [event]}).departures
    assert confirmed == replace(predicted, boarding_duty="3")


def test_explicit_cancellation_does_not_require_a_live_delay():
    page = predictions.merge(PAGE, {"departures": [_event(isRealtime=False, isCancelled=True)]})
    assert page.departures == (replace(TRIP, detail_cancelled=True),)
