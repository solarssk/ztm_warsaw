"""Regression tests for malformed inputs, interrupted setup and retired transport safeguards."""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.ztm_warsaw import client, config_flow, coordinator, geo_location, sensor, vehicles
from custom_components.ztm_warsaw.models import ZTMDepartureData, ZTMDepartureDataReading


@pytest.fixture
def city_client():
    """An isolated retired client; all transport calls are intercepted with synthetic replies."""
    return client.ZTMStopClient(MagicMock(), "test.token.value", "1234", "01", "151")


def test_readings_skip_malformed_entries_without_losing_valid_departure(monkeypatch, caplog):
    valid = ZTMDepartureDataReading(dt=datetime(2026, 12, 25, 12, tzinfo=UTC))
    parse = MagicMock(side_effect=[ValueError("invalid test row"), valid])
    monkeypatch.setattr(client.ZTMDepartureDataReading, "from_dict", parse)
    entries = ["invalid", [{"key": "czas", "value": "bad"}], [{"key": "czas", "value": "12:00"}]]
    assert client._readings(entries, date(2026, 12, 25)) == [valid]
    assert "Unexpected entry format" in caplog.text
    assert parse.call_count == 2


def test_log_context_is_safe_with_invalid_and_extra_parameters():
    assert client._sanitize_params(None) == {}
    assert client._sanitize_params({"busstopId": "1234"}) == {"busstopId": "1234"}
    assert client._ctx(stop_id="1234") == "stop_id=1234"
    params = {"busstopId": "1234", "busstopNr": "01", "line": "15\n1", "apikey": "test-key"}
    assert client._ctx(params) == "stop_id=1234, stop_nr=01, line=15*1"
    assert client._ctx(params, line="151") == "stop_id=1234, stop_nr=01, line=151"
    assert "test-key" not in client._ctxp(params)
    assert client._ctx(line="") == "line="


async def test_fleet_and_catalogue_reject_malformed_results(city_client):
    legacy = client.ZTMStopClient(MagicMock(), "00000000-0000-0000-0000-000000000000", "1234", "01", "151")
    legacy._get_with_retry = AsyncMock()
    assert await legacy.get_fleet() is None
    legacy._get_with_retry.assert_not_awaited()
    city_client._get_with_retry = AsyncMock(return_value={"result": []})
    assert await city_client.get_fleet() is None
    city_client._call = AsyncMock(return_value={"result": "unexpected"})
    assert await city_client.stop_in_catalogue() is None


async def test_text_response_can_be_read_without_json(city_client, monkeypatch):
    monkeypatch.setattr(client.const, "TRANSITOUS_ONLY", False)

    async def chunks(_size):
        """Yield a bounded plain-text provider response."""
        yield b"hello"

    response = MagicMock(status=200, charset="utf-8")
    response.content.iter_chunked = chunks
    city_client._session.request.return_value.__aenter__.return_value = response
    assert await city_client._attempt("https://example.invalid", None, False, "GET", None, None, False, 0, 100) == "hello"


async def test_stop_metadata_is_cached_and_missing_metadata_backs_off(city_client, monkeypatch):
    clock = [datetime(2026, 12, 25, 12, tzinfo=UTC)]
    monkeypatch.setattr(client.dt_util, "utcnow", lambda: clock[0])
    find = AsyncMock(side_effect=[(True, None), (True, None), (True, None)])
    city_client._catalogue.find = find
    assert await city_client.get_stop_name() is None
    assert await city_client.get_stop_name() is None
    find.assert_awaited_once()
    for _ in range(2):
        clock[0] += timedelta(hours=8)
        assert await city_client.get_stop_name() is None
    assert await city_client.get_stop_name() is None
    assert find.await_count == 3
    assert city_client._stop_info_permanent_missing
    city_client._stop_name = {"stop_name": "Test"}
    assert await city_client.get_stop_name() == {"stop_name": "Test"}
    assert find.await_count == 3


async def test_catalogue_retries_a_transient_string_and_rejects_bad_shape(city_client, monkeypatch):
    city_client._call = AsyncMock(side_effect=[{"result": "temporary"}, {"result": {}}])
    wait = AsyncMock()
    monkeypatch.setattr(client.asyncio, "sleep", wait)
    assert await city_client._stop_info_rows() is None
    assert city_client._call.await_count == 2
    wait.assert_awaited_once_with(0.8)


async def test_timetable_failure_is_not_an_empty_success(city_client, caplog):
    city_client._call = AsyncMock(side_effect=RuntimeError("test failure"))
    assert await city_client.get(fetch_stop_name=False) is None
    assert "Unexpected error in timetable fetch" in caplog.text


