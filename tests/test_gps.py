"""Synthetic GTFS-RT snapshots, GPS health and failure isolation without network access."""

import asyncio
import logging
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.ztm_warsaw import board, client, diagnostics, geo_location, gps, gps_notice, vehicle_sensor
from custom_components.ztm_warsaw.providers import gps_wire as wire, transitous
from custom_components.ztm_warsaw.models import ZTMDepartureDataReading

from custom_components.ztm_warsaw.providers.gps_backup import DUTIES, POSITIONS, parse_zbiorkom
from custom_components.ztm_warsaw.providers.gps_schedule import parse_mkuran
from tests.compat.gps_fixture import LATER, NOW, STAMP, TRIP, _assignment, _event, _field, _fleet, _header, _report


NIGHT = "20261223_23:55_pl-Warszawa_2026-12-23:N64:PcS:135:2355"
AFTER_MIDNIGHT = NIGHT.replace("23:55", "24:55").replace("2355", "2455")


def _next_run(*, start=b"24:55:00", stamp=STAMP, day=b"20261223", line=b"n64", vehicle=b"3:TEST",
              number=b"TEST", relation=0, sequence=0, stop_status=0, entity_fields=b""):
    """Describe a later run in a combined GTFS-RT report, separate from the GPS observation."""
    trip = _field(1, b"later") + _field(2, start) + _field(3, day) + _field(4, relation) + _field(5, line)
    descriptor = _field(1, vehicle) + _field(2, number)
    stop = _field(1, sequence) + _field(5, stop_status)
    update = _field(1, trip) + _field(2, stop) + _field(3, descriptor) + _field(4, stamp)
    return _field(2, _field(3, update) + entity_fields)


def test_night_assignment_across_midnight_and_turnaround(runtime):
    hass, feed, clock = runtime
    data = _header() + _next_run() + _assignment(line=b"n64", start=b"23:36:00")
    data += _next_run(start=b"23:55:00") + _next_run()
    fleet = _fleet(_report(routeName="N64", brigade="135", headsign="Depot", stamp=STAMP - 10))
    schedule = {(NIGHT, "Centre"), (AFTER_MIDNIGHT, "Terminus")}
    snapshot = parse_zbiorkom(data, fleet, {"N64"}, STAMP, schedule)
    assert snapshot.received == snapshot.usable == 1
    (bus,) = snapshot.positions
    assert bus.trip_id is None
    assert bus.upcoming_trips == (NIGHT, AFTER_MIDNIGHT)
    feed._accept(snapshot, {"N64"})
    assert feed.diagnostics("N64")["matched_on_line"] == 1
    pins = geo_location.LineVehicles(hass, "N64", feed, MagicMock())
    pins._update()
    pin = pins._pins["TEST"]
    assert "Trip ID" not in pin.extra_state_attributes
    assert pin.extra_state_attributes["Upcoming trip IDs"] == [NIGHT, AFTER_MIDNIGHT]
    assert pin.extra_state_attributes["Trip match"] == "schedule"
    assert feed.find("N64", NIGHT).number == feed.find("N64", AFTER_MIDNIGHT).number == "TEST"
    feed._positions = (bus, replace(bus, number="OTHER"))
    assert feed.find("N64", NIGHT) is None
    feed._positions = (bus,)
    clock[0] = 80
    pins._update()
    assert feed.find("N64", NIGHT) is None
    assert "Upcoming trip IDs" not in pin.extra_state_attributes
    assert "Trip match" not in pin.extra_state_attributes


def test_withdrawn_assignment_never_replaces_the_current_trip(runtime):
    _, feed, _ = runtime
    data = _header() + _assignment(line=b"n64", start=b"23:55:00")
    fleet = _fleet(_report(routeName="N64", brigade="135"))
    schedule = {(NIGHT, "Centre"), (AFTER_MIDNIGHT, "Terminus")}
    for update in (_next_run(), b""):
        snapshot = parse_zbiorkom(data + update, fleet, {"N64"}, STAMP, schedule)
        feed._accept(snapshot, {"N64"})
        assert feed.find("N64", NIGHT).trip_id == NIGHT
        assert (feed.find("N64", AFTER_MIDNIGHT) is not None) == bool(update)


@pytest.mark.parametrize("change", [
    {"number": b"OTHER"}, {"vehicle": b"3:OTHER"}, {"day": b"20261224"}, {"stamp": STAMP - 1},
    {"line": b"n65"}, {"relation": 3}, {"sequence": 1}, {"stop_status": 1}, {"start": b"00:55:00"},
    {"entity_fields": _field(2, 1)},  # deleted update
    {"entity_fields": _field(4, b"")},  # conflicting entity types
])
def test_unconfirmed_future_trip_keeps_only_the_position(change):
    data = _header() + _assignment(line=b"n64", start=b"23:36:00") + _next_run(**change)
    data += _field(2, _field(3, b"bad"))
    fleet = _fleet(_report(routeName="N64", brigade="135"))
    snapshot = parse_zbiorkom(data, fleet, {"N64"}, STAMP, {(AFTER_MIDNIGHT, "Centre")})
    (bus,) = snapshot.positions
    assert bus.upcoming_trips == ()
    assert bus.assignment_time is None


@pytest.mark.parametrize("start", [b"broken", b"25:10:00", b"23:36:00"])
def test_invalid_or_excessive_assignments_do_not_create_trips(start):
    data = _header() + _assignment(line=b"n64", start=start)
    fleet = _fleet(_report(routeName="N64", brigade="135"))
    schedule = set()
    for minute in range(8):
        schedule.add((f"20261223_24:0{minute}_pl-Warszawa_2026-12-23:N64:PcS:135:240{minute}", "Centre"))
        data += _next_run(start=f"24:0{minute}:00".encode())
    (bus,) = parse_zbiorkom(data, fleet, {"N64"}, STAMP, schedule).positions
    assert bus.upcoming_trips == ()


def test_night_trip_preserves_service_date_and_exact_duty(runtime):
    _, feed, _ = runtime
    raw = _header() + _event(line=b"N64", start=b"2455", duty=b"132")
    raw += _event(number=b"OTHER", line=b"N64", start=b"2455", duty=b"134")
    feed._positions = wire.parse(raw, {"N64"}, STAMP).positions
    key = "20261223_24:55_pl-Warszawa_2026-12-23:N64:PcS:132:2455"
    assert feed.find("N64", key).number == "TEST"
    assert feed.find("N64", key.replace("132", "133")) is None
    assert feed.find("N64", key.replace("20261223_24", "20261224_00")) is None


def test_inconsistent_or_cancelled_trips_do_not_claim_a_departure():
    raw = _header() + _event(line=b"L-8", duty=b"M2")
    raw += _event(day=b"20261222") + _event(relationship=3) + _event(start=b"1260")
    snapshot = wire.parse(raw, {"151", "L-8"}, STAMP)
    assert snapshot.usable == 2
    assert snapshot.positions[0].line == "L-8"
    assert snapshot.positions[1].trip_id is None


def test_matching_explicit_fields_confirm_a_trip(runtime):
    _, feed, _ = runtime
    raw = _header() + _event(extra_fields=_field(5, b"151") + _field(2, b"12:45:00"))
    feed._accept(wire.parse(raw, {"151"}, STAMP), {"151"})
    assert feed.find("151", TRIP).number == "TEST"


@pytest.mark.parametrize(("route", "start", "day"), [
    (b"176", b"12:45:00", b"20261223"),
    (b"151", b"12:45:01", b"20261223"),
    (b"151", b"12:45:00", b"20261222"),
])
def test_conflicting_descriptor_keeps_only_the_line_pin(runtime, route, start, day):
    hass, feed, clock = runtime
    line = route.decode()
    cleanup = MagicMock()
    pins = geo_location.LineVehicles(hass, line, feed, MagicMock(), reconcile=cleanup)
    event = _event(day=day, extra_fields=_field(5, route) + _field(2, start))
    lines = {"151", line}
    for elapsed in (0, 45):
        clock[0] = elapsed
        raw = _header(STAMP + elapsed) + event + _event(line=b"126", number=b"OTHER")
        feed._accept(wire.parse(raw, lines, STAMP + elapsed), lines)
        pins._update()
        assert feed.find("151", TRIP) is None
        assert feed.find(line, None) is None
        assert "Trip ID" not in pins._pins["TEST"].extra_state_attributes
    cleanup.assert_called_once_with({f"vehicle_{line}_TEST"})


@pytest.mark.parametrize("event", [
    _event(day=b"20261222"),
    _event(start=b"1260", extra_fields=_field(5, b"151")),
])
def test_map_only_observation_disputes_fleet_number(runtime, event):
    _, feed, _ = runtime
    raw = _header() + _event() + event
    feed._accept(wire.parse(raw, {"151"}, STAMP), {"151"})
    assert feed.find("151", TRIP) is None
    assert feed.vehicles_of("151") == []
    assert feed.registry_snapshot("151") == (STAMP, {"TEST"})


def test_exact_trip_and_usable_rows_only():
    feed = _header() + _event() + _event(line=b"l11") + _event(stamp=STAMP - 90) + _event(stamp=STAMP + 1)
    feed += _event(lat=float("nan")) + _event(lat=1) + _event(number=b"bad\n") + _event(start=b"12:45:22")
    feed += _field(2, _field(2, 1)) + _field(2, _field(4, _field(5, STAMP)))
    snapshot = wire.parse(feed, {"151"}, STAMP)
    assert (snapshot.received, snapshot.usable) == (10, 2)
    (position,) = snapshot.positions
    assert (position.trip_id, position.number, position.moment) == (TRIP, "TEST", NOW)
    assert wire.parse(feed, {"L11"}, STAMP).positions[0].line == "L11"
    assert wire.parse(_header(), {"151"}, STAMP).positions == ()


