"""Verify stop resolution, request sharing and the Lovelace permission boundary offline."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.ztm_warsaw import board, card, timetable, transitous as api

ATTRS = {
    "Stop, Latitude": "52.23",
    "Stop, Longitude": "21.01",
    "Stop, Name": "Test",
    "Stop, Number": "01",
    "Line, Number": "000",
}
POLE = board.Stop.from_sensor(ATTRS)
MATCH = {"lat": 52.23001, "lon": 21.01, "name": "Test 01", "stopId": "pl-Warszawa_test"}
MSG = {"id": 8, "type": "ztm_warsaw/board", "entity_id": "sensor.example"}


def test_pole_requires_position_number_and_unique_id():
    other = dict(MATCH, name="Test 02", stopId="pl-Warszawa_other")
    far = dict(MATCH, lat=0.01, stopId="pl-Warszawa_far")
    assert POLE.resolve([{}, other, far, MATCH]) == MATCH["stopId"]
    with pytest.raises(api.TransitousError):
        POLE.resolve([MATCH, dict(MATCH, stopId="pl-Warszawa_ambiguous")])
    with pytest.raises(api.TransitousError):
        POLE.resolve([other, far])
    with pytest.raises(api.TransitousError):
        board.Stop.from_sensor({**ATTRS, "Stop, Latitude": "nan"})


def test_station_uses_one_parent_for_several_platforms():
    station = board.Stop.from_sensor({**ATTRS, "Line, Number": "S00"})
    platform = dict(MATCH, name="Test", parentId="pl-Polish-Trains_test")
    assert station.resolve([platform, dict(platform, stopId="second")]) == platform["parentId"]


async def test_two_lines_share_one_request_and_expire(monkeypatch):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    nearby = AsyncMock(return_value=[MATCH])
    fetch = AsyncMock(return_value=api.BoardPage((), None))
    monkeypatch.setattr(api, "async_nearby", nearby)
    monkeypatch.setattr(api, "async_board", fetch)
    cache = board.Boards()
    other = board.Stop.from_sensor({**ATTRS, "Line, Number": "001"})
    await asyncio.gather(cache.get(None, POLE), cache.get(None, other))
    fetch.assert_awaited_once_with(None, MATCH["stopId"], station=False)
    clock[0] = 45
    assert (await cache.get(None, POLE))[1] == 45
    clock[0] = 61
    await cache.get(None, POLE)
    assert fetch.await_count == 2
    nearby.assert_awaited_once()


async def test_provider_backoff_applies_to_other_stops(monkeypatch):
    nearby = AsyncMock(side_effect=api.RateLimited("120"))
    monkeypatch.setattr(api, "async_nearby", nearby)
    cache = board.Boards()
    with pytest.raises(api.RateLimited):
        await cache.get(None, POLE)
    with pytest.raises(api.TransitousError, match="cooling"):
        await cache.get(None, board.Stop.from_sensor({**ATTRS, "Stop, Number": "02"}))
    nearby.assert_awaited_once()
    assert board._retry_seconds("invalid") == board._retry_seconds(None) == 60
    assert board._retry_seconds("Sun, 06 Nov 1994 08:49:37 GMT") == 1


@pytest.fixture
def client(monkeypatch):
    """Provide one local HA sensor and replace the outbound request boundary."""
    hass, connection = MagicMock(), MagicMock()
    hass.data = {card._CACHE: MagicMock(get=AsyncMock())}
    hass.states.get.return_value.attributes = ATTRS
    registry = MagicMock()
    registry.async_get.return_value.domain = "sensor"
    registry.async_get.return_value.platform = "ztm_warsaw"
    monkeypatch.setattr(card.er, "async_get", lambda hass: registry)
    return hass, connection, registry


@pytest.mark.parametrize("reason", ["denied", "unavailable", "foreign", "missing"])
async def test_ws_rejects_unauthorised_or_missing_sensors(client, reason):
    hass, connection, registry = client
    connection.user.permissions.check_entity.return_value = reason != "denied"
    if reason == "foreign":
        registry.async_get.return_value.platform = "test"
    if reason == "unavailable":
        hass.states.get.return_value.state = "unavailable"
    msg = {"id": 8} if reason == "missing" else MSG
    await card.websocket_board.__wrapped__(hass, connection, msg)
    connection.send_error.assert_called_once()
    connection.send_result.assert_not_called()
    hass.data[card._CACHE].get.assert_not_awaited()


async def test_ws_returns_only_the_requested_line_and_preserves_cancellation(client):
    hass, connection, _ = client
    at = datetime(2026, 12, 24, tzinfo=UTC)
    rows = tuple(api.Departure("test", "trip", line, "Test", at, None, True) for line in ("000", "001"))
    get = hass.data[card._CACHE].get
    get.return_value = api.BoardPage(rows, None), 10
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    connection.send_result.assert_called_once_with(
        8,
        {
            "rows": [{"trip": "trip", "scheduled": at.isoformat(), "estimated": None, "headsign": "Test", "cancelled": True}],
            "age": 10,
        },
    )
    get.side_effect = api.TransitousError("test")
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    connection.send_error.assert_called_once()


async def test_frontend_registers_one_file_once(monkeypatch):
    from homeassistant.components import frontend

    hass = MagicMock()
    hass.data = {}
    hass.http.async_register_static_paths = AsyncMock()
    hass.async_add_executor_job = AsyncMock(return_value=b"abc")
    add, command = MagicMock(), MagicMock()
    monkeypatch.setattr(frontend, "add_extra_js_url", add)
    monkeypatch.setattr(card.websocket_api, "async_register_command", command)
    await card.async_register_card(hass, "frontend")
    await card.async_register_card(hass, "frontend")
    add.assert_called_once_with(hass, card._URL + "?v=ba7816bf8f01cfea")
    command.assert_called_once_with(hass, card.websocket_board)
    hass.http.async_register_static_paths.assert_awaited_once()
    (static,) = hass.http.async_register_static_paths.await_args.args[0]
    assert static.url_path == card._URL
    assert static.path.endswith("/frontend/ztm-warsaw-card.js")


async def test_failed_board_discards_stale_stop_identifier(monkeypatch):
    fresh = dict(MATCH, stopId="pl-Warszawa_replacement")
    lookup = AsyncMock(side_effect=[[MATCH], [fresh]])
    fetch = AsyncMock(side_effect=[api.TransitousError("unknown stop"), api.BoardPage((), None)])
    monkeypatch.setattr(api, "async_nearby", lookup)
    monkeypatch.setattr(api, "async_board", fetch)
    cache = board.Boards()
    with pytest.raises(api.TransitousError):
        await cache.get(None, POLE)
    await cache.get(None, POLE)
    fetch.assert_awaited_with(None, fresh["stopId"], station=False)
    assert lookup.await_count == 2


async def test_live_limit_reuses_only_an_identical_verified_window(monkeypatch):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[MATCH]))
    monkeypatch.setattr(api, "async_board", AsyncMock(side_effect=api.RateLimited("120")))
    fetch = AsyncMock(return_value=api.BoardPage((), None))
    monkeypatch.setattr(api, "async_schedule", fetch)
    cache = board.Boards()
    start, end = timetable.window(datetime(2026, 12, 24, tzinfo=UTC))
    page = await cache.timetable(None, POLE, start, end)
    clock[0] = 3599
    with pytest.raises(api.RateLimited):
        await cache.get(None, POLE)
    clock[0] += 5
    assert await cache.timetable(None, POLE, start, end) is page
    day = timedelta(days=1)
    for window in [(start, end + day), (start + day, end + day)]:
        with pytest.raises(api.TransitousError, match="cooling"):
            await cache.timetable(None, POLE, *window)
    fetch.assert_awaited_once()
    clock[0] += 120
    fetch.side_effect = api.RateLimited("60")
    with pytest.raises(api.RateLimited):
        await cache.timetable(None, POLE, start, end)
    with pytest.raises(api.TransitousError, match="cooling"):
        await cache.timetable(None, POLE, start, end)
    assert fetch.await_count == 2


async def test_ws_uses_remapped_station_even_if_original_pole_is_numeric(client):
    hass, connection, registry = client
    entry = registry.async_get.return_value
    entry.config_entry_id, entry.config_subentry_id = "line", "original"
    config = hass.config_entries.async_get_entry.return_value
    station = board.Stop(0, 0, "Test", "00", True)
    unit = {"client": timetable.TransitousSource(hass, station, "000")}
    config.runtime_data = {"units": {"original": unit}}
    get = hass.data[card._CACHE].get
    get.return_value = api.BoardPage((), None), 0
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    get.assert_awaited_once_with(hass, station)
    unit["client"] = timetable.TransitousSource(hass, None, "000")
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    connection.send_error.assert_called_once()
    get.assert_awaited_once()


def test_malformed_coordinates_cannot_mask_a_valid_pole():
    assert POLE.resolve([dict(MATCH, lat=None), MATCH]) == MATCH["stopId"]


@pytest.mark.parametrize("case", ["match", "upcoming", "invalid", "disabled", "denied", "gone", "reassigned", "ambiguous", "outage", "maintenance", "cancelled", "supplement_cancelled", "unregistered"])
async def test_board_links_only_a_readable_current_trip(client, case):
    hass, connection, registry = client
    pin = "geo_location.test_renamed"
    departure = api.Departure("test", "run", "000", "Test", datetime.now(UTC), None, case == "cancelled",
                              wheelchair_confirmed=case == "disabled", detail_cancelled=case == "supplement_cancelled")
    hass.data[card._CACHE].get.return_value = api.BoardPage((departure,), None), 0
    feed = MagicMock()
    feed.outage.return_value = case in ("outage", "maintenance")
    feed.city_notice.status = "maintenance" if case == "maintenance" else "unknown"
    feed.find.return_value = None if case in ("ambiguous", "outage", "maintenance") else MagicMock(number="TEST", wheelchair=0)
    if case != "disabled":
        hass.data[card.GPS_KEY] = feed
    registry.async_get_entity_id.return_value = None if case == "unregistered" else pin
    connection.user.permissions.check_entity.side_effect = lambda entity, _policy: entity != pin or case != "denied"
    marker = MagicMock(attributes={"Trip ID": "other" if case == "reassigned" else "run"})
    if case in ("upcoming", "invalid"):
        marker = MagicMock(attributes={"Trip ID": "older", "Upcoming trip IDs": ["run"] if case == "upcoming" else "rerun"})
    hass.states.get.side_effect = [MagicMock(attributes=ATTRS), None if case == "gone" else marker]
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    rows = connection.send_result.call_args.args[1]["rows"]
    assert len(rows) == 1
    if case in ("outage", "maintenance"):
        assert rows[0]["gps_unavailable"] is True
        assert rows[0]["city_maintenance"] is (case == "maintenance")
    else:
        assert "gps_unavailable" not in rows[0]
        assert "city_maintenance" not in rows[0]
    assert rows[0].get("wheelchair") is (True if case == "disabled" else None)
    if case == "supplement_cancelled":
        assert rows[0]["zbiorkom"]["cancelled"]
        feed.find.assert_not_called()
    if case in ("match", "upcoming"):
        assert rows[0]["gps"] == {"entity": pin, "trip": "run"}
        feed.find.assert_called_once_with("000", "run", include_last=True)
        registry.async_get_entity_id.assert_called_once_with("geo_location", "ztm_warsaw", "vehicle_000_TEST")
    else:
        assert "gps" not in rows[0]


async def test_ws_respects_operator_binding(client):
    hass, connection, registry = client
    entry = registry.async_get.return_value
    entry.config_entry_id, entry.config_subentry_id = "line", "original"
    config = hass.config_entries.async_get_entry.return_value
    unit = {"client": timetable.TransitousSource(hass, POLE, "000", "id:b")}
    config.runtime_data = {"units": {"original": unit}}
    rows = tuple(api.Departure("test", name, "000", name, datetime.now(UTC), None, False, agency_id=name)
                 for name in ("a", "b"))
    hass.data[card._CACHE].get.return_value = api.BoardPage(rows, None), 0
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    assert [row["trip"] for row in connection.send_result.call_args.args[1]["rows"]] == ["b"]
    unit["client"] = timetable.TransitousSource(hass, POLE, "000")
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    connection.send_error.assert_called_once()


@pytest.mark.parametrize(("flag", "expected"), [(0, None), (1, False), (2, True), (3, False)])
def test_access_requires_a_readable_matching_vehicle(client, flag, expected):
    hass, connection, registry = client
    trip = api.Departure("test", "run", "000", "Test", datetime.now(UTC), None, False)
    feed = hass.data[card.GPS_KEY] = MagicMock()
    feed.find.return_value = MagicMock(number="TEST", wheelchair=flag, assignment_time=None)
    registry.async_get_entity_id.return_value = "geo_location.test"
    hass.states.get.return_value = MagicMock(attributes={"Trip ID": "run"})
    assert card._pin(hass, connection, trip).get("wheelchair") is expected


@pytest.mark.parametrize(("scheduled", "reported"), [(True, 3), (False, 2)])
async def test_indirect_pin_preserves_timetable_accessibility(client, scheduled, reported):
    hass, connection, registry = client
    trip = api.Departure("test", "run", "000", "Test", datetime.now(UTC), None, False, wheelchair_confirmed=scheduled)
    hass.data[card._CACHE].get.return_value = api.BoardPage((trip,), None), 0
    feed = hass.data[card.GPS_KEY] = MagicMock()
    feed.find.return_value = MagicMock(number="TEST", wheelchair=reported, assignment_time=123)
    registry.async_get_entity_id.return_value = "geo_location.test"
    hass.states.get.side_effect = [MagicMock(attributes=ATTRS), MagicMock(attributes={"Trip ID": "run"})]
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    row, = connection.send_result.call_args.args[1]["rows"]
    assert row["gps"] == {"entity": "geo_location.test", "trip": "run"}
    assert row.get("wheelchair") is (True if scheduled else None)


@pytest.mark.parametrize("source", ["lookup", "nearby", "live", "schedule"])
async def test_cooldown_shared_with_setup_and_other_stops(monkeypatch, source):
    from custom_components.ztm_warsaw.picker import Picker

    hass = MagicMock(data={})
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    fetch = AsyncMock(side_effect=api.RateLimited("120"))
    monkeypatch.setattr(api, "_request", fetch)
    cache = board.shared_boards(hass)
    picker = Picker()
    picker.choices["test"] = POLE
    start, end = timetable.window(datetime(2026, 12, 24, tzinfo=UTC))
    calls = {
        "lookup": lambda: Picker().search(hass, "Test"),
        "nearby": lambda: picker.select(hass, "test"),
        "live": lambda: cache.get(hass, POLE),
        "schedule": lambda: cache.timetable(hass, POLE, start, end),
    }
    with pytest.raises(api.RateLimited):
        await calls[source]()
    clock[0] = 119
    for call in calls.values():
        with pytest.raises(api.TransitousError, match="cooling"):
            await call()
    fetch.assert_awaited_once()
    clock[0] = 120
    fetch.side_effect = None
    fetch.return_value = [dict(stopId="pl-Warszawa_123401", name="Test 01", lat=52.2, lon=21)]
    await calls["lookup"]()
    assert fetch.await_count == 2
    assert fetch.await_args_list[-1].args[2] == {"min": "51.85,20.35", "max": "52.65,21.65", "grouped": "false"}


async def test_parallel_setup_rechecks_limit_after_waiting(monkeypatch):
    from custom_components.ztm_warsaw.picker import Picker

    hass = MagicMock(data={})
    entered = asyncio.Event()
    release = asyncio.Event()

    async def limited(*args):
        """Hold the first lookup until a second flow is waiting."""
        entered.set()
        await release.wait()
        raise api.RateLimited("120")

    fetch = AsyncMock(side_effect=limited)
    monkeypatch.setattr(api, "async_city_stops", fetch)
    first = asyncio.create_task(Picker().search(hass, "A"))
    await entered.wait()
    second = asyncio.create_task(Picker().search(hass, "B"))
    await asyncio.sleep(0)
    release.set()
    with pytest.raises(api.RateLimited):
        await first
    with pytest.raises(api.TransitousError, match="cooling"):
        await second
    fetch.assert_awaited_once()


async def test_rate_limit_during_resolution_prevents_followup(monkeypatch):
    cache = board.Boards()
    started = asyncio.Event()
    release = asyncio.Event()

    async def resolve(*args):
        """Pause just before an in-flight lookup returns its boarding place."""
        started.set()
        await release.wait()
        return [MATCH]

    monkeypatch.setattr(api, "async_nearby", resolve)
    fetch = AsyncMock()
    monkeypatch.setattr(api, "async_board", fetch)
    job = asyncio.create_task(cache.get(None, POLE))
    await started.wait()
    with pytest.raises(api.RateLimited), cache.request():
        raise api.RateLimited("120")
    release.set()
    with pytest.raises(api.TransitousError, match="cooling"):
        await job
    fetch.assert_not_awaited()


async def test_failed_selections_leave_no_locks(monkeypatch):
    cache = board.Boards()
    lookup = AsyncMock(side_effect=api.TransitousError("no match"))
    monkeypatch.setattr(api, "async_nearby", lookup)
    for index in range(100):
        with pytest.raises(api.TransitousError, match="no match"):
            await cache.get(None, board.Stop(52.23, 21.01, str(index), "01", False))
    assert lookup.await_count == 100
    assert not cache._locks


async def test_temporary_stops_are_bounded_and_expire_while_idle(monkeypatch):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    monkeypatch.setattr(board, "MAX_STOPS", 3)
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[MATCH]))
    monkeypatch.setattr(api, "async_schedule", AsyncMock(return_value=api.BoardPage((), None)))
    monkeypatch.setattr(api, "async_board", AsyncMock(return_value=api.BoardPage((), None)))
    cache = board.Boards(asyncio.get_running_loop())
    window = timetable.window(datetime(2026, 12, 24, tzinfo=UTC))
    for index in range(20):
        stop = board.Stop(52.23, 21.01 + index / 1_000_000, "Test", "01", False)
        await cache.timetable(None, stop, *window)
        await cache.get(None, stop)
    assert len(cache._locations) == len(cache._pages) == len(cache._schedules) == 3
    assert POLE not in cache._locations
    assert not cache._locks
    for clock[0], (live, schedules, locations) in [(60, (0, 3, 3)), (3600, (0, 0, 3)), (86400, (0, 0, 0))]:
        assert cache._expiry is not None
        cache._expire()
        assert len(cache._pages) == live
        assert len(cache._schedules) == schedules
        assert len(cache._locations) == locations
    assert cache._expiry is None


async def test_cancelling_a_waiter_keeps_the_shared_fetch(monkeypatch):
    entered = asyncio.Event()
    release = asyncio.Event()

    async def delayed(*args, **kwargs):
        """Keep the request open across a cancellation and another arrival."""
        entered.set()
        await release.wait()
        return api.BoardPage((), None)

    fetch = AsyncMock(side_effect=delayed)
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[MATCH]))
    monkeypatch.setattr(api, "async_board", fetch)
    cache = board.Boards()
    first = asyncio.create_task(cache.get(None, POLE))
    await entered.wait()
    # A different pole finishes while the first one still needs its location and lock.
    other = board.Stop(52.23001, 21.01, "Test", "01", False)
    monkeypatch.setattr(api, "async_schedule", AsyncMock(return_value=api.BoardPage((), None)))
    monkeypatch.setattr(board, "MAX_STOPS", 1)
    await cache.timetable(None, other, *timetable.window(datetime(2026, 12, 24, tzinfo=UTC)))
    assert cache.boarding_id(POLE) == MATCH["stopId"]
    waiting = asyncio.create_task(cache.get(None, POLE))
    cancelled = asyncio.create_task(cache.get(None, POLE))
    await asyncio.sleep(0)
    cancelled.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled
    last = asyncio.create_task(cache.get(None, POLE))
    await asyncio.sleep(0)
    release.set()
    results = await asyncio.gather(first, waiting, last)
    assert results[0][0] is results[1][0] is results[2][0]
    fetch.assert_awaited_once()
    assert not cache._locks


async def test_ws_keeps_supplements_separate_from_primary_departures(client):
    hass, connection, _ = client
    at = datetime(2026, 12, 28, tzinfo=UTC)
    rows = (
        api.Departure("test", "late", "000", "Test", at, None, False, detail_estimated=at + timedelta(minutes=4)),
        api.Departure("test", "primary", "000", "Test", at, at, False),
        api.Departure("test", "cancel", "000", "Test", at, None, False, wheelchair_confirmed=True, detail_cancelled=True),
    )
    hass.data[card._CACHE].get.return_value = api.BoardPage(rows, None), 0
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    forecast, primary, cancelled = connection.send_result.call_args.args[1]["rows"]
    assert forecast["estimated"] is None
    assert forecast["zbiorkom"] == {"estimated": (at + timedelta(minutes=4)).isoformat(), "cancelled": False}
    assert primary["estimated"] == at.isoformat()
    assert "zbiorkom" not in primary
    assert cancelled["cancelled"] is False
    assert cancelled["wheelchair"] is True
    assert cancelled["zbiorkom"] == {"estimated": None, "cancelled": True}


@pytest.mark.parametrize("live", [True, False])
async def test_service_retry_is_bounded_and_scoped_to_stop_and_operation(monkeypatch, live):
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    other = board.Stop.from_sensor({**ATTRS, "Stop, Number": "02"})
    candidates = [MATCH, dict(MATCH, name="Test 02", stopId="pl-Warszawa_other")]
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=candidates))
    cache = board.Boards()
    window = timetable.window(datetime(2026, 12, 24, tzinfo=UTC))
    page = api.BoardPage((), None)
    affected = AsyncMock(side_effect=[api.ServiceUnavailable("999999"), page, page])
    independent = AsyncMock(return_value=page)
    monkeypatch.setattr(api, "async_board", affected if live else independent)
    monkeypatch.setattr(api, "async_schedule", independent if live else affected)

    async def fetch(pole, is_live):
        """Use the public cache entry points for both live and scheduled calls."""
        if is_live:
            return (await cache.get(None, pole))[0]
        return await cache.timetable(None, pole, *window)

    with pytest.raises(api.ServiceUnavailable):
        await fetch(POLE, live)
    clock[0] = 599
    with pytest.raises(api.TransitousError, match="cooling down"):
        await fetch(POLE, live)
    with cache.request():
        assert cache.boarding_id(POLE) == MATCH["stopId"]
    assert await fetch(POLE, not live) == page
    assert await fetch(other, live) == page
    clock[0] = 600
    assert await fetch(POLE, live) == page
    assert affected.await_count == 3
    independent.assert_awaited_once()


async def test_timetable_only_response_marks_forecast_outage(client):
    hass, connection, _ = client
    boards = hass.data[card._CACHE]
    boards.get.return_value = api.BoardPage((), None), 0
    boards.diagnostics.return_value = {"zbiorkom": "timeout"}
    await card.websocket_board.__wrapped__(hass, connection, MSG)
    assert connection.send_result.call_args.args[1] == {"age": 0, "rows": [], "forecast_unavailable": True}
