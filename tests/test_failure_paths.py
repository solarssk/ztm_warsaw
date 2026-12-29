"""Regression tests for malformed inputs, interrupted setup and retired transport safeguards."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from custom_components.ztm_warsaw import geo_location, sensor
from custom_components.ztm_warsaw.models import ZTMDepartureDataReading


def test_sensor_logs_scheduler_and_bad_following_departure_without_losing_first(monkeypatch, caplog):
    c = MagicMock()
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
    assert "Failed to process departure Next 1" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "ValueError" in caplog.text
    assert "bad time" not in caplog.text
    assert "scheduler" not in caplog.text
    assert "_schedule_wakeup" in caplog.text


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
    layers._markers["pole_city_52.23000_21.01000_01"] = ("test", SimpleNamespace(hass=None))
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
        SimpleNamespace(entity_id="sensor.test", domain="sensor", device_id="new"),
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