@pytest.mark.parametrize("data", [
    b"", b"\x80", b"\xff" * 11, b"\x00", b"\x0b", b"\x0a\xff\x01", b"\x09" + b"x" * 8,
    _header() * 2, _header(incremental=1), _header(STAMP - 90), _header(STAMP + 1),
    _header() + _event(lat=0), _header() + _event(lat=b"x"), _header() + _field(2, _field(4, 2)),
    _header() + _field(1, 0), _header() + _field(2, _field(1, 1) * 65),
])
def test_bad_envelope_or_no_usable_readings_is_not_empty_service(data):
    with pytest.raises(wire.InvalidFeed):
        wire.parse(data, {"151"}, STAMP)


def test_size_bound_before_parsing():
    with pytest.raises(wire.InvalidFeed):
        wire.parse(b"x" * (wire.MAX_BYTES + 1), {"151"}, STAMP)


@pytest.fixture
def http(monkeypatch):
    """Mock HA's session and preserve chunk boundaries."""
    session, response = MagicMock(), MagicMock()
    session.get.return_value.__aenter__.return_value = response
    response.status = 200
    response.headers = {}
    response.content.iter_chunked.return_value.__aiter__.return_value = [_header(), _event()]
    monkeypatch.setattr(client, "async_get_clientsession", lambda _: session)
    monkeypatch.setattr(client, "user_agent", AsyncMock(return_value="synthetic"))
    return session, response


async def test_fixed_request_without_user_location_or_redirects(http, monkeypatch):
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: NOW)
    session, response = http
    hass = MagicMock(async_add_executor_job=asyncio.to_thread)
    assert (await gps.fetch(hass, {"151"}, backup=True)).positions[0].trip_id == TRIP
    session.get.assert_called_once_with(
        "https://mkuran.pl/gtfs/warsaw/vehicles.pb",
        headers={"User-Agent": "synthetic", "Accept-Encoding": "identity", "Cache-Control": "no-cache"},
        allow_redirects=False, auto_decompress=False,
    )
    response.content.iter_chunked.return_value.__aiter__.return_value = [b"invalid"]
    with pytest.raises(gps.FeedError, match="invalid snapshot"):
        await gps.fetch(hass, {"151"}, backup=True)
    response.content.iter_chunked.return_value.__aiter__.return_value = [bytes(wire.MAX_BYTES), b"x"]
    with pytest.raises(gps.FeedError, match="too large"):
        await gps.fetch(hass, {"151"}, backup=True)
    response.headers = {"Content-Encoding": "gzip"}
    with pytest.raises(gps.FeedError, match="encoding"):
        await gps.fetch(hass, {"151"}, backup=True)


@pytest.mark.parametrize("status, delay", [(429, 120), (503, 120), (302, 0)])
async def test_http_status_and_retry_without_payload(http, status, delay):
    _, response = http
    response.status = status
    response.headers = {"Retry-After": "120"}
    with pytest.raises(gps.FeedError, match=f"HTTP {status}") as caught:
        await gps.fetch(None, {"151"})
    assert caught.value.delay == delay
    response.content.iter_chunked.assert_not_called()


@pytest.mark.parametrize("failure", [TimeoutError, aiohttp.ClientConnectionError])
async def test_transport_error_text_is_not_propagated(http, failure):
    session, _ = http
    session.get.side_effect = failure("private text")
    with pytest.raises(gps.FeedError) as caught:
        await gps.fetch(None, {"151"})
    assert "private" not in str(caught.value)


_MAINTENANCE = (
    "<html><title>Niedostępność serwisu</title><p>Serwis chwilowo niedostępny</p>"
    "<p>Aktualnie prowadzone są\n prace serwisowe</p></html>"
).encode()


@pytest.fixture
def portal(monkeypatch):
    """Keep municipal traffic separate from both mocked GPS downloads."""
    session, response = MagicMock(), MagicMock()
    session.get.return_value.__aenter__.return_value = response
    response.status = 200
    response.content_type = "text/html"
    response.headers = {}
    response.content.iter_chunked.return_value.__aiter__.return_value = [_MAINTENANCE[:57], _MAINTENANCE[57:]]
    monkeypatch.setattr(client, "async_get_clientsession", lambda _: session)
    monkeypatch.setattr(client, "user_agent", AsyncMock(return_value="synthetic"))
    return session, response


@pytest.fixture
def runtime(monkeypatch, portal):
    """A controllable HA clock and scheduler with one shared GPS service."""
    clock = [0]
    hass = MagicMock(data={})
    hass.async_create_task = asyncio.create_task
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: NOW + timedelta(seconds=clock[0]))
    monkeypatch.setattr(gps, "monotonic", lambda: clock[0])
    monkeypatch.setattr(gps_notice, "monotonic", lambda: clock[0])
    monkeypatch.setattr(gps, "async_track_time_interval", MagicMock())
    monkeypatch.setattr(gps, "async_call_later", MagicMock())
    return hass, gps.gps_feed(hass), clock


async def test_subscriptions_coalesce_expire_and_stop(runtime, monkeypatch):
    hass, feed, clock = runtime
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    ready = asyncio.Event()

    async def delayed(_hass, lines, *, assignments):
        """Keep the request open across a simultaneous second subscription."""
        assert lines == {"151", "152"}
        assert assignments is feed._assignments
        await ready.wait()
        return snapshot

    fetch = AsyncMock(side_effect=delayed)
    monkeypatch.setattr(gps, "fetch", fetch)
    a = feed.subscribe(lambda: "151", MagicMock())
    b = gps.gps_feed(hass).subscribe(lambda: "152", MagicMock())
    await asyncio.sleep(0)
    await feed.poll()
    ready.set()
    await asyncio.sleep(0)
    fetch.assert_awaited_once()
    gps.async_track_time_interval.assert_called_once()
    assert feed.has_polled("151")
    assert feed.find("151", TRIP).number == "TEST"
    assert feed.find("152", TRIP) is None
    clock[0] = 90
    gps.async_call_later.call_args.args[2](NOW)
    assert not feed.vehicles_of("151")
    assert not feed.has_polled("151")
    a()
    assert feed._unsub
    b()
    assert feed._unsub is None
    await feed.poll()
    fetch.assert_awaited_once()


async def test_stalled_feed_rechecks_without_publishing_old_positions(runtime, http, monkeypatch):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    _, response = http
    chunks = response.content.iter_chunked.return_value.__aiter__
    chunks.return_value = [_header(STAMP - 1348), _event(stamp=STAMP - 1348)]
    feed._wants[lambda: "151"] = MagicMock()
    for elapsed in (0, 30, 90, 150):
        clock[0] = elapsed
        await feed.poll()
        assert not feed.vehicles_of("151")
        assert not feed.has_polled("151")
    report = feed.diagnostics("151")
    assert report["consecutive_failures"] == 4
    assert report["last_error"] == "snapshot is 1498s old (limit 90s)"
    assert report["retry_in_seconds"] == 60
    coordinator = MagicMock(line="151")
    coordinator.known.return_value = [ZTMDepartureDataReading(dt=NOW, trip_id=TRIP, kierunek="Centre")]
    hass.config_entries.async_entries.return_value = [SimpleNamespace(runtime_data={"coordinator": coordinator})]
    stamp = STAMP + 210
    monkeypatch.setattr(gps, "_download", AsyncMock(side_effect=[
        _header(stamp) + _assignment(stamp=stamp), _fleet(_report(stamp=stamp)),
    ]))
    clock[0] = 210
    await feed.poll()
    assert feed.find("151", TRIP).number == "TEST"
    assert not feed.failed


async def test_outage_and_recovery_only_logged_once(runtime, monkeypatch, caplog):
    hass, feed, clock = runtime
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    fetch = AsyncMock(side_effect=[
        gps.FeedError("HTTP 429", 120), gps.FeedError("HTTP 503", 180), gps.FeedError("timeout"), snapshot,
    ])
    monkeypatch.setattr(gps, "fetch", fetch)
    caplog.set_level(logging.INFO, logger=gps.__name__)
    stop = feed.subscribe(lambda: "151", MagicMock())
    await asyncio.sleep(0)
    assert feed.failed
    clock[0] = 30
    await feed.poll()
    assert fetch.await_count == 2
    assert feed.outage("151")
    assert not feed.outage("152")
    assert feed.diagnostics("151")["backup_error"] == "HTTP 503"
    clock[0] = 120
    await feed.poll()
    assert fetch.await_count == 3
    entry = SimpleNamespace(data={"line": "151"}, options={"gps_map": True}, version=2, subentries={},
                            state=SimpleNamespace(value="loaded"), title="Synthetic")
    result = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    assert result["gps"]["consecutive_failures"] == 2
    assert result["gps"]["last_error"] == "timeout"
    assert result["gps"]["retry_in_seconds"] == 60
    clock[0] = 180
    await feed.poll()
    assert not feed.failed
    assert "HTTP 429" in caplog.text
    assert "120 s" in caplog.text
    assert caplog.text.count("Backup GPS from mkuran.pl also failed (HTTP 503)") == 1
    assert "180 s" in caplog.text
    assert caplog.text.count("GPS unavailable") == caplog.text.count("GPS recovered") == 1
    assert "TEST" not in caplog.text
    assert TRIP not in caplog.text
    stop()


async def test_unload_during_fetch_discards_response(runtime, monkeypatch):
    _, feed, _ = runtime
    future = asyncio.Future()

    async def delayed(*_, assignments):
        """Simulate a late result after the entity goes away."""
        return await future

    monkeypatch.setattr(gps, "fetch", delayed)
    stop = feed.subscribe(lambda: "151", MagicMock())
    await asyncio.sleep(0)
    stop()
    future.set_result(wire.parse(_header() + _event(), {"151"}, STAMP))
    await asyncio.sleep(0)
    assert not feed.has_polled("151")
    assert not feed.vehicles_of("151")