async def test_legacy_config_checks_do_not_accept_invalid_timetable(city_client):
    city_client.get = AsyncMock(side_effect=client.ZTMApiError("bad timetable"))
    with pytest.raises(ValueError, match="no_valid_times"):
        await config_flow._check_timetable(city_client)
    city_client.get.side_effect = client.ZTMAuthError("test rejection")
    with pytest.raises(client.ZTMAuthError, match="test rejection"):
        await config_flow._check_timetable(city_client)
    flow = config_flow.ZtmStopSubentryFlow()
    flow._line_and_key = MagicMock(return_value=None)
    assert (await flow.async_step_pick({"stop": "synthetic"}))["reason"] == "unknown"


@pytest.fixture
def cached_coordinator():
    """A coordinator holding a valid cached timetable across a provider service-day change."""
    instance = object.__new__(coordinator.ZTMStopCoordinator)
    instance.data = ZTMDepartureData([ZTMDepartureDataReading(czas="12:00")])
    instance.name = "Test"
    instance._api_error = False
    instance._started = True
    return instance


async def test_refresh_crossing_city_swap_keeps_cached_answer(cached_coordinator, monkeypatch, city_client):
    old = cached_coordinator.data
    new = ZTMDepartureData([ZTMDepartureDataReading(czas="13:00")])
    assert cached_coordinator._data_changed(new)
    monkeypatch.setattr(coordinator, "in_swap_window", MagicMock(side_effect=[False, True]))
    city_client.get = AsyncMock(return_value=new)
    assert await cached_coordinator._fetch_city(city_client) is old
    monkeypatch.setattr(coordinator, "in_swap_window", lambda _: True)
    assert cached_coordinator._api_rejected(client.ZTMApiError("test")) is old


async def test_already_removed_pin_does_not_remove_other_registry_entities(monkeypatch):
    registry = MagicMock()
    registry.async_get.return_value = None
    monkeypatch.setattr(geo_location.er, "async_get", lambda _: registry)
    pin = SimpleNamespace(hass=None, entity_id="geo_location.test")
    await geo_location._retire(MagicMock(), pin)
    registry.async_remove.assert_not_called()


def test_sensor_logs_scheduler_and_bad_following_departure_without_losing_first(monkeypatch, caplog):
    c = MagicMock()
    c.client = MagicMock(spec=client.ZTMStopClient)
    c.walking_minutes = 0
    c.data = None
    c._stop_info = None
    entity = sensor.ZTMSensor(c, "test", "1234", "01", "151", 3)
    now = datetime(2026, 12, 25, 12, tzinfo=UTC)
    monkeypatch.setattr(sensor, "async_track_point_in_time", MagicMock(side_effect=RuntimeError("scheduler")))
    entity._schedule_wakeup(now + timedelta(minutes=10), now)
    assert entity._scheduled_unsub is None
    assert "Failed to schedule update" in caplog.text
    entity._get_stop_info = MagicMock(return_value={})
    first = ZTMDepartureDataReading(dt=now + timedelta(minutes=5))
    bad = MagicMock()
    bad.moment.astimezone.side_effect = ValueError("bad time")
    entity._update_departure_info([first, bad], now)
    assert entity.native_value == first.moment
    assert "Failed to process departure" in caplog.text


def test_diagnostic_sensor_without_coordinator_has_no_value():
    entity = sensor.ZTMLastUpdateSensor(MagicMock(), "151", "1234", "01")
    entity.coordinator = None
    assert entity.native_value is None
    assert entity.extra_state_attributes == {}


async def test_failed_platform_setup_is_not_reported_as_success(monkeypatch, caplog):
    monkeypatch.setattr(sensor, "_retire_distance_sensors", MagicMock())
    monkeypatch.setattr(sensor, "runtimes", MagicMock(side_effect=RuntimeError("test setup failure")))
    with pytest.raises(RuntimeError, match="test setup failure"):
        await sensor.async_setup_entry(MagicMock(), MagicMock(options={}), MagicMock())
    assert "Failed to set up ZTM sensor" in caplog.text


async def test_fleet_failure_and_no_wanted_vehicles_are_safe(city_client):
    feed = vehicles.VehicleFeed(MagicMock(), city_client)
    city_client.get_fleet = AsyncMock(side_effect=RuntimeError("test fleet failure"))
    assert not await feed.ensure_fleet()
    city_client.get_fleet.assert_awaited_once()
    assert not await feed.ensure_fleet()
    city_client.get_fleet.assert_awaited_once()
    feed._vehicles = {"test": MagicMock()}
    feed._notify = MagicMock()
    feed._fetch = AsyncMock()
    await feed.poll()
    assert feed._vehicles == {}
    feed._notify.assert_called_once()
    feed._fetch.assert_not_awaited()


