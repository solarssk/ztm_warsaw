"""Public entity contract, registry lifecycle and refreshes on a native HA instance."""

import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

import custom_components.ztm_warsaw as integration
from custom_components.ztm_warsaw import board, client, config_flow, diagnostics, sensor, timetable, transitous
from custom_components.ztm_warsaw.timetable import schedule
from custom_components.ztm_warsaw.calendar import ZTMCalendar
from custom_components.ztm_warsaw.const import DOMAIN
from custom_components.ztm_warsaw.coordinator import ZTMStopCoordinator
from custom_components.ztm_warsaw.entries import runtimes
from custom_components.ztm_warsaw.models import ZTMDepartureDataReading
from custom_components.ztm_warsaw.vehicle_sensor import ZTMVehicleDistanceSensor
from tests.compat.transitous_fixture import install, respond

pytestmark = pytest.mark.e2e


async def test_public_contract_and_refresh(hass, enable_custom_integrations):
    entry, ident = await install(hass)
    reg = er.async_get(hass)
    record = reg.async_get(ident)
    assert record.platform == DOMAIN
    assert record.unique_id == ident.split(".", 1)[1]
    assert record.config_entry_id == entry.entry_id
    assert "Home Assistant" in await client.user_agent(hass)
    assert config_flow.ZtmWarsawConfigFlow.async_get_supported_subentry_types(entry)["stop"] is config_flow.ZtmStopSubentryFlow
    before = hass.states.get(ident)
    assert before.attributes["Timetable, Provider"] == "Transitous"
    assert {"Upcoming, Brigade", "Upcoming, Route ID", "Stop, Street ID"}.isdisjoint(before.attributes)
    (runtime,) = runtimes(entry).values()
    c = runtime["coordinator"]
    c.async_set_updated_data(c.data)
    await hass.async_block_till_done()
    assert hass.states.get(ident).state == before.state
    report = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    assert report["stops"][0]["coordinator"]["current"]["departures"] == 1
    assert report["stops"][0]["coordinator"]["stop_board"]["transitous"] == "no_recent_request"
    assert "api_key" not in report["stops"][0]["data"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_calendar_overlap_and_trip_identity(hass, enable_custom_integrations):
    entry, _ = await install(hass)
    c = next(iter(runtimes(entry).values()))["coordinator"]
    calendar = ZTMCalendar(c)
    now = dt_util.utcnow()
    first = c.known()[0]
    c.data.departures.extend([first, ZTMDepartureDataReading(dt=first.dt, trip_id="other")])
    assert calendar.available
    assert calendar.event.start == first.dt
    events = await calendar.async_get_events(hass, now, first.dt + timedelta(seconds=1))
    assert [event.summary for event in events] == ["151 → Test destination", "151"]
    assert not await calendar.async_get_events(hass, now, first.dt)
    with pytest.raises(ValueError):
        calendar._event_of(ZTMDepartureDataReading())
    c.last_update_success = False
    assert calendar.event is None
    assert not await calendar.async_get_events(hass, now, first.dt + timedelta(hours=1))
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_optional_entities_follow_the_same_timetable(hass, enable_custom_integrations):
    entry, _ = await install(hass)
    c = next(iter(runtimes(entry).values()))["coordinator"]
    now = dt_util.utcnow()
    c.data.departures.append(ZTMDepartureDataReading(dt=now + timedelta(hours=1), kierunek="Second"))
    following = sensor.ZTMNextDepartureSensor(c, "151", c.stop_id, c.stop_nr, 1)
    status = sensor.ZTMStatusSensor(c, "151", c.stop_id, c.stop_nr)
    main = sensor.ZTMSensor(c, entry.entry_id, c.stop_id, c.stop_nr, "151", 3)
    last = sensor.ZTMLastUpdateSensor(c, "151", c.stop_id, c.stop_nr)
    distance = ZTMVehicleDistanceSensor(c, MagicMock())
    for item in (following, status, main, distance, last):
        item.hass = hass
        item.async_write_ha_state = MagicMock()
    with patch.object(sensor, "async_track_point_in_time", return_value=MagicMock()):
        await following.async_added_to_hass()
        assert following.available
        assert following.extra_state_attributes["Headsign"] == "Second"
        following._wake_up(now)
        status._wake_up(now)
        main._scheduled_update(now)
        main._scheduled_update(now)
        for item in (following, status, distance, last):
            item._handle_coordinator_update()
        last.async_write_ha_state.assert_called_once()
        c.data = None
        main._apply_coordinator_data(True)
        main._renew_name()
        main._renew_name()
        assert distance._status() == "no_timetable"
        following._refresh()
        assert "Headsign" not in following.extra_state_attributes
        await following.async_will_remove_from_hass()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_timetable_failure_exposes_a_translated_setup_retry(hass, enable_custom_integrations):
    entry, ident = await install(hass)
    with patch.object(timetable.TransitousSource, "get", side_effect=transitous.TransitousError("offline")):
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.SETUP_RETRY
        assert entry.error_reason_translation_key == "timetable_unavailable"
        assert "offline" in entry.reason
    with patch.object(transitous, "_request", side_effect=respond):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert entry.error_reason_translation_key is None
        assert hass.states.get(ident).attributes["Upcoming, Headsign"] == "Test destination"
    await hass.config_entries.async_remove(entry.entry_id)


async def test_partial_outage_and_retry(hass, caplog):
    c = ZTMStopCoordinator(hass, "1234", "01", "151", MagicMock(), "test")
    good = SimpleNamespace(async_config_entry_first_refresh=AsyncMock())
    error = ConfigEntryNotReady("offline")
    with patch.object(c, "async_config_entry_first_refresh", AsyncMock(side_effect=error)) as start:
        with pytest.raises(ConfigEntryNotReady):
            await integration._first_refresh([c, c])
        await integration._first_refresh([good, c])
        assert "Stop 1234/01 will retry separately (offline)" in caplog.text
        unsubscribe = c._retry_unsub
        c._retry_soon()
        assert c._retry_unsub is unsubscribe
        c._retry_unsub()
        with patch.object(c, "async_refresh", AsyncMock()) as refresh:
            c._retry_now(dt_util.utcnow())
            await hass.async_block_till_done()
            refresh.assert_awaited_once()
        start.side_effect = asyncio.CancelledError()
        with pytest.raises(asyncio.CancelledError):
            await integration._first_refresh([good, c])
    c._retry_soon()
    await c.async_shutdown()
    assert c._retry_unsub is None


async def test_concurrent_refresh_uses_one_result(hass):
    source = AsyncMock()
    c = ZTMStopCoordinator(hass, "1234", "01", "151", source, "test")
    c.data = source.get.return_value
    async with c._refreshing:
        jobs = [hass.async_create_task(c._async_update_data()) for _ in range(2)]
        await asyncio.sleep(0)
    assert await asyncio.gather(*jobs) == [c.data, c.data]
    source.get.assert_awaited_once()
    await c.async_shutdown()


async def test_redact_legacy_credentials_before_migration(env):
    value = "syntheticHeader.syntheticPayload.syntheticSignature"
    entry = await env.add_entry(api_key=value, options={"label": "syntheticPayload"}, setup=False)
    report = await diagnostics.async_get_config_entry_diagnostics(env.hass, entry)
    assert "synthetic" not in json.dumps(report)
    assert report["coordinator"] is None
    assert diagnostics._answer(None) is None


async def test_device_removal_protects_legacy_lines_and_checks_older_core_membership(hass):
    entry = SimpleNamespace(version=1, entry_id="test", options={}, data={"line": "S3", "busstop_id": "1000", "busstop_nr": "80"})
    device = SimpleNamespace(identifiers={(DOMAIN, "line_S3")})
    assert not await integration.async_remove_config_entry_device(hass, entry, device)
    entry.version = 2
    entry.subentries = {"stop": SimpleNamespace(subentry_type="stop", data=entry.data)}
    entry.subentries["sibling"] = SimpleNamespace(subentry_type="stop", data={**entry.data, "busstop_nr": "81"})
    device.identifiers = {(DOMAIN, "line_S3_1000_80"), (DOMAIN, "line_S3_1000_81")}
    assert not await integration.async_remove_config_entry_device(hass, entry, device)
    device.identifiers = {(DOMAIN, "line_S3_1000_80")}
    device.config_entries_subentries = {"test": {"stop", "other"}}
    assert not await integration.async_remove_config_entry_device(hass, entry, device)
    device.config_entries_subentries = {"test": {"stop"}}
    with patch.object(hass.config_entries, "async_remove_subentry", return_value=True) as remove:
        assert await integration.async_remove_config_entry_device(hass, entry, device)
        remove.assert_called_once_with(entry, "stop")


async def test_adding_a_second_pole_creates_its_device_and_sensors_without_restart(hass, enable_custom_integrations):
    from custom_components.ztm_warsaw.picker import stop_data

    entry, first = await install(hass)
    registry = er.async_get(hass)
    original_device = registry.async_get(first).device_id
    pole = board.Stop(52.23, 21.01, "Test", "05", False)
    data = stop_data(pole, "151", "id:synthetic_agency")
    second = config_flow._subentry({
        "subentry_type": "stop", "title": "Test 05", "unique_id": f"{data['busstop_id']}_05", "data": data,
    })
    entity = f"sensor.line_151_from_{data['busstop_id']}_05"
    assert hass.states.get(entity) is None
    when = dt_util.utcnow() + timedelta(minutes=12)
    trip = transitous.Departure("s", "test", "151", "Test destination", when, None, False, agency_id="synthetic_agency")
    with patch.object(timetable, "schedule", AsyncMock(return_value=transitous.BoardPage((trip,), None))):
        hass.config_entries.async_add_subentry(entry, second)
        await hass.async_block_till_done()
        assert hass.states.get(entity).attributes["Upcoming, Headsign"] == "Test destination"
        device = dr.async_get(hass).async_get(registry.async_get(entity).device_id)
        assert device.id != original_device
        assert (DOMAIN, f"line_151_{data['busstop_id']}_05") in device.identifiers
        assert await integration.async_remove_config_entry_device(hass, entry, device)
        await hass.async_block_till_done()
        assert hass.states.get(entity) is None
        assert registry.async_get(first).device_id == original_device
        assert hass.states.get(first).attributes["Upcoming, Headsign"] == "Test destination"
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_removing_the_last_stop_keeps_the_line(hass, enable_custom_integrations):
    entry, ident = await install(hass)
    (stop,) = entry.subentries.values()
    record = er.async_get(hass).async_get(ident)
    device = dr.async_get(hass).async_get(record.device_id)
    assert (DOMAIN, f"line_151_{stop.data['busstop_id']}_01") in device.identifiers
    wrong_owner = SimpleNamespace(identifiers=device.identifiers, config_entry_id=entry.entry_id, config_subentry_id="other")
    assert not await integration.async_remove_config_entry_device(hass, entry, wrong_owner)
    assert stop.subentry_id in entry.subentries
    with patch("custom_components.ztm_warsaw.transitous._request", side_effect=respond):
        hass.config_entries.async_update_entry(entry, title="Label")
        await hass.async_block_till_done()
        assert await integration.async_remove_config_entry_device(hass, entry, device)
        await hass.async_block_till_done()
    assert not entry.subentries
    assert hass.config_entries.async_get_entry(entry.entry_id) is entry
    assert hass.states.get(ident) is None
    assert er.async_get(hass).async_get_entity_id("geo_location", DOMAIN, "pole_city_52.23000_21.01000_01") is None
    assert await integration.async_remove_config_entry_device(hass, entry, device)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_late_metadata_replaces_numbers_and_clears_the_pin(hass, enable_custom_integrations):
    from custom_components.ztm_warsaw import geo_location, timetable

    with patch.object(timetable, "stop_info", return_value={}):
        entry, ident = await install(hass)
    c = next(iter(runtimes(entry).values()))["coordinator"]
    c.async_set_updated_data(c.data)
    c.data.stop_info = {"nazwa_zespolu": "Test", "szer_geo": "52.23", "dlug_geo": "21.01"}
    c.async_set_updated_data(c.data)
    await hass.async_block_till_done()
    layers = hass.data[geo_location.LAYERS_KEY]
    assert layers._markers
    c.data.stop_info = {}
    c.async_set_updated_data(c.data)
    await hass.async_block_till_done()
    assert not layers._markers
    assert hass.states.get(ident) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_registry_cleanup_scoped_to_retired_devices(env):
    entry = await env.add_entry(setup=False)
    registry = env.entity_registry
    tracker = registry.async_get_or_create("device_tracker", DOMAIN, "old", config_entry=entry)
    distance = registry.async_get_or_create("sensor", DOMAIN, "test_vehicle_distance", config_entry=entry,
                                           disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    integration._forget_the_trackers_of_b6(env.hass, entry)
    sensor._enable_distance_sensors(env.hass, entry)
    assert registry.async_get(tracker.entity_id) is None
    assert registry.async_get(distance.entity_id).disabled_by is None
    integration._update_duplicate_issue(env.hass, await env.add_entry(setup=False), removed=entry.entry_id)
    await integration.async_remove_entry(env.hass, entry)


async def test_rename_keeps_custom_label_and_removes_beta_hint(env):
    entry = await env.add_entry(setup=False)
    entry.runtime_data = {"coordinator": MagicMock()}
    entry.runtime_data["coordinator"].data.stop_info = {"nazwa_zespolu": "Test"}
    env.hass.config_entries.async_update_entry(entry, title="Custom")
    integration._use_stop_name_in_title(env.hass, entry)
    assert entry.title == "Custom"
    env.hass.config_entries.async_update_entry(entry, version=2, options={"generated_title": "Earlier"})
    integration._title_line_plainly(env.hass, entry)
    assert "generated_title" not in entry.options
    assert entry.title == "Custom"


async def test_shutdown_failure_does_not_prevent_other_coordinators_unloading():
    hass = MagicMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    first, second = AsyncMock(), AsyncMock()
    first.async_shutdown.side_effect = RuntimeError("unloading")
    entry = SimpleNamespace(runtime_data={"units": {1: {"coordinator": first}, 2: {"coordinator": second}}})
    assert await integration.async_unload_entry(hass, entry)
    second.async_shutdown.assert_awaited_once()


GOLDEN_ENTITY_ATTRS_WITH_SERVICE = {
    "Line, Number",
    "Line, Type",
    "Line, Timezone",
    "Line, Full Timetable",
    "Stop, ID",
    "Stop, Number",
    "Stop, Name",
    "Stop, Street ID",
    "Stop, Latitude",
    "Stop, Longitude",
    "Stop, Timezone",
    "attribution",
    "device_class",
    "icon",
    "entity_picture",  # added in 1.2.0: a badge with the line, the pin on the map card
    "friendly_name",
    "Upcoming, Headsign",
    "Upcoming, Departure Day",
    "Upcoming, Route ID",
    "Upcoming, Brigade",
}


def test_e2e_26_a_stop_name_cannot_add_markdown_to_a_notice():
    from custom_components.ztm_warsaw import _stop_text

    assert _stop_text("7009", "01", "Rynek [click](http://x.example) *Główny*") == "Rynek clickhttpxexample Główny 01 (7009/01)"
    assert _stop_text("7009", "01", "Al. Jerozolimskie, www.evil.example") == "Al. Jerozolimskie, wwwevilexample 01 (7009/01)"
    assert _stop_text("7009", "01", "Rondo ONZ 02") == "Rondo ONZ 02 01 (7009/01)"
    assert "\n" not in _stop_text("7009", "01", "A\n- B")
    assert _stop_text("7009", "01", "<>[]()") == "7009/01"
    assert _stop_text("7009", "01", None) == "7009/01"


async def test_e2e_05_the_stop_attributes_carry_the_position_under_their_own_names_only():
    from custom_components.ztm_warsaw.sensor import _stop_attributes

    attrs = _stop_attributes({"szer_geo": "52.2", "dlug_geo": "21.0"})
    assert (attrs["Stop, Latitude"], attrs["Stop, Longitude"]) == ("52.2", "21.0")
    assert "latitude" not in attrs
    assert "longitude" not in attrs


async def test_transitous_golden_public_contract(hass, enable_custom_integrations):
    entry, entity_id = await install(hass)
    assert entry.version == 2
    assert dict(entry.data) == {"api_key": "", "provider": "transitous", "line": "151", "departures": 3}
    (sub,) = entry.subentries.values()
    assert set(sub.data) == {"busstop_id", "busstop_nr", "transitous"}
    registry = er.async_get(hass)
    pin_id = registry.async_get_entity_id("geo_location", DOMAIN, "pole_city_52.23000_21.01000_01")
    assert pin_id == "geo_location.test_01_151"
    assert registry.async_get(pin_id).config_entry_id == entry.entry_id
    assert registry.async_get(pin_id).device_id is None
    state = hass.states.get(entity_id)
    assert state is not None
    retired = {"Line, Full Timetable", "Stop, Street ID", "Upcoming, Route ID", "Upcoming, Brigade"}
    added = {"Timetable, Provider", "Line, Operator", "Line, Transport Mode",
             "Upcoming, Transitous Route ID", "Upcoming, Wheelchair Accessible"}
    assert ((GOLDEN_ENTITY_ATTRS_WITH_SERVICE - retired) | added) <= set(state.attributes)
    assert retired.isdisjoint(state.attributes)
    assert state.attributes["Upcoming, Transitous Route ID"] == "synthetic_route"
    assert state.attributes["Upcoming, Wheelchair Accessible"] is True
    assert state.attributes["Line, Operator"] == "Test operator"
    assert state.attributes["Line, Transport Mode"] == "BUS"
    assert "Transitous" in state.attributes["attribution"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_golden_keyless_line_has_no_saved_city_secret(hass, enable_custom_integrations):
    entry, entity_id = await install(hass)
    assert dict(entry.data) == {"api_key": "", "line": "151", "departures": 3, "provider": "transitous"}
    assert hass.states.get(entity_id).attributes["Line, Number"] == "151"
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_e2e_43_every_entity_of_a_stop_is_built_on_the_common_base_in_entity_py():
    """The device, the stop's record and the name with the stop in it are written once, in entity.py, not in each platform."""
    from custom_components.ztm_warsaw import calendar, sensor
    from custom_components.ztm_warsaw.entity import ZtmStopEntity

    classes = [sensor.ZTMSensor, sensor.ZTMStatusSensor, sensor.ZTMLastUpdateSensor, sensor.ZTMNextDepartureSensor, calendar.ZTMCalendar]
    assert all(issubclass(cls, ZtmStopEntity) for cls in classes)
    assert not any("device_info" in vars(cls) for cls in classes), "the device is the base class's, not re-defined"


async def test_diagnostics_scrub_misplaced_stop_credentials(hass, enable_custom_integrations):
    entry, _ = await install(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    (stop,) = entry.subentries.values()
    secret = "syntheticHeader.syntheticPayload.syntheticSignature"
    hass.config_entries.async_update_subentry(
        entry, stop, data={**stop.data, "apiKey": secret}, title="Test syntheticSignature"
    )
    report = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    assert "syntheticSignature" not in json.dumps(report)
    assert report["stops"][0]["data"]["apiKey"] == diagnostics.REDACTED


async def test_missing_location_repair_and_remap(hass, enable_custom_integrations):
    from homeassistant.helpers import issue_registry as ir

    entry, ident = await install(hass)
    manager = hass.config_entries
    (stop,) = entry.subentries.values()
    sid = stop.subentry_id
    issue = f"missing_location_{sid}"
    registry = ir.async_get(hass)
    original = er.async_get(hass).async_get(ident)
    data = dict(stop.data, walking_time=6)
    del data["transitous"]
    with patch("custom_components.ztm_warsaw.transitous._request", side_effect=respond) as fetch:
        manager.async_update_subentry(entry, stop, data=data)
        await hass.async_block_till_done()
        notice = registry.async_get_issue(DOMAIN, issue)
        assert notice is not None
        assert notice.translation_key == "missing_location"
        assert hass.states.get(ident).state == "unavailable"
        assert runtimes(entry)[sid]["coordinator"].update_interval is None
        assert await manager.async_reload(entry.entry_id)
        fetch.assert_not_awaited()
        flows = manager.subentries
        result = await flows.async_init((entry.entry_id, "stop"), context={"source": "reconfigure", "subentry_id": sid})
        assert result["step_id"] == "reconfigure"
        for inputs in ({"remap": True, "walking_time": 6}, {"query": "Test"}, {"stop": "Test 01"}):
            result = await flows.async_configure(result["flow_id"], inputs)
        assert result["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
        assert registry.async_get_issue(DOMAIN, issue) is None
        assert entry.subentries[sid].data["walking_time"] == 6
        assert hass.states.get(ident).attributes["Upcoming, Headsign"] == "Test destination"
        restored = er.async_get(hass).async_get(ident)
        assert (restored.unique_id, restored.device_id) == (original.unique_id, original.device_id)
        await manager.async_remove(entry.entry_id)


@pytest.mark.parametrize("remove_line", [True, False])
async def test_missing_location_does_not_block_sibling(hass, enable_custom_integrations, remove_line):
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.helpers import issue_registry as ir
    from types import MappingProxyType

    entry, ident = await install(hass)
    stop = ConfigSubentry(subentry_type="stop", title="Lost 02", unique_id="7009_02",
                          data=MappingProxyType({"busstop_id": "7009", "busstop_nr": "02"}))
    manager = hass.config_entries
    registry = ir.async_get(hass)
    issue = f"missing_location_{stop.subentry_id}"
    with patch("custom_components.ztm_warsaw.transitous._request", side_effect=respond):
        manager.async_add_subentry(entry, stop)
        await hass.async_block_till_done()
        assert registry.async_get_issue(DOMAIN, issue)
        assert hass.states.get(ident).attributes["Upcoming, Headsign"] == "Test destination"
        if remove_line:
            await manager.async_remove(entry.entry_id)
        else:
            manager.async_remove_subentry(entry, stop.subentry_id)
            await hass.async_block_till_done()
            assert await manager.async_unload(entry.entry_id)
        assert registry.async_get_issue(DOMAIN, issue) is None


@patch.object(timetable, "schedule", schedule)
async def test_shared_board_survives_reload_and_removing_a_sibling(env, monkeypatch):
    """Use real HA entry changes with the provider mocked below the shared cache."""
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    monkeypatch.setattr(transitous, "async_nearby", AsyncMock(return_value=[
        {"lat": 52.23, "lon": 21.01, "name": "Test 01", "stopId": "pl-Warszawa_test"}
    ]))
    when = dt_util.utcnow() + timedelta(minutes=45)
    rows = tuple(transitous.Departure("s", line, line, "Test", when, None, False) for line in ("151", "525"))
    fetch = AsyncMock(return_value=transitous.BoardPage(rows, None))
    monkeypatch.setattr(transitous, "async_schedule", fetch)
    manager = env.hass.config_entries
    first = await env.add_entry(line="151")
    cache = board.shared_boards(env.hass)
    for _ in range(3):
        second = await env.add_entry(line="525")
        assert env.state("525").state not in ("unknown", "unavailable")
        await manager.async_remove(second.entry_id)
        await env.settle()
        assert env.state("151").state not in ("unknown", "unavailable")
        assert len(cache._schedules) == 1
        assert not cache._locks
    with pytest.raises(transitous.RateLimited), cache.request(live=True):
        raise transitous.RateLimited("120")
    assert await manager.async_reload(first.entry_id)
    await env.settle()
    assert board.shared_boards(env.hass) is cache
    (stop,) = cache._schedules
    live = AsyncMock(return_value=transitous.BoardPage((), None))
    monkeypatch.setattr(transitous, "async_board", live)
    with pytest.raises(transitous.TransitousError, match="cooling"):
        await cache.get(env.hass, stop)
    live.assert_not_awaited()
    fetch.assert_awaited_once()
    await manager.async_remove(first.entry_id)
    await env.settle()
    clock[0] = 86400
    cache._expire()
    assert not cache._locations
    assert not cache._schedules
    assert not cache._locks
    assert cache._expiry is None