def test_distance_needs_unambiguous_matching_trip(runtime):
    _, feed, _ = runtime
    row = ZTMDepartureDataReading(dt=NOW + timedelta(minutes=5), trip_id=TRIP)
    coordinator = MagicMock(line="151", stop_id="1234", stop_nr="01", walking_minutes=0)
    coordinator.upcoming.return_value = [row]
    sensor = vehicle_sensor.ZTMVehicleDistanceSensor(coordinator, feed)
    sensor._stop_info = MagicMock(return_value={"szer_geo": "52.231", "dlug_geo": "21.01"})
    vehicle = wire.parse(_header() + _event(), {"151"}, STAMP).positions[0]
    for other in (vehicle, replace(vehicle, number="SECOND"), replace(vehicle, trip_id="different")):
        feed._positions = (vehicle, other)
        assert sensor.native_value is None
    feed._positions = (vehicle,)
    assert 110 <= sensor.native_value <= 112
    assert sensor.extra_state_attributes["Status"] == "tracking"
    assert "Miasto Stołeczne Warszawa" in sensor.attribution
    assert NOW.isoformat() in sensor.attribution
    feed._positions = ()
    feed._failure(gps.FeedError("timeout"))
    assert sensor.extra_state_attributes["Status"] == "gps_unavailable"
    assert sensor.attribution == vehicle_sensor.GPS_ATTRIBUTION
    coordinator.upcoming.return_value = [replace(row, trip_id=None)]
    assert sensor.extra_state_attributes["Status"] == "no_trip"


async def test_distance_only_does_not_poll_for_a_distant_departure(runtime, monkeypatch):
    _, feed, _ = runtime
    fetch = AsyncMock()
    monkeypatch.setattr(gps, "fetch", fetch)
    stop = feed.subscribe(lambda: None, MagicMock())
    await feed.poll()
    stop()
    fetch.assert_not_awaited()

@pytest.mark.parametrize("resubscribe", [False, True])
async def test_departed_line_cannot_reuse_a_poll_while_another_stays(runtime, monkeypatch, resubscribe):
    _, feed, clock = runtime
    snapshot = wire.parse(_header() + _event(), {"151", "152"}, STAMP)
    pending = asyncio.Event()

    async def delayed(_hass, lines, *, assignments):
        """Hold the second snapshot until the original subscriber has left."""
        if clock[0] == 30:
            await pending.wait()
        return snapshot

    monkeypatch.setattr(gps, "fetch", delayed)
    leave = feed.subscribe(lambda: "151", MagicMock())
    other = feed.subscribe(lambda: "152", MagicMock())
    await asyncio.sleep(0)
    assert feed.has_polled("151")
    assert feed.has_polled("152")
    clock[0] = 30
    request = asyncio.create_task(feed.poll())
    await asyncio.sleep(0)
    leave()
    after_unload = feed.has_polled("151"), feed.vehicles_of("151")
    if resubscribe:
        leave = feed.subscribe(lambda: "151", MagicMock())
    pending.set()
    await request
    assert after_unload == (False, [])
    assert not feed.has_polled("151")
    assert not feed.vehicles_of("151")
    assert feed.has_polled("152")
    if not resubscribe:
        leave = feed.subscribe(lambda: "151", MagicMock())
    clock[0] = 60
    await feed.poll()
    assert feed.has_polled("151")
    assert feed.find("151", TRIP).number == "TEST"
    leave()
    other()


def test_trip_must_be_unique_before_excluding_duplicate_vehicle_numbers(runtime):
    _, feed, _ = runtime
    vehicle = wire.parse(_header() + _event(), {"151"}, STAMP).positions[0]
    other = replace(vehicle, number="B")
    feed._positions = (vehicle, other, replace(other, trip_id="different"))
    assert feed.vehicles_of("151") == [vehicle]
    assert feed.find("151", TRIP) is None

def test_reload_keeps_custom_pin_and_device_settings(monkeypatch):
    hass, registry, devices = MagicMock(), MagicMock(), MagicMock()
    entry = SimpleNamespace(entry_id="test", options={"gps_map": True})
    device = SimpleNamespace(name_by_user=None, area_id=None, labels=set(), disabled_by=None)
    devices.async_get.return_value = device
    pin = SimpleNamespace(
        unique_id="vehicle_151_TEST", entity_id="geo_location.line_151_test", platform="ztm_warsaw",
        domain="geo_location", name="My bus", icon=None, area_id=None, labels=set(), aliases=set(),
        disabled_by=None, hidden_by=None, options={}, device_id="test",
    )
    monkeypatch.setattr(geo_location.er, "async_get", lambda _: registry)
    monkeypatch.setattr(geo_location.dr, "async_get", lambda _: devices)
    monkeypatch.setattr(geo_location.er, "async_entries_for_config_entry", lambda *_: [pin])
    monkeypatch.setattr(geo_location.er, "async_entries_for_device", lambda *_: [])
    geo_location._forget_vehicles(hass, entry, set())
    pin.name = None
    pin.original_name = "Line 151 Brigade 12 → Test"
    pin.entity_id = "geo_location.line_151_brigade_12_test"
    assert not geo_location._custom_pin(pin)
    pin.name = "My bus"
    assert geo_location._custom_pin(pin)
    pin.name = None
    pin.aliases = ["Favourite"]
    geo_location._forget_vehicles(hass, entry, set())
    pin.aliases = []
    pin.options = {"conversation": {"should_expose": True}}
    geo_location._forget_vehicles(hass, entry, set())
    registry.async_remove.assert_not_called()
    device.name_by_user = "My line"
    pin.options = {"conversation": {"should_expose": False}}
    pin.entity_id = "geo_location.line_151_vehicles_map_test"
    assert not geo_location._custom_pin(pin)
    pin.entity_id = "geo_location.line_151_vehicles_map_mine"
    assert geo_location._custom_pin(pin)
    pin.entity_id = "geo_location.line_151_vehicles_map_line_151_test"
    geo_location._forget_vehicles(hass, entry, set())
    registry.async_remove.assert_called_once_with(pin.entity_id)
    devices.async_remove_device.assert_not_called()
    registry.async_remove.reset_mock()
    device.name_by_user = None
    geo_location._forget_vehicles(hass, entry, set())
    registry.async_remove.assert_called_once_with(pin.entity_id)
    devices.async_remove_device.assert_called_once_with("test")


def test_map_must_drop_the_trip_link_when_a_second_vehicle_claims_it(runtime):
    hass, feed, _ = runtime
    vehicle = wire.parse(_header() + _event(), {"151"}, STAMP).positions[0]
    vehicle = replace(vehicle, brigade="01A")
    plan = geo_location.Planned("Test", None, None)
    pins = geo_location.LineVehicles(hass, "151", feed, MagicMock(), lambda _: plan)
    feed._positions = (vehicle,)
    pins._update()
    pin = pins._pins["TEST"]
    assert pin.extra_state_attributes["Trip ID"] == TRIP
    assert pin._full_name == "Brigade 01A → Test"
    feed._positions = (vehicle, replace(vehicle, number="OTHER"))
    pins._update()
    assert pins._pins["TEST"] is pin
    for number, current in pins._pins.items():
        assert current._full_name == f"Vehicle {number}"
        assert {"Trip ID", "Brigade", "Direction"}.isdisjoint(current.extra_state_attributes)


async def test_clean_changed_fleet_only_after_success(runtime):
    hass, feed, clock = runtime
    cleanup = MagicMock()
    pins = geo_location.LineVehicles(hass, "151", feed, MagicMock(), reconcile=cleanup)
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    feed._accept(snapshot, {"151"})
    pins._update()
    pins._update()
    cleanup.assert_not_called()
    clock[0] = 45
    feed._accept(replace(snapshot, timestamp=STAMP + 45), {"151"})
    pins._update()
    cleanup.assert_called_once_with({"vehicle_151_TEST"})

    # The position expires while the second feed header is still fresh.
    clock[0] = 90
    feed._publish()
    pins._update()
    await asyncio.sleep(0)
    assert not pins._pins
    assert feed.has_polled("151")
    assert feed.registry_snapshot("151") == (STAMP + 45, {"TEST"})
    cleanup.assert_called_once()
    empty = wire.Snapshot(STAMP + 90, 1, 0, (), verified_lines=frozenset({"151"}))
    feed._accept(empty, {"151"})
    pins._update()
    feed._accept(empty, {"151"})
    pins._update()
    feed._failure(gps.FeedError("timeout"))
    pins._update()
    cleanup.assert_called_once()
    clock[0] = 120
    feed._accept(replace(empty, timestamp=STAMP + 120), {"151"})
    pins._update()
    cleanup.assert_called_once()
    clock[0] = 150
    feed._accept(replace(empty, timestamp=STAMP + 150), {"151"})
    pins._update()
    cleanup.assert_called_with(set())


def test_exact_trip_keeps_direction_on_long_routes_and_changes_at_turnaround(monkeypatch):
    reading = SimpleNamespace(dt=NOW + timedelta(minutes=55), trip_id=TRIP, kierunek="Test A")
    coordinator = MagicMock()
    coordinator.known.return_value = [reading]
    monkeypatch.setattr(geo_location.dt_util, "utcnow", lambda: NOW)
    monkeypatch.setattr(geo_location, "runtimes", lambda _: {"one": {"coordinator": coordinator}})
    distant = geo_location.planned_of(None, TRIP)
    assert geo_location._nearest_departure(coordinator, TRIP, NOW) == (timedelta(minutes=55), reading)
    assert geo_location._nearest_departure(coordinator, "other", NOW) is None
    vehicle = wire.parse(_header() + _event(), {"151"}, STAMP).positions[0]
    assert distant == geo_location.Planned("Test A", None, None)
    pin = geo_location.VehiclePin(None, "151", vehicle, distant)
    assert pin.extra_state_attributes["Direction"] == "Test A"
    assert {"Scheduled at", "Scheduled departure"}.isdisjoint(pin.extra_state_attributes)
    plan = geo_location.Planned("Test A", "Test", "12:55")
    assert pin._full_name == "Vehicle TEST → Test A"
    pin.move(replace(vehicle, brigade="012"), plan)
    assert pin._full_name == "Brigade 012 → Test A"
    assert pin.extra_state_attributes["Brigade"] == "012"
    pin.move(replace(vehicle, trip_id="other"), replace(plan, direction="Test B"))
    assert "Brigade" not in pin.extra_state_attributes
    assert pin._full_name == "Vehicle TEST → Test B"
    pin.move(replace(vehicle, trip_id="unknown"))
    assert pin._full_name == "Vehicle TEST"
    assert "Direction" not in pin.extra_state_attributes


