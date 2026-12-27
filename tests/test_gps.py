"""Synthetic GTFS-RT snapshots, GPS health and failure isolation without network access."""

import asyncio
import logging
import struct
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.ztm_warsaw import diagnostics, geo_location, gps, gps_wire as wire, vehicle_sensor
from custom_components.ztm_warsaw.models import ZTMDepartureDataReading

NOW = datetime(2026, 12, 23, 12, tzinfo=UTC)
STAMP = int(NOW.timestamp())
TRIP = "20261223_12:45_pl-Warszawa_example"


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


def _event(number=b"TEST", stamp=STAMP, line=b"151", lat=52.23, start=b"12:45:00", access=0):
    """Build a compact VehiclePosition using public field numbers only."""
    trip = _field(1, b"example") + _field(2, start) + _field(3, b"20261223") + _field(5, line)
    pos = _field(1, lat) + _field(2, 21.01)
    vehicle = _field(1, trip) + _field(2, pos) + _field(5, stamp) + _field(8, _field(2, number) + _field(4, access))
    return _field(2, _field(1, number) + _field(4, vehicle))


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
    monkeypatch.setattr(gps, "async_get_clientsession", lambda _: session)
    monkeypatch.setattr(gps, "user_agent", AsyncMock(return_value="synthetic"))
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: NOW)
    return session, response


async def test_fixed_request_without_user_location_or_redirects(http):
    session, response = http
    hass = MagicMock(async_add_executor_job=asyncio.to_thread)
    assert (await gps.fetch(hass, {"151"})).positions[0].trip_id == TRIP
    session.get.assert_called_once_with(
        gps.URL, headers={"User-Agent": "synthetic", "Accept-Encoding": "identity"},
        allow_redirects=False, auto_decompress=False,
    )
    response.content.iter_chunked.return_value.__aiter__.return_value = [b"invalid"]
    with pytest.raises(gps.FeedError, match="invalid or stale"):
        await gps.fetch(hass, {"151"})
    response.content.iter_chunked.return_value.__aiter__.return_value = [bytes(wire.MAX_BYTES), b"x"]
    with pytest.raises(gps.FeedError, match="too large"):
        await gps.fetch(hass, {"151"})
    response.headers = {"Content-Encoding": "gzip"}
    with pytest.raises(gps.FeedError, match="encoding"):
        await gps.fetch(hass, {"151"})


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


@pytest.fixture
def runtime(monkeypatch):
    """A controllable HA clock and scheduler with one shared GPS service."""
    clock = [0]
    hass = MagicMock(data={})
    hass.async_create_task = asyncio.create_task
    monkeypatch.setattr(gps.dt_util, "utcnow", lambda: NOW + timedelta(seconds=clock[0]))
    monkeypatch.setattr(gps, "monotonic", lambda: clock[0])
    monkeypatch.setattr(gps, "async_track_time_interval", MagicMock())
    monkeypatch.setattr(gps, "async_call_later", MagicMock())
    return hass, gps.gps_feed(hass), clock


async def test_subscriptions_coalesce_expire_and_stop(runtime, monkeypatch):
    hass, feed, clock = runtime
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    ready = asyncio.Event()

    async def delayed(_hass, lines):
        """Keep the request open across a simultaneous second subscription."""
        assert lines == {"151", "152"}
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


async def test_outage_and_recovery_only_logged_once(runtime, monkeypatch, caplog):
    hass, feed, clock = runtime
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    fetch = AsyncMock(side_effect=[gps.FeedError("HTTP 429", 120), gps.FeedError("timeout"), snapshot])
    monkeypatch.setattr(gps, "fetch", fetch)
    caplog.set_level(logging.INFO, logger=gps.__name__)
    stop = feed.subscribe(lambda: "151", MagicMock())
    await asyncio.sleep(0)
    assert feed.failed
    clock[0] = 30
    await feed.poll()
    fetch.assert_awaited_once()
    clock[0] = 120
    await feed.poll()
    assert fetch.await_count == 2
    entry = SimpleNamespace(data={"line": "151"}, options={"gps_map": True}, version=2, subentries={},
                            state=SimpleNamespace(value="loaded"), title="Synthetic")
    result = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    assert result["gps"]["consecutive_failures"] == 2
    assert result["gps"]["last_error"] == "timeout"
    assert result["gps"]["retry_in_seconds"] == 60
    clock[0] = 180
    await feed.poll()
    assert not feed.failed
    assert caplog.text.count("GPS unavailable") == caplog.text.count("GPS recovered") == 1
    assert "TEST" not in caplog.text
    assert TRIP not in caplog.text
    stop()


async def test_unload_during_fetch_discards_response(runtime, monkeypatch):
    _, feed, _ = runtime
    future = asyncio.Future()

    async def delayed(*_):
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
    feed._positions = ()
    feed._failure(gps.FeedError("timeout"))
    assert sensor.extra_state_attributes["Status"] == "gps_unavailable"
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
    snapshot = wire.parse(_header() + _event(), {"151"}, STAMP)
    pending = asyncio.Event()

    async def delayed(_hass, lines):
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
    empty = wire.Snapshot(STAMP + 90, 0, 0, ())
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
