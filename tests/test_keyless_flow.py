"""Exercise the keyless setup, upgrade and repair paths without a live provider."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.ztm_warsaw import config_flow as flows, migration, picker, transitous as api
from tests.compat.transitous_fixture import respond
from tests.test_timetable import STOP


@pytest.fixture
def line():
    """Represent an upgraded line with an existing numeric stop ID."""
    sub = SimpleNamespace(subentry_id="original", data={"busstop_id": "1234", "busstop_nr": "01", "walking_time": 8})
    return SimpleNamespace(version=2, data={"line": "151"}, options={}, subentries={"original": sub})


@pytest.fixture
def flow(monkeypatch):
    """Drive the HA step methods with only the HTTP boundary replaced."""
    monkeypatch.setattr(api, "_request", respond)
    instance = flows.ZtmWarsawConfigFlow()
    instance.hass = MagicMock(data={})
    instance._entry_of_line = MagicMock(return_value=None)
    return instance


async def _select(flow):
    """Choose the synthetic pole in either the line or subentry dialog."""
    assert (await flow.async_step_search({"query": "Test"}))["step_id"] == "boarding"
    return await flow.async_step_boarding({"stop": "Test 01"})


async def test_lookup_failures_have_distinct_messages(flow, monkeypatch):
    await flow.async_step_user()
    assert (await flow.async_step_search())["step_id"] == "search"
    assert (await flow.async_step_search({"query": " "}))["errors"] == {"base": "no_stop_found"}
    with monkeypatch.context() as patch:
        patch.setattr(api, "_request", AsyncMock(return_value={"bad": True}))
        assert (await flow.async_step_search({"query": "Test"}))["errors"] == {"base": "transitous_unavailable"}
    await flow.async_step_search({"query": "Test"})
    assert (await flow.async_step_boarding())["step_id"] == "boarding"
    monkeypatch.setattr(api, "async_nearby", AsyncMock(side_effect=api.TransitousError("offline")))
    result = await flow.async_step_boarding({"stop": "Test 01"})
    assert result["errors"] == {"base": "transitous_unavailable"}


async def test_route_is_revalidated_before_writing(flow, monkeypatch):
    await flow.async_step_user()
    assert (await _select(flow))["step_id"] == "route"
    assert (await flow.async_step_route({"line": "000"}))["errors"] == {"base": "no_match"}
    monkeypatch.setattr(picker, "schedule", AsyncMock(side_effect=api.TransitousError("offline")))
    assert (await flow.async_step_route({"line": "151"}))["errors"] == {"base": "transitous_unavailable"}
    flow.hass.config_entries.async_add_subentry.assert_not_called()


async def test_existing_line_add_and_duplicate(flow, line):
    flow._entry_of_line.return_value = line
    await flow.async_step_user()
    await _select(flow)
    assert (await flow.async_step_route({"line": "151"}))["reason"] == "stop_added_transitous"
    add = flow.hass.config_entries.async_add_subentry
    add.assert_called_once()
    sub = add.call_args.args[1]
    line.subentries[sub.subentry_id] = sub
    assert (await flow.async_step_route({"line": "151"}))["reason"] == "already_configured"
    add.assert_called_once()


async def test_no_city_prompts(flow, line):
    assert (await flow.async_step_reauth({}))["reason"] == "reauth_successful"
    assert (await flow.async_step_reconfigure())["reason"] == "manage_stops"
    line.options["other"] = "keep"
    flow_options = flows.ZtmWarsawOptionsFlow(line)
    form = await flow_options.async_step_init()
    assert form["step_id"] == "gps"
    assert form["data_schema"]({}) == {"gps_map": False, "gps_distance": False}
    selected = {"gps_map": False, "gps_distance": True}
    assert (await flow_options.async_step_gps(selected))["data"] == {**selected, "other": "keep"}


@pytest.fixture
def subflow(flow, line):
    """Hold the original subentry stable until the repair has been validated."""
    instance = flows.ZtmStopSubentryFlow()
    instance.hass = flow.hass
    instance.context = {"source": "user"}
    instance._get_entry = MagicMock(return_value=line)
    instance._get_reconfigure_subentry = MagicMock(return_value=line.subentries["original"])
    instance.async_update_and_abort = MagicMock()
    return instance


async def test_add_stop_only_on_selected_line(subflow, line):
    line.data["line"] = "000"
    await subflow.async_step_user()
    assert (await _select(subflow))["errors"] == {"base": "no_match"}
    line.data["line"] = "151"
    await subflow.async_step_user()
    result = await _select(subflow)
    assert result["type"] == "create_entry"
    assert result["data"]["transitous"]["Stop, Name"] == "Test"


@pytest.mark.parametrize("minutes", [0, 12])
async def test_remap_commits_walk_and_location_together(subflow, line, minutes):
    sub = line.subentries["original"]
    sub.data["busstop_nr"] = "02"
    result = await subflow.async_step_reconfigure({"remap": True, "walking_time": minutes})
    assert result["step_id"] == "search"
    assert (await _select(subflow))["errors"] == {"base": "wrong_pole"}
    subflow.async_update_and_abort.assert_not_called()
    assert sub.data["walking_time"] == 8
    sub.data["busstop_nr"] = "01"
    await _select(subflow)
    subflow.async_update_and_abort.assert_called_once_with(
        line, sub, data={**sub.data, "walking_time": minutes, "transitous": picker.stop_data(STOP, "151", "id:synthetic_agency")["transitous"]},
    )


async def test_migration_uses_newest_valid_place_and_never_resurrects_bad_remap(line, monkeypatch):
    hass = MagicMock()
    unit = SimpleNamespace(subentry_id="original", stop_nr="01", line="151", ref="synthetic")
    sub = line.subentries["original"]
    load = AsyncMock(return_value={"answers": [
        {"stop_info": {"nazwa_zespolu": STOP.name, "szer_geo": STOP.lat, "dlug_geo": STOP.lon}},
        {"stop_info": {"szer_geo": "invalid"}}, {}, None,
    ]})
    monkeypatch.setattr(migration.Store, "async_load", load)
    assert await migration.async_stop_location(hass, line, unit) == STOP
    save = hass.config_entries.async_update_subentry
    save.assert_called_once()
    sub.data = save.call_args.kwargs["data"]
    assert sub.data["walking_time"] == 8
    assert set(sub.data["transitous"]) == {"Stop, Name", "Stop, Number", "Line, Number", "Stop, Latitude", "Stop, Longitude"}
    assert await migration.async_stop_location(hass, line, unit) == STOP
    sub.data["transitous"] = {}
    assert await migration.async_stop_location(hass, line, unit) is None
    load.assert_awaited_once()
    del sub.data["transitous"]
    load.return_value = {"answers": [None]}
    assert await migration.async_stop_location(hass, line, unit) is None
    save.assert_called_once()


async def test_single_stop_upgrade_reads_only_valid_cached_location(monkeypatch):
    hass = MagicMock()
    line = SimpleNamespace(version=1, subentries={})
    unit = SimpleNamespace(subentry_id=None, stop_nr="01", line="151", ref="synthetic")
    info = {"nazwa_zespolu": STOP.name, "szer_geo": STOP.lat, "dlug_geo": STOP.lon}
    load = AsyncMock(side_effect=[None, {"answers": {}}, {"answers": [{"stop_info": info}]}])
    monkeypatch.setattr(migration.Store, "async_load", load)
    assert await migration.async_stop_location(hass, line, unit) is None
    assert await migration.async_stop_location(hass, line, unit) is None
    assert await migration.async_stop_location(hass, line, unit) == STOP
    hass.config_entries.async_update_subentry.assert_not_called()


def test_legacy_vehicle_setting_migrates_once_without_overwriting_user_choices(line, monkeypatch):
    hass = MagicMock()
    line.entry_id = "synthetic"
    line.data.update({"apiKey": "synthetic", "api_key": "synthetic"})
    line.options.update({"apikey": "synthetic", "show_vehicles": True, "gps_distance": False})
    monkeypatch.setattr(migration.ir, "async_delete_issue", MagicMock())
    migration.migrate_transitous_line(hass, line)
    update = hass.config_entries.async_update_entry
    update.assert_called_once_with(
        line, data={"line": "151", "api_key": "", "provider": "transitous"},
        options={"gps_map": True, "gps_distance": False},
    )
    line.data, line.options = update.call_args.kwargs.values()
    migration.migrate_transitous_line(hass, line)
    update.assert_called_once()


async def test_repair_selects_operator_without_changing_original_identity(subflow, line, monkeypatch):
    from datetime import UTC, datetime

    rows = tuple(api.Departure("test", code, "151", code, datetime.now(UTC), None, False, agency_id=code)
                 for code in ("a", "b"))
    monkeypatch.setattr(picker, "schedule", AsyncMock(return_value=api.BoardPage(rows, None)))
    await subflow.async_step_reconfigure({"remap": True, "walking_time": 8})
    assert (await _select(subflow))["step_id"] == "route"
    key = next(k for k, route in subflow._selection.routes.items() if route == ("151", "id:b"))
    await subflow.async_step_route({"line": key})
    sub = line.subentries["original"]
    data = subflow.async_update_and_abort.call_args.kwargs["data"]
    assert data["busstop_id"] == sub.data["busstop_id"]
    assert data["transitous"]["operator"] == "id:b"


async def test_operator_change_requires_new_selection(flow, monkeypatch):
    from datetime import UTC, datetime

    def page(operator):
        """One provider for the selected short code."""

        return api.BoardPage((api.Departure("test", "trip", "151", "A", datetime.now(UTC), None, False,
                                           agency_id=operator),), None)
    fetch = AsyncMock(side_effect=[page("a"), page("b")])
    monkeypatch.setattr(picker, "schedule", fetch)
    await flow.async_step_user()
    await _select(flow)
    assert (await flow.async_step_route({"line": "151"}))["errors"] == {"base": "no_match"}


async def test_walking_time_edit_keeps_boarding_identity(subflow, line):
    stop = line.subentries["original"]
    stop.title = "Test 01"
    subflow.async_show_form = MagicMock(side_effect=lambda **kwargs: kwargs)
    form = await subflow.async_step_reconfigure()
    assert form["data_schema"]({}) == {"walking_time": 8, "remap": False}
    await subflow.async_step_reconfigure({"walking_time": 4})
    subflow.async_update_and_abort.assert_called_once_with(line, stop, data={**stop.data, "walking_time": 4})


async def test_remap_suggests_only_public_name_and_preserves_a_failed_edit(subflow, line, monkeypatch):
    sub = line.subentries["original"]
    sub.data["transitous"] = picker.stop_data(STOP, "151")["transitous"]
    request = AsyncMock(side_effect=api.TransitousError("failure"))
    monkeypatch.setattr(api, "_request", request)
    form = await subflow.async_step_reconfigure({"remap": True, "walking_time": 4})
    field, = form["data_schema"].schema
    assert field.description == {"suggested_value": "Test"}
    request.assert_not_awaited()
    retry = await subflow.async_step_search({"query": " Other stop "})
    assert retry["errors"] == {"base": "transitous_unavailable"}
    field, = retry["data_schema"].schema
    assert field.description == {"suggested_value": "Other stop"}
    assert sub.data["walking_time"] == 8
    subflow.async_update_and_abort.assert_not_called()