def test_vehicle_accessibility_is_scoped_to_the_matching_descriptor():
    data = _header() + b"".join(_event(number=str(i).encode(), access=i) for i in range(5))
    assert [v.wheelchair for v in wire.parse(data, {"151"}, STAMP).positions] == [0, 1, 2, 3]


def test_move_fleet_device_without_detaching_the_last_owner():
    """Both registry generations retain the device and repeated setup stays safe."""
    devices = MagicMock()
    legacy = SimpleNamespace(id="bus")
    geo_location._move_device(devices, legacy, "line", "fleet")
    assert [call.kwargs for call in devices.async_update_device.call_args_list] == [
        {"add_config_entry_id": "line", "add_config_subentry_id": "fleet"},
        {"remove_config_entry_id": "line", "remove_config_subentry_id": None},
    ]
    devices.reset_mock()
    current = SimpleNamespace(id="bus", config_subentry_id=None)
    geo_location._move_device(devices, current, "line", "fleet")
    current.config_subentry_id = "fleet"
    geo_location._move_device(devices, current, "line", "fleet")
    devices.async_update_device.assert_called_once_with("bus", new_config_subentry_id="fleet")


def test_fleet_group_scopes_device_lookup_to_the_line_entry(monkeypatch):
    """Only move the matching fleet device within this entry, leaving stop devices alone."""
    devices = MagicMock(spec=["async_update_device"])
    stop = SimpleNamespace(identifiers={("ztm_warsaw", "stop_151")})
    fleet = SimpleNamespace(id="fleet-device", identifiers={("ztm_warsaw", "vehicles_151")}, config_subentry_id=None)
    lookup = MagicMock(return_value=[stop, fleet])
    monkeypatch.setattr(geo_location.dr, "async_get", lambda _: devices)
    monkeypatch.setattr(geo_location.dr, "async_entries_for_config_entry", lookup)
    monkeypatch.setattr(geo_location.er, "async_get", lambda _: None)
    monkeypatch.setattr(geo_location.er, "async_entries_for_config_entry", lambda *_: [])
    monkeypatch.setattr(geo_location, "vehicles_id", lambda _: "fleet")
    entry = SimpleNamespace(entry_id="line-entry")
    assert geo_location._fleet_group(None, entry, "151") == "fleet"
    lookup.assert_called_once_with(devices, "line-entry")
    devices.async_update_device.assert_called_once_with("fleet-device", new_config_subentry_id="fleet")
    devices.reset_mock()
    lookup.return_value = [stop]
    assert geo_location._fleet_group(None, entry, "151") == "fleet"
    devices.async_update_device.assert_not_called()


def test_closest_stop_and_motion_across_observations(monkeypatch):
    first = MagicMock(stop_nr="01", stop_id="1234")
    first.data.stop_info = {"nazwa_zespolu": "Test"}
    row = ZTMDepartureDataReading(kierunek="East", trip_id=TRIP, dt=NOW)
    first.known.return_value = [row, replace(row, dt=NOW + timedelta(minutes=3))]
    other = MagicMock()
    other.known.return_value = []
    monkeypatch.setattr(geo_location.dt_util, "utcnow", lambda: NOW)
    entry = SimpleNamespace(runtime_data={"units": {"a": {"coordinator": first}, "b": {"coordinator": other}}})
    assert geo_location.planned_of(entry, "absent") is None
    plan = geo_location.planned_of(entry, TRIP)
    assert plan.stop == "Test 01"
    vehicle = wire.parse(_header() + _event(), {"151"}, STAMP).positions[0]
    pin = geo_location.VehiclePin(None, "151", vehicle, plan)
    pin.move(replace(vehicle, moment=NOW + timedelta(seconds=1)))
    assert pin._speed is None
    pin.move(replace(vehicle, moment=NOW + timedelta(seconds=31), latitude=vehicle.latitude + 0.001))
    assert pin._course == 0
    assert pin._speed == 13
    pin.move(replace(vehicle, moment=NOW + timedelta(seconds=32), latitude=vehicle.latitude + 1))
    assert pin._speed == 13
    pins = geo_location.LineVehicles(MagicMock(), "151", MagicMock(), MagicMock())
    pins.stop()
    pins.stop()


SCHEDULE = {(TRIP, "Centre"), (LATER, "Centre")}


@pytest.mark.parametrize("position,report,schedule", [
    ({"vehicle": b"4:TEST"}, _report(), SCHEDULE),
    ({"vehicle": b"!"}, _report(), SCHEDULE),
    ({"number": b"OTHER"}, _report(), SCHEDULE),
    ({"relationship": 3}, _report(), SCHEDULE),
    ({"start": b"!"}, _report(), SCHEDULE),
    ({"start": b"12:46:00"}, _report(), SCHEDULE),
    ({}, _report(routeName="152"), SCHEDULE),
    ({}, _report(mode="0"), SCHEDULE),
    ({}, _report(headsign="Other"), SCHEDULE),
    ({}, _report(brigade="4"), SCHEDULE),
    ({}, _report(brigade=None), SCHEDULE),
    ({}, _report(headsign=None), SCHEDULE),
    ({}, _report(stamp=STAMP - 31), SCHEDULE),
    ({}, _report(stamp=STAMP + 1), SCHEDULE),
    ({}, _report(), SCHEDULE | {(TRIP, "Other")}),
    ({}, _report(), SCHEDULE | {(TRIP.replace(":1:", ":01:"), "Centre")}),
    ({}, _report(), {(TRIP.replace("12:45", "12:43"), "Centre")}),
    ({}, _report(), {(TRIP.replace("20261223", "20261224"), "Centre")}),
    ({}, _report(), {("unknown", "Centre")}),
])
def test_unproven_assignment_keeps_only_the_line_pin(position, report, schedule):
    raw = _header() + _assignment(**position)
    pin, = parse_zbiorkom(raw, _fleet(report), {"151"}, STAMP, schedule).positions
    assert pin.number == position.get("number", b"TEST").decode()
    assert pin.trip_id is pin.assignment_time is None


def test_opposing_starts_do_not_need_a_later_trip():
    line = b"176"
    first = "20261223_20:17_pl-Warszawa_2026-12-23:176:PcS:2:2017"
    second = first.replace(":2:", ":4:")
    schedule = {(first, "Metro Bródno"), (second, "Choszczówka")}
    raw = _header()
    for name in (b"A", b"B"):
        raw += _assignment(line=line, number=name, vehicle=b"3:" + name, start=b"20:17:00", key=name)
    fleet = _fleet(_report("B", routeName="176", brigade="4", headsign="Choszczówka"),
                   _report("A", routeName="176", brigade="02", headsign="Metro Bródno"))
    snapshot = parse_zbiorkom(raw, fleet, {"176"}, STAMP, schedule)
    assert [(v.number, v.trip_id) for v in snapshot.positions] == [("A", first), ("B", second)]
    assert snapshot.verified_lines == {"176"}


def test_night_zbiorkom_keeps_the_service_day_and_duty_after_midnight():
    first = "20261223_24:45_pl-Warszawa_2026-12-23:N64:PcS:132:2445"
    raw = _header() + _assignment(line=b"N64", start=b"24:45:00")
    fleet = _fleet(_report(routeName="N64", brigade="132"))
    pin, = parse_zbiorkom(raw, fleet, {"N64"}, STAMP, {(first, "Centre")}).positions
    assert pin.trip_id == first
    wrong_day = first.replace("20261223", "20261224").replace("2026-12-23", "2026-12-24")
    pin, = parse_zbiorkom(raw, fleet, {"N64"}, STAMP, {(wrong_day, "Centre")}).positions
    assert pin.trip_id is None


def test_exact_provider_key_survives_a_45_second_origin():
    key = TRIP.replace("12:45", "12:44")
    schedule = {(key, "Centre"), (key, "Other"), ("unknown", "Centre")}
    primary = _header() + _event() + _event(number=b"X", day=b"20261222")
    first, other = parse_mkuran(primary, {"151"}, STAMP, schedule).positions
    assert first.trip_id == key
    assert other.trip_id is None
    conflict, _ = parse_mkuran(primary, {"151"}, STAMP, SCHEDULE | schedule).positions
    assert conflict.trip_id is None
    raw = _header() + _assignment(vehicle=b"0:TEST")
    report = _fleet(_report(mode="0", stamp=STAMP - 30))
    tram, = parse_zbiorkom(raw, report, {"151"}, STAMP, {(key, "Centre")}).positions
    assert (tram.trip_id, tram.assignment_time) == (key, STAMP - 30)


def test_duplicate_reports_never_certify_the_inventory_or_assign_a_trip():
    raw = _header() + _assignment()
    duties = _fleet(_report(), _report(routeName="120"))
    snapshot = parse_zbiorkom(raw, duties, {"151"}, STAMP, SCHEDULE)
    assert snapshot.positions[0].trip_id is None
    assert not snapshot.verified_lines


def test_partial_or_duplicated_positions_do_not_certify_an_inventory():
    duties = _fleet(_report())
    unmatched = _assignment(number=b"EXTRA", vehicle=b"3:EXTRA")
    for extra in (_assignment(), unmatched):
        positions = _header() + _assignment() + extra
        snapshot = parse_zbiorkom(positions, duties, {"151"}, STAMP, SCHEDULE)
        assert not snapshot.verified_lines