async def test_cached_stop_alias_is_not_overwritten(city_client):
    info = {"nazwa_zespolu": "Test", "stop_name": "Existing"}
    city_client._catalogue.find = AsyncMock(return_value=(True, info))
    assert await city_client.get_stop_name() == info


def test_removed_entry_is_not_required_for_duplicate_repair_cleanup(monkeypatch):
    from custom_components import ztm_warsaw as integration

    hass = MagicMock()
    hass.config_entries.async_entries.return_value = []
    entry = MagicMock(entry_id="synthetic")
    monkeypatch.setattr(integration, "stop_key", lambda _: ("1234", "01", "151"))
    delete = MagicMock()
    monkeypatch.setattr(integration.ir, "async_delete_issue", delete)
    integration._update_duplicate_issue(hass, entry)
    delete.assert_called_once_with(hass, "ztm_warsaw", "duplicate_synthetic")


def test_unloading_unattached_marker_leaves_no_task_behind():
    hass = MagicMock()
    layers = geo_location.MapLayers(hass)
    layers._markers[("1234", "01")] = ("test", SimpleNamespace(hass=None))
    layers.refresh = MagicMock()
    layers.drop_entry("test")
    assert layers._markers == {}
    hass.async_create_task.assert_not_called()
    layers.refresh.assert_called_once()


def test_migration_does_not_transfer_device_preferences_to_itself(monkeypatch):
    from custom_components.ztm_warsaw import migration

    hass = MagicMock()
    registry, devices = MagicMock(), MagicMock()
    devices.async_get_or_create.return_value = SimpleNamespace(id="new")
    monkeypatch.setattr(migration.er, "async_get", lambda _: registry)
    monkeypatch.setattr(migration.dr, "async_get", lambda _: devices)
    monkeypatch.setattr(migration.er, "async_entries_for_config_entry", lambda *_: [
        SimpleNamespace(entity_id="sensor.test", device_id="new"),
    ])
    carry = MagicMock()
    monkeypatch.setattr(migration, "_carry_over", carry)
    assert migration._move_entities_and_devices(
        hass, SimpleNamespace(entry_id="parent"), "151", [SimpleNamespace(entry_id="old")],
        {"old": "stop"}, {"old": SimpleNamespace(stop_id="1234", stop_nr="01")},
    ) == set()
    carry.assert_not_called()
    registry.async_update_entity.assert_called_once_with(
        "sensor.test", config_entry_id="parent", config_subentry_id="stop", device_id="new",
    )


def test_diagnostics_and_next_departure_when_no_timetable(monkeypatch):
    c = MagicMock(data=None, walking_minutes=0)
    c.upcoming.return_value = []
    diag = sensor.ZTMLastUpdateSensor(c, "151", "1234", "01")
    assert diag.extra_state_attributes["Number of fetched departures"] == 0
    entity = sensor.ZTMNextDepartureSensor(c, "151", "1234", "01", 1)
    track = MagicMock()
    monkeypatch.setattr(sensor, "async_track_point_in_time", track)
    entity._refresh()
    assert entity.native_value is None
    track.assert_not_called()


def test_retired_distance_sensor_preserves_user_disabled_preference(monkeypatch):
    registry = MagicMock()
    disabled = SimpleNamespace(
        domain="sensor", platform="ztm_warsaw", unique_id="test_vehicle_distance",
        entity_id="sensor.test_vehicle_distance", name=None, icon=None,
        disabled_by=sensor.er.RegistryEntryDisabler.USER,
    )
    monkeypatch.setattr(sensor.er, "async_get", lambda _: registry)
    monkeypatch.setattr(sensor.er, "async_entries_for_config_entry", lambda *_: [disabled])
    sensor._retire_distance_sensors(MagicMock(), MagicMock())
    registry.async_remove.assert_not_called()
    registry.async_update_entity.assert_not_called()


def test_distinct_legacy_keys_do_not_share_a_feed(city_client):
    hass = MagicMock(data={})
    different = client.ZTMStopClient(MagicMock(), "another.test.token", "1234", "01", "151")
    first = vehicles.feed_for(hass, city_client)
    second = vehicles.feed_for(hass, different)
    assert first is not second
    assert vehicles.feed_for(hass, city_client) is first