def test_vehicle_between_trips_protects_only_its_own_registration(runtime):
    hass, feed, clock = runtime
    cleanup = MagicMock()
    pins = geo_location.LineVehicles(hass, "151", feed, MagicMock(), reconcile=cleanup)
    for elapsed in (0, 30):
        clock[0] = elapsed
        stamp = STAMP + elapsed
        raw = _header(stamp) + _assignment(stamp=stamp)
        duties = _fleet(_report(stamp=stamp), _report("PAUSED", stamp=stamp, headsign=None),
                        _report("OTHER", stamp=stamp, routeName="152"))
        snapshot = parse_zbiorkom(raw, duties, {"151"}, stamp, SCHEDULE)
        assert snapshot.reported_members == {("151", "TEST"), ("151", "PAUSED")}
        feed._accept(snapshot, {"151"})
        assert feed.registry_snapshot("151") == (stamp, {"TEST", "PAUSED"})
        assert [v.number for v in feed.vehicles_of("151")] == ["TEST"]
        pins._update()
        if elapsed == 0:
            cleanup.assert_not_called()
    cleanup.assert_called_once_with({"vehicle_151_TEST", "vehicle_151_PAUSED"})


def _day_fleet(stamp, *, extra=b"", reports=()):
    """Two independent routes identify an operating daytime network outside the user's lines."""
    raw = _header(stamp) + _assignment(stamp=stamp)
    raw += _assignment(stamp=stamp, line=b"152", vehicle=b"3:SECOND", number=b"SECOND")
    duties = _fleet(_report(stamp=stamp), _report("SECOND", stamp=stamp, routeName="152"), *reports)
    return raw + extra, duties


def test_retire_restored_night_pins_after_two_verified_daytime_polls(runtime):
    hass, feed, clock = runtime
    cleanup = MagicMock()
    layer = geo_location.LineVehicles(hass, "N64", feed, MagicMock(), reconcile=cleanup)
    for elapsed in (0, 0, 30, 60, 90):
        clock[0] = elapsed
        stamp = STAMP + elapsed
        raw, duties = _day_fleet(stamp)
        if elapsed == 30:
            duties = None
        snapshot = parse_zbiorkom(raw, duties, {"N64"}, stamp, {(NIGHT, "Centre")})
        assert not snapshot.positions
        feed._accept(snapshot, {"N64"})
        layer._update()
        if elapsed < 90:
            cleanup.assert_not_called()
    cleanup.assert_called_once_with(set())


def test_quiet_night_cleanup_requires_agreement_across_the_city():
    night = _assignment(stamp=STAMP, line=b"n02", number=b"N", vehicle=b"3:N")
    for raw, duties in [
        _day_fleet(STAMP, extra=night),
        _day_fleet(STAMP, reports=[_report("N", routeName="N02")]),
        _day_fleet(STAMP, reports=[_report("PAUSED", routeName="N64")]),
        _day_fleet(STAMP, reports=[_report("SECOND")]),
        (_header() + _assignment(), _fleet(_report(), _report("OTHER", routeName="152"))),
        (_day_fleet(STAMP)[0], _fleet(_report())),
    ]:
        page = parse_zbiorkom(raw, duties, {"N64"}, STAMP, {(NIGHT, "Centre")})
        assert "N64" not in page.verified_lines


def test_daytime_housekeeping_requires_a_known_gap_in_night_service():
    raw, duties = _day_fleet(STAMP)
    future = NIGHT.replace("20261223", "20261224").replace("2026-12-23", "2026-12-24")
    near = NIGHT.replace("23:55", "12:55").replace("2355", "1255")
    early = NIGHT.replace("23:55", "04:55").replace("2355", "0455")
    for schedule in (set(), {(TRIP, "Other")}, {(future, "Centre")}, {(NIGHT, "Centre"), (near, "Centre")}):
        page = parse_zbiorkom(raw, duties, {"N64"}, STAMP, schedule)
        assert not page.verified_lines
    schedule = {(NIGHT, "Centre"), (early, "Centre")}
    page = parse_zbiorkom(raw, duties, {"N64", "176", "N02"}, STAMP, schedule)
    assert page.verified_lines == {"N64"}
    for hour in (7, 17, 22):
        stamp = int(NOW.replace(hour=hour).timestamp())
        raw, duties = _day_fleet(stamp)
        assert not parse_zbiorkom(raw, duties, {"N64"}, stamp, schedule).verified_lines


def test_cleanup_needs_two_agreeing_zbiorkom_inventories(runtime):
    hass, feed, clock = runtime
    cleanup = MagicMock()
    pins = geo_location.LineVehicles(hass, "151", feed, MagicMock(), reconcile=cleanup)
    feed._accept(wire.parse(_header() + _event(), {"151"}, STAMP), {"151"}, backup=True)
    pins._update()
    for elapsed in (10, 10, 20, 30, 40):
        clock[0] = elapsed
        stamp = STAMP + elapsed
        raw = _header(stamp) + _assignment(stamp=stamp)
        reports = [_report(stamp=stamp)]
        if elapsed == 20:
            reports = [_report("OTHER", stamp=stamp)]
        snapshot = parse_zbiorkom(raw, _fleet(*reports), {"151"}, stamp, SCHEDULE)
        feed._accept(snapshot, {"151"})
        pins._update()
        if elapsed < 40:
            cleanup.assert_not_called()
    cleanup.assert_called_once_with({"vehicle_151_TEST"})


@pytest.mark.parametrize(("failure", "reason"), [
    (TimeoutError("private"), "timeout"),
    (aiohttp.ClientConnectionError("private"), "connection error"),
    (gps.FeedError("HTTP 503", 120), "HTTP 503"),
    (_fleet(_report(stamp=STAMP - 90)), "invalid or stale duty reports"),
    (_fleet({}, _report(mode="2"), _report(number="")), "invalid or stale duty reports"),
    (b"{}", "invalid or stale duty reports"),
    (b"invalid", "invalid or stale duty reports"),
])
async def test_optional_assignments_cannot_block_a_fresh_map(runtime, monkeypatch, failure, reason, caplog):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    coordinator = MagicMock(line="151")
    coordinator.known.return_value = [ZTMDepartureDataReading(dt=NOW, trip_id=key, kierunek="Centre") for key in (TRIP, LATER)]
    hass.config_entries.async_entries.return_value = [SimpleNamespace(runtime_data={"coordinator": coordinator})]
    feed._wants[lambda: "151"] = MagicMock()
    positions = _header() + _assignment()
    download = AsyncMock(side_effect=[positions, failure])
    monkeypatch.setattr(gps, "_download", download)
    await feed.poll()
    assert not feed.failed
    assert not feed.has_polled("151")
    assert feed.diagnostics("151")["assignment_error"] == reason
    assert f"Zbiorkom vehicle assignments unavailable ({reason})" in caplog.text
    vehicle, = feed.vehicles_of("151")
    assert vehicle.number == "TEST"
    assert vehicle.trip_id is None
    assert vehicle.assignment_time is None
    assert feed.find("151", TRIP) is None
    if isinstance(failure, gps.FeedError):
        clock[0] = 30
        download.side_effect = [_header() + _assignment(number=b"NEW")]
        await feed.poll()
        assert download.await_count == 3
        assert feed.vehicles_of("151")[0].number == "NEW"
        assert feed.diagnostics("151")["assignment_error"] == reason
    assert f"Zbiorkom vehicle assignments unavailable ({reason})" in caplog.text
    clock[0] = 120
    stamp = STAMP + 120
    download.side_effect = [
        _header(stamp) + _assignment(stamp=stamp),
        _fleet(_report(stamp=stamp)),
    ]
    await feed.poll()
    assert feed.find("151", TRIP).number == "TEST"
    assert feed.diagnostics("151")["assignment_error"] is None


async def test_rate_limit_on_positions_keeps_the_backup_fresh_without_requesting_duties(runtime, monkeypatch):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    feed._wants[lambda: "151"] = MagicMock()
    elapsed_seconds = (0, 30, 60, 90)
    frames = [_header(STAMP + t) + _event(stamp=STAMP + t) for t in elapsed_seconds]
    download = AsyncMock(side_effect=[gps.FeedError("HTTP 429", 120), *frames])
    monkeypatch.setattr(gps, "_download", download)
    for elapsed in elapsed_seconds:
        clock[0] = elapsed
        await feed.poll()
        report = feed.diagnostics("151")
        assert report["provider"] == "mkuran.pl"
        assert report["primary_error"] == "HTTP 429"
        assert report["retry_in_seconds"] == 120 - elapsed
        assert feed.find("151", TRIP).moment == NOW + timedelta(seconds=elapsed)
        assert not feed.outage("151")
    requests = [item.args[1:] for item in download.await_args_list]
    assert requests == [(POSITIONS, gps.COMBINED_LIMIT), (), (), (), ()]


async def test_empty_city_is_an_outage_but_a_quiet_line_is_a_valid_snapshot(runtime, monkeypatch):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    feed._wants[lambda: "N64"] = MagicMock()
    blank = _header()
    daytime = _header(STAMP + 30) + _assignment(stamp=STAMP + 30)
    reports = _fleet(_report(stamp=STAMP + 30))
    download = AsyncMock(side_effect=[blank, reports, blank, daytime, reports])
    monkeypatch.setattr(gps, "_download", download)
    await feed.poll()
    assert feed.outage("N64")
    assert not feed.has_polled("N64")
    report = feed.diagnostics("N64")
    assert report["primary_error"] == "no vehicle positions across Warsaw"
    assert report["backup_error"] == "no vehicle positions across Warsaw"
    clock[0] = 30
    await feed.poll()
    assert not feed.outage("N64")
    assert not feed.failed
    assert not feed.has_polled("N64")  # no confirmed night inventory
    assert not feed.vehicles_of("N64")
    assert download.await_count == 5


async def test_fresh_file_with_frozen_measurements_cannot_mask_an_outage(runtime, monkeypatch):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    feed._wants[lambda: "151"] = MagicMock()
    backup = _header(STAMP - 3406)
    updates = _fleet(_report(stamp=STAMP - 197))
    frozen = _header(STAMP - 2) + _assignment(stamp=STAMP - 198)
    frozen += _assignment(stamp=STAMP - 197)
    restored = _header(STAMP + 90) + _event(stamp=STAMP + 90)
    download = AsyncMock(side_effect=[frozen, updates, backup, frozen, updates, frozen, updates, restored])
    monkeypatch.setattr(gps, "_download", download)
    await feed.poll()
    assert feed.outage("151")
    assert feed.vehicles_of("151") == []
    report = feed.diagnostics("151")
    assert report["backup_error"] == "snapshot is 3406s old (limit 90s)"
    assert report["primary_error"] == "newest position is 197s old (limit 90s)"
    clock[0] = 30
    await feed.poll()
    assert download.await_count == 5
    clock[0] = 90
    await feed.poll()
    assert feed.find("151", TRIP).number == "TEST"
    assert feed.diagnostics("151")["backup_error"] is None


async def test_night_gps_shares_only_a_fresh_verified_board(runtime, monkeypatch):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    stop = board.Stop(52.23, 21.01, "Test", "01", False)
    boards = hass.data[board.BOARDS_KEY] = board.Boards()
    when = NOW + timedelta(hours=11, minutes=8)
    item = transitous.Departure("pl-Warszawa_test", NIGHT, "N64", "Centre", when, None, False, boarding_duty="135")
    boards._pages[stop] = (0, transitous.BoardPage((item,), None), "no_match")
    reading = ZTMDepartureDataReading(dt=when, trip_id=NIGHT, kierunek="Centre")
    coordinator = MagicMock(line="N64")
    coordinator.known.return_value = [reading]
    hass.config_entries.async_entries.return_value = [SimpleNamespace(runtime_data={"coordinator": coordinator})]
    positions = _header() + _assignment(line=b"n64", start=b"23:53:00")
    duties = _fleet(_report(routeName="N64", brigade="135"))
    request = AsyncMock(side_effect=[positions, duties, positions, duties])
    monkeypatch.setattr(gps, "_download", request)
    assert not boards.night_boardings({"N32"})
    for elapsed in (0, board.LIVE_TTL):
        clock[0] = elapsed
        snapshot = await gps.fetch(hass, {"N64"})
        feed._accept(snapshot, {"N64"})
        assert bool(feed.find("N64", NIGHT)) == (elapsed == 0)
        assert len(feed.vehicles_of("N64")) == 1
    assert request.await_count == 4


async def test_stalled_primary_uses_one_fleet_for_pin_board_distance_and_recovers(runtime, monkeypatch):
    hass, feed, clock = runtime
    hass.async_add_executor_job = asyncio.to_thread
    coordinator = MagicMock(line="151", stop_id="1234", stop_nr="01", walking_minutes=0)
    departure = ZTMDepartureDataReading(dt=NOW + timedelta(minutes=5), trip_id=TRIP, kierunek="Centre")
    coordinator.known.return_value = [departure, replace(departure, trip_id=LATER), replace(departure, trip_id=None)]
    coordinator.upcoming.return_value = [departure]
    entry = SimpleNamespace(runtime_data={"coordinator": coordinator})
    hass.config_entries.async_entries.return_value = [entry, entry]
    feed._wants[lambda: "151"] = MagicMock()
    pins = geo_location.LineVehicles(hass, "151", feed, MagicMock())
    sensor = vehicle_sensor.ZTMVehicleDistanceSensor(coordinator, feed)
    sensor._stop_info = MagicMock(return_value={"szer_geo": "52.231", "dlug_geo": "21.01"})
    expired = _header(STAMP - 2700) + _event()
    updates = _fleet(_report(stamp=STAMP - 10))
    positions = _header() + _assignment()
    backup = _header(STAMP + 90) + _event(stamp=STAMP + 90)
    download = AsyncMock(side_effect=[positions, updates, positions, updates, positions, updates, expired, updates, backup])
    monkeypatch.setattr(gps, "_download", download)
    await feed.poll()
    assert [call.args[1:] for call in download.await_args_list] == [(POSITIONS, gps.COMBINED_LIMIT), (DUTIES, gps.DUTY_LIMIT)]
    assert not feed.failed
    assert feed.has_polled("151")
    assert not feed.outage("151")
    assert feed.diagnostics("151")["provider"] == "zbiorkom.live"
    assert feed.diagnostics("151")["matched_on_line"] == 1
    assert feed.find("151", TRIP).number == "TEST"
    assert feed.find("151", LATER) is None
    pins._update()
    pin = pins._pins["TEST"]
    assert pin.extra_state_attributes["Trip ID"] == TRIP
    assert pin.extra_state_attributes["Trip match"] == "schedule"
    assert 110 <= sensor.native_value <= 112
    assert "zbiorkom.live" in sensor.attribution
    for elapsed in (30, 60):
        clock[0] = elapsed
        await feed.poll()
        assert feed.find("151", TRIP).number == "TEST"
    assert download.await_count == 6
    clock[0] = 80
    feed._publish()
    pins._update()
    assert pins._pins["TEST"] is pin
    assert "Trip ID" not in pin.extra_state_attributes
    assert sensor.native_value is None
    clock[0] = 90
    await feed.poll()
    pins._update()
    assert feed.has_polled("151")
    assert feed.diagnostics("151")["provider"] == "mkuran.pl"
    assert pins._pins["TEST"] is pin
    assert "Trip match" not in pin.extra_state_attributes
    assert "mkuran.pl" in sensor.attribution
    assert 110 <= sensor.native_value <= 112
    assert download.await_count == 9
    for elapsed in (120, 150):
        clock[0] = elapsed
        stamp = STAMP + elapsed
        download.side_effect = [
            _header(stamp) + _assignment(stamp=stamp), _fleet(_report(stamp=stamp)),
            _header(stamp) + _event(stamp=stamp),
        ]
        await feed.poll()
        pins._update()
        assert download.await_count == (12 if elapsed == 120 else 14)
        assert feed.backup_active("151") == (elapsed == 120)
        assert pins._pins["TEST"] is pin
        assert feed.find("151", TRIP).number == "TEST"
        assert 110 <= sensor.native_value <= 112
    assert "zbiorkom.live" in sensor.attribution
    assert pin.extra_state_attributes["Trip match"] == "schedule"
    assert feed.diagnostics("151")["primary_error"] is None


async def test_city_notice_only_during_shared_failure_and_cleared_on_backup_recovery(runtime, portal, monkeypatch):
    _, feed, clock = runtime
    session, _ = portal
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    primary = gps.ExpiredSnapshot("stale")
    blank = gps.ExpiredSnapshot("no vehicle positions across Warsaw")
    recovered = wire.parse(_header(STAMP + 90) + _event(stamp=STAMP + 90), {"151"}, STAMP + 90)
    fetch = AsyncMock(side_effect=[primary, snapshot, primary, blank, primary, recovered, primary, blank])
    monkeypatch.setattr(gps, "fetch", fetch)
    await feed.poll()
    fetch.assert_not_awaited()
    feed._wants = {lambda: "151": MagicMock(), lambda: "152": MagicMock()}
    await feed.poll()
    session.get.assert_not_called()
    assert feed.diagnostics("152")["city_notice"] == "not_checked"
    clock[0] = 30
    await feed.poll()
    session.get.assert_called_once_with(
        "https://dane.um.warszawa.pl/",
        headers={"User-Agent": "synthetic", "Accept-Encoding": "identity", "Cache-Control": "no-cache"},
        allow_redirects=False, auto_decompress=False,
    )
    assert feed.diagnostics("151")["city_notice"] == "maintenance"
    assert feed.diagnostics("152")["city_checked_at"]
    assert feed.outage("152")
    assert not feed.outage("151")  # the previous position is still fresh
    clock[0] = 90
    await feed.poll()
    assert not feed.failed
    assert feed.diagnostics("152")["city_notice"] == "not_checked"
    assert feed.diagnostics("151")["city_checked_at"] is None
    clock[0] = 180
    await feed.poll()
    assert feed.outage("151")
    assert feed.diagnostics("151")["city_notice"] == "not_checked"
    session.get.assert_called_once()


@pytest.mark.parametrize(("status", "content_type", "encoding", "parts", "expected"), [
    (200, "text/html", "identity", [b"<html>Open data</html>"], "no_notice"),
    (200, "text/html", "identity", [b"<html>Service temporarily unavailable</html>"], "no_notice"),
    (200, "text/html", "identity", [_MAINTENANCE.replace(b"<title>", b"<h1>")], "no_notice"),
    (200, "text/html", "identity", [b"truncated"], "unknown"),
    (200, "text/html", "identity", [_MAINTENANCE, bytes(32768)], "unknown"),
    (200, "application/json", "identity", [_MAINTENANCE], "unknown"),
    (200, "text/html", "gzip", [_MAINTENANCE], "unknown"),
    (302, "text/html", "identity", [_MAINTENANCE], "unknown"),
    (503, "text/html", "identity", [b"<html>Unavailable</html>"], "unknown"),
    (429, "text/html", "identity", [_MAINTENANCE], "unknown"),
])
async def test_generic_page_or_transport_status_cannot_confirm_maintenance(
    portal, status, content_type, encoding, parts, expected,
):
    _, response = portal
    response.status, response.content_type = status, content_type
    response.headers = {"Content-Encoding": encoding}
    response.content.iter_chunked.return_value.__aiter__.return_value = parts
    notice = gps_notice.CityNotice()
    await notice.check(None)
    assert notice.status == expected


@pytest.mark.parametrize("error", [TimeoutError, aiohttp.ClientPayloadError])
async def test_city_retry_survives_interrupted_maintenance_html(runtime, portal, error):
    hass, feed, clock = runtime
    session, response = portal
    response.status = 503
    response.headers = {"Retry-After": "3600"}

    async def interrupted():
        """Fail after one chunk so the portal deadline must survive a partial body."""
        yield _MAINTENANCE[:57]
        raise error("synthetic read failure")

    chunks = response.content.iter_chunked
    chunks.side_effect = [interrupted(), chunks.return_value]
    await feed.city_notice.check(hass)
    assert feed.city_notice.status == "unknown"
    clock[0] = 3599
    await feed.city_notice.check(hass)
    session.get.assert_called_once()
    clock[0] = 3600
    await feed.city_notice.check(hass)
    assert session.get.call_count == 2
    assert feed.city_notice.status == "maintenance"


async def test_city_notice_expires_before_a_long_retry_and_is_rechecked(runtime, portal):
    hass, feed, clock = runtime
    session, response = portal
    response.status = 503
    response.headers = {"Retry-After": "1200"}
    await feed.city_notice.check(hass)
    assert feed.city_notice.status == "maintenance"
    clock[0] = 600
    await feed.city_notice.check(hass)
    assert feed.city_notice.status == "unknown"
    session.get.assert_called_once()
    clock[0] = 1200
    response.status = 200
    response.content.iter_chunked.return_value.__aiter__.return_value = [b"<html>Open data</html>"]
    await feed.city_notice.check(hass)
    assert feed.city_notice.status == "no_notice"
    assert session.get.call_count == 2


@pytest.mark.parametrize("error", [TimeoutError, aiohttp.ClientConnectionError])
async def test_portal_failure_does_not_replace_provider_errors_or_block_recovery(runtime, portal, monkeypatch, error):
    _, feed, clock = runtime
    session, _ = portal
    session.get.side_effect = error("private text")
    feed._wants[lambda: "151"] = MagicMock()
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    monkeypatch.setattr(gps, "fetch", AsyncMock(side_effect=[gps.FeedError("timeout"), gps.FeedError("HTTP 503"), snapshot]))
    await feed.poll()
    report = feed.diagnostics("151")
    assert report["city_notice"] == "unknown"
    assert report["primary_error"] == "timeout"
    assert report["backup_error"] == "HTTP 503"
    assert "private text" not in str(report)
    clock[0] = 30
    await feed.poll()
    assert feed.find("151", TRIP).number == "TEST"
    assert not feed.outage("151")
    assert feed.city_notice.status == "not_checked"


async def test_partial_gap_is_confirmed_per_line_and_recovery_must_persist(runtime, monkeypatch):
    hass, feed, clock = runtime
    feed._wants[lambda: "151"] = MagicMock()
    feed._wants[lambda: "N64"] = MagicMock()
    main = wire.parse(_header() + _event(), {"151"}, STAMP)
    bus, = main.positions
    night = replace(bus, line="N64", number="NIGHT", trip_id=NIGHT)
    backup = replace(night, number="BACKUP")
    probes = []
    route = MagicMock(line="N64")
    route.known.return_value = [ZTMDepartureDataReading(dt=NOW + timedelta(minutes=5))]
    hass.config_entries.async_entries.return_value = [SimpleNamespace(runtime_data={"coordinator": route})]

    async def download(_hass, lines, *, backup=False, **kwargs):
        """Simulate a repeating snapshot, an intermittent recovery and a stable one."""
        now = gps.dt_util.utcnow()
        elapsed = clock[0]
        vehicles = [bus]
        if backup:
            probes.append((elapsed, lines.copy()))
            vehicles = [replace(night, number="BACKUP")]
        elif elapsed in (90, 150, 180):
            vehicles.append(night)
        return replace(main, timestamp=STAMP + (0 if elapsed == 30 else elapsed),
                       positions=tuple(replace(v, moment=now) for v in vehicles))

    monkeypatch.setattr(gps, "fetch", download)
    for elapsed in range(0, 181, 30):
        clock[0] = elapsed
        await feed.poll()
        assert feed.find("151", TRIP).number == bus.number
        assert feed.has_polled("151")
        if elapsed < 60:
            assert not feed.vehicles_of("N64")
        elif elapsed < 180:
            assert feed.diagnostics("n64")["provider"] == "mkuran.pl"
            assert feed.find("N64", NIGHT).number == backup.number
            assert not feed.has_polled("N64")
    assert feed.find("N64", NIGHT).number == night.number
    assert feed.diagnostics("N64")["provider"] == "zbiorkom.live"
    assert probes == [(i, {"N64"}) for i in (60, 90, 120, 150)]


async def test_mkuran_outage_backs_off_until_a_fresh_response(runtime, monkeypatch, caplog):
    _, feed, clock = runtime
    feed._wants[lambda: "151"] = MagicMock()
    attempts = []
    caplog.set_level(logging.DEBUG, logger=gps.__name__)

    async def download(_hass, lines, *, backup=False, **kwargs):
        """Keep the primary offline long enough to observe two capped retry intervals."""
        if not backup:
            raise gps.FeedError("HTTP 429", 3600)
        attempts.append(clock[0])
        if clock[0] == 2100:
            stamp = STAMP + clock[0]
            return wire.parse(_header(stamp) + _event(stamp=stamp), lines, stamp)
        raise gps.ExpiredSnapshot("stale")

    monkeypatch.setattr(gps, "fetch", download)
    for elapsed in range(0, 2101, 30):
        clock[0] = elapsed
        await feed.poll()
    assert attempts == [0, 60, 180, 420, 900, 1500, 2100]
    assert feed.find("151", TRIP)
    assert feed.diagnostics("151")["backup_error"] is None
    assert caplog.text.count("Backup GPS from mkuran.pl also failed") == 1
    assert caplog.text.count("mkuran.pl GPS recovered") == 1
    assert caplog.text.count("mkuran.pl retry failed") == 5
    for elapsed in (2130, 2160, 2190):
        clock[0] = elapsed
        await feed.poll()
    assert attempts[-2:] == [2130, 2190]
    assert caplog.text.count("Backup GPS from mkuran.pl also failed") == 2


async def test_mkuran_backoff_follows_the_provider_across_partial_and_full_gaps(runtime, monkeypatch, caplog):
    _, feed, clock = runtime
    feed._wants = {lambda: "151": MagicMock(), lambda: "N64": MagicMock()}
    monkeypatch.setattr(feed, "_expected", lambda lines: lines)
    caplog.set_level(logging.INFO, logger=gps.__name__)
    attempts = []
    primary = []

    async def download(_hass, lines, *, backup=False, **kwargs):
        """Lose the whole primary once, then restore everything except the night line."""
        elapsed = clock[0]
        if backup:
            attempts.append(elapsed)
            if elapsed == 210:
                clock[0] += 5  # Retry-After starts when the response arrives.
                raise gps.FeedError("HTTP 503", 900)
            if elapsed != 1140:
                raise gps.FeedError("timeout")
        else:
            primary.append(elapsed)
            if elapsed == 90:
                raise gps.FeedError("timeout")
        stamp = STAMP + elapsed
        return wire.parse(_header(stamp) + _event(stamp=stamp), lines, stamp)

    monkeypatch.setattr(gps, "fetch", download)
    for elapsed in range(0, 1201, 30):
        clock[0] = elapsed
        await feed.poll()
        if elapsed != 90:
            assert feed.find("151", TRIP)
            assert not feed.outage("151")
        if elapsed == 60:
            assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
        if elapsed == 240:
            assert feed.diagnostics("N64")["retry_in_seconds"] == 875
        if elapsed == 1140:
            assert not feed.outage("N64")
    assert attempts == [30, 90, 210, 1140, 1200]
    assert primary == list(range(0, 1201, 30))
    assert feed.diagnostics("N64")["retry_in_seconds"] == 60
    assert caplog.text.count("mkuran.pl could not fill GPS gaps") == 2
    assert caplog.text.count("mkuran.pl GPS recovered") == 1
    assert caplog.text.count("Backup GPS from mkuran.pl also failed") == 1


async def test_quiet_line_probe_respects_retry_and_unload(runtime, monkeypatch):
    hass, feed, clock = runtime
    main = wire.parse(_header() + _event(), {"151"}, STAMP)
    clock[0] = 1
    feed._next = 2
    remove = feed.subscribe(lambda: "N64", MagicMock())
    route = MagicMock(line="N64")
    hass.config_entries.async_entries.return_value = [SimpleNamespace(runtime_data={"coordinator": route})]
    route.known.return_value = [ZTMDepartureDataReading(dt=NOW + timedelta(hours=5))]
    assert not feed._expected({"N64"})
    route.known.return_value = [ZTMDepartureDataReading(dt=NOW)]
    failed = gps.FeedError("HTTP 429", 120)
    fetch = AsyncMock(side_effect=[main, replace(main, timestamp=STAMP + 32), failed,
                                   replace(main, timestamp=STAMP + 62)])
    monkeypatch.setattr(gps, "fetch", fetch)
    for elapsed in (2, 32, 62):
        clock[0] = elapsed
        await feed.poll()
    assert fetch.await_count == 4
    assert not feed.failed
    assert feed._backup_next == 152
    assert feed.diagnostics("N64")["backup_error"] == "HTTP 429"
    assert feed.diagnostics("N64")["retry_in_seconds"] == 90
    assert feed.outage("N64")
    remove()
    assert not feed._gaps


async def test_primary_recovery_needs_two_fresh_updates_while_backup_works(runtime, monkeypatch):
    _, feed, clock = runtime
    feed._wants[lambda: "151"] = MagicMock()
    page = wire.parse(_header() + _event(), {"151"}, STAMP)
    first = replace(page, timestamp=STAMP + 30)
    second = replace(page, timestamp=STAMP + 60)
    fetch = AsyncMock(side_effect=[gps.FeedError("timeout"), page, first, first, second])
    monkeypatch.setattr(gps, "fetch", fetch)
    await feed.poll()
    clock[0] = 30
    await feed.poll()
    assert feed.backup_active("151")
    assert feed.find("151", TRIP)
    clock[0] = 60
    await feed.poll()
    assert not feed.backup_active("151")
    assert feed.find("151", TRIP)


async def test_one_missing_report_preserves_only_uncontested_fresh_positions(runtime):
    _, feed, clock = runtime
    page = wire.parse(_header() + _event(), {"151"}, STAMP)
    bus, = page.positions
    other = replace(bus, number="OTHER", trip_id=LATER, brigade="2")
    feed._accept(replace(page, positions=(bus, other)), {"151"})
    clock[0] = 30
    feed._accept(replace(page, timestamp=STAMP + 30), {"151"})
    assert feed.find("151", LATER) == other
    assert feed.registry_snapshot("151")[1] == {bus.number}
    clock[0] = 60
    feed._accept(replace(page, timestamp=STAMP + 60), {"151"})
    assert not feed.find("151", LATER)
    feed._accept(page, {"151"})
    replacement = replace(bus, number="NEW")
    feed._accept(replace(page, positions=(replacement,)), {"151"})
    assert feed.vehicles_of("151") == [replacement]
    feed._accept(replace(page, positions=(replace(replacement, trip_id=LATER),)), {"151"})
    assert not feed.find("151", TRIP)


async def test_partial_primary_return_keeps_other_line_on_backup(runtime, monkeypatch):
    _, feed, clock = runtime
    for line in ("151", "N64"):
        feed._wants[lambda line=line: line] = MagicMock()
    page = wire.parse(_header() + _event(), {"151"}, STAMP)
    bus, = page.positions
    night = replace(bus, number="NIGHT", line="N64", trip_id=NIGHT)
    backup = replace(page, positions=(bus, night))
    monkeypatch.setattr(feed, "_expected", lambda lines: lines)
    fetch = AsyncMock(side_effect=[gps.FeedError("timeout"), backup, page, backup,
                                   replace(page, timestamp=STAMP + 60), backup])
    monkeypatch.setattr(gps, "fetch", fetch)
    for clock[0] in (0, 30, 60):
        await feed.poll()
        assert feed.find("N64", NIGHT)
        assert feed.backup_active("N64")
    assert not feed.backup_active("151")
    assert fetch.call_args.args[1] == {"N64"}


async def test_full_day_of_turnarounds_retires_markers_and_registrations(runtime, monkeypatch):
    hass, feed, clock = runtime
    page = wire.parse(_header() + _event(), {"151"}, STAMP)
    bus, = page.positions
    registered = set()
    added = []
    feed._next = 1

    def add(entities):
        """Track the simulated registry independently of the live map."""
        for entity in entities:
            registered.add(entity.unique_id)
            added.append(entity.unique_id)

    async def positions(*_args, **_kwargs):
        """Rotate vehicles every half hour and change direction on each return."""
        shift = clock[0] // 1800
        current = replace(bus, moment=gps.dt_util.utcnow(), number=str(shift), brigade="01" if shift % 2 else "1",
                          trip_id=TRIP if shift % 2 else LATER)
        return replace(page, timestamp=STAMP + clock[0], positions=(current,))

    monkeypatch.setattr(gps, "fetch", positions)
    pins = geo_location.LineVehicles(hass, "151", feed, add, reconcile=registered.intersection_update)
    pins.start()
    for clock[0] in range(1, 86401, 30):
        await feed.poll()
        shift = clock[0] // 1800
        assert feed.find("151", TRIP if shift % 2 else LATER).number == str(shift)
        assert not feed.find("151", LATER if shift % 2 else TRIP)
        assert len(pins._pins) <= 2
        assert len(registered) <= 2
        if clock[0] % 1800 == 31:
            await asyncio.sleep(0)
            assert registered == {f"vehicle_151_{shift}"}
            assert set(pins._pins) == {str(shift)}
    assert len(added) == 48
    pins.stop()
    assert not feed._positions
    assert not feed._wants
    assert not feed._held
    assert feed._expiry is feed._unsub is None


def test_an_omission_cannot_resolve_a_disputed_trip(runtime):
    _, feed, clock = runtime
    page = wire.parse(_header() + _event(), {"151"}, STAMP)
    bus, = page.positions
    disputed = replace(bus, brigade="2", number="SECOND")
    feed._accept(replace(page, positions=(bus, disputed)), {"151"})
    assert feed.find("151", TRIP) is None
    clock[0] = 30
    turned = replace(bus, brigade="3", trip_id=LATER)
    feed._accept(replace(page, positions=(turned,), timestamp=STAMP + 30), {"151"})
    assert feed.find("151", TRIP) is None
    assert feed.find("151", LATER) == turned


async def test_partial_recovery_respects_backup_cooldown_and_original_expiry(runtime, monkeypatch):
    _, feed, clock = runtime
    feed._wants[lambda: "151"] = MagicMock()
    feed._wants[lambda: "N64"] = MagicMock()
    page = wire.parse(_header() + _event(), {"151"}, STAMP)
    bus, = page.positions
    night = replace(bus, number="NIGHT", line="N64", trip_id=NIGHT)
    backup = replace(page, positions=(night,))
    monkeypatch.setattr(feed, "_expected", lambda lines: lines)
    fetch = AsyncMock(side_effect=[gps.FeedError("timeout"), backup, page, gps.FeedError("HTTP 429", 120),
                                   replace(page, timestamp=STAMP + 60), replace(page, timestamp=STAMP + 90)])
    monkeypatch.setattr(gps, "fetch", fetch)
    for clock[0] in (0, 30, 60):
        await feed.poll()
        assert feed.find("N64", NIGHT) == night
    assert feed.diagnostics("N64")["backup_error"] == "HTTP 429"
    assert feed.diagnostics("151")["backup_error"] is None
    clock[0] = 90
    await feed.poll()
    assert feed.outage("N64")
    assert feed.find("N64", NIGHT) is None
    assert fetch.await_count == 6


@pytest.mark.parametrize("provider", ["mkuran", "zbiorkom", "report"])
def test_unwatched_route_change_cancels_retention(runtime, provider):
    _, feed, clock = runtime
    lines = {"151"}
    first = parse_zbiorkom(_header() + _assignment(), _fleet(_report()), lines, STAMP, SCHEDULE)
    feed._accept(first, lines)
    assert feed.find("151", TRIP)
    clock[0] = 30
    if provider == "mkuran":
        page = parse_mkuran(_header() + _event(line=b"152"), lines, STAMP + 30, SCHEDULE)
    else:
        raw = _assignment(line=b"152", number=b"TEST" if provider == "zbiorkom" else b"OTHER")
        fleet = _fleet(_report(routeName="152")) if provider == "report" else None
        page = parse_zbiorkom(_header() + raw, fleet, lines, STAMP + 30, SCHEDULE)
    assert not page.positions
    feed._accept(page, lines)
    assert not feed.vehicles_of("151")
    assert not feed.registry_snapshot("152")[1]


@pytest.mark.parametrize("provider", ["mkuran", "zbiorkom", "report"])
def test_real_duty_transfer_drops_previous_vehicle(runtime, provider):
    _, feed, clock = runtime
    lines = {"151"}
    if provider == "mkuran":
        first = parse_mkuran(_header() + _event(), lines, STAMP, SCHEDULE)
        raw = _event(number=b"OTHER", duty=b"001", start=b"1400")
        second = parse_mkuran(_header() + raw, lines, STAMP + 30, SCHEDULE)
    else:
        first = parse_zbiorkom(_header() + _assignment(), _fleet(_report()), lines, STAMP, SCHEDULE)
        raw = _assignment(number=b"OTHER", vehicle=b"3:OTHER", start=b"14:00:00")
        fleet = _fleet(_report("OTHER", brigade="001"))
        if provider == "report":
            raw = _assignment(line=b"152", number=b"THIRD")
        second = parse_zbiorkom(_header() + raw, fleet, lines, STAMP + 30, SCHEDULE)
    feed._accept(first, lines)
    assert feed.find("151", TRIP)
    clock[0] = 30
    feed._accept(second, lines)
    assert not feed.find("151", TRIP)
    assert feed.vehicles_of("151") == list(second.positions)


def test_last_known_pin_bridges_both_gaps_without_claiming_freshness(runtime):
    hass, feed, clock = runtime
    lines = {"151"}
    page = parse_zbiorkom(_header() + _assignment(), _fleet(_report()), lines, STAMP, SCHEDULE)
    vehicle = replace(page.positions[0], upcoming_trips=(LATER,))
    feed._accept(replace(page, positions=(vehicle,)), lines)
    pins = geo_location.LineVehicles(hass, "151", feed, MagicMock())
    for elapsed in (82, 85, 90, 93, 104, 123, 134, 149):
        clock[0] = elapsed
        if elapsed in (93, 123):
            feed._accept(gps.Snapshot(STAMP + elapsed, 1, 1, ()), lines)
        feed._publish()
        pins._update()
        attrs = pins._pins["TEST"].extra_state_attributes
        assert attrs["Position time"] == vehicle.moment.isoformat()
        assert attrs["Trip ID"] == TRIP
        assert attrs["Upcoming trip IDs"] == [LATER]
        assert attrs["Position lifetime, seconds"] == 150
        assert bool(attrs.get("Last known position")) == (elapsed >= 90)
        assert feed.diagnostics("151")["fresh_on_line"] == int(elapsed < 90)
        assert bool(feed.find("151", TRIP)) == (elapsed < 90)
        assert gps.async_call_later.call_args.args[1] == (90 if elapsed < 90 else 150) - elapsed
    clock[0] = 150
    feed._publish()
    assert not feed.vehicles_of("151", include_last=True)


@pytest.mark.parametrize("report", [("151", "OTHER", "001"), ("151", "TEST", "02")])
def test_duty_transfer_overrides_last_position_after_silent_poll(runtime, report):
    _, feed, clock = runtime
    lines = {"151"}
    feed._accept(parse_zbiorkom(_header() + _assignment(), _fleet(_report()), lines, STAMP, SCHEDULE), lines)
    clock[0] = 93
    feed._accept(gps.Snapshot(STAMP + 93, 1, 1, ()), lines)
    assert feed.find("151", TRIP, include_last=True)
    clock[0] = 123
    feed._accept(gps.Snapshot(STAMP + 123, 1, 1, (), duties=frozenset({report})), lines)
    assert not feed.find("151", TRIP, include_last=True)


def test_competing_trip_reports_never_receive_an_extra_minute(runtime):
    _, feed, clock = runtime
    page = parse_zbiorkom(_header() + _assignment(), _fleet(_report()), {"151"}, STAMP, SCHEDULE)
    bus, = page.positions
    other = replace(bus, number="OTHER", moment=bus.moment - timedelta(seconds=10))
    feed._accept(replace(page, positions=(bus, other)), {"151"})
    assert not feed.find("151", TRIP, include_last=True)
    clock[0] = 90
    feed._publish()
    assert not feed.vehicles_of("151", include_last=True)
