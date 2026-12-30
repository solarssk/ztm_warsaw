"""Exercise Transitous schedules and stop selection offline, including midnight and DST."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.ztm_warsaw.providers.transitous import parse_board
from custom_components.ztm_warsaw.providers.transport import ResponseTooLarge
from custom_components.ztm_warsaw import board, coordinator, entity as entities, geo_location, picker, sensor, timetable, transitous as api
from tests.compat.transitous_fixture import PLACE
from tests.test_transitous import _row

STOP = board.Stop(PLACE["lat"], PLACE["lon"], "Test", "01", False)
HINT = {**PLACE, "areas": [{"name": "Warszawa", "adminLevel": 6}], "type": "STOP", "id": "pl-Warszawa_group"}
NOW = datetime(2026, 12, 23, 22, 59, tzinfo=UTC)


@pytest.mark.parametrize(("day", "hours"), [("2026-03-28", 47), ("2026-10-24", 49), ("2026-12-24", 48)])
def test_two_warsaw_calendar_days(day, hours):
    start, end = timetable.window(datetime.fromisoformat(day + "T12:00Z"))
    assert end - start == timedelta(hours=hours)
    assert start.astimezone(timetable.WARSAW).hour == 0
    assert end.astimezone(timetable.WARSAW).hour == 0


async def test_shared_schedule_over_midnight_filters_neighbors_and_other_lines(monkeypatch):
    hass = MagicMock(data={})
    row = _row(PLACE["stopId"], routeId="test_route", agencyName="Test operator", mode="BUS", wheelchairAccessible="ACCESSIBLE")
    wrong = _row("other")
    other_line = _row(PLACE["stopId"], routeShortName="000")
    fetch = AsyncMock(return_value={"place": PLACE, "stopTimes": [row, row, wrong, other_line]})
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[PLACE]))
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    sources = [timetable.TransitousSource(hass, STOP, line) for line in ("N00", "000", "001")]
    first, second, empty = await asyncio.gather(*(s.get() for s in sources))
    assert fetch.await_count == 1
    assert len(second.departures) == 1
    assert empty.departures == []
    (dep,) = first.departures
    assert dep.moment == datetime(2026, 12, 23, 23, 3, tzinfo=UTC)
    assert dep.czas == "00:03:00"
    assert not hasattr(dep, "brygada")
    assert (dep.route_id, dep.agency_name, dep.mode, dep.wheelchair_confirmed) == ("test_route", "Test operator", "BUS", True)
    params = fetch.await_args.args[2]
    assert params["window"] == "172800"
    assert params["realtimeMode"] == "OFF"
    assert params["exactRadius"] == "true"
    assert params["radius"] == "0"
    assert "apikey" not in params
    await timetable.schedule(hass, STOP, NOW + timedelta(hours=1))
    assert fetch.await_count == 2


async def test_unmatched_and_malformed_schedule_never_mean_no_service(monkeypatch):
    fetch = AsyncMock(return_value={"place": PLACE, "stopTimes": []})
    monkeypatch.setattr(api, "_request", fetch)
    start, end = timetable.window(NOW)
    with pytest.raises(api.TransitousError):
        await api.async_schedule(None, "wrong", True, start, end)
    assert "radius" not in fetch.await_args.args[2]
    source = timetable.TransitousSource(None, None, "000")
    with pytest.raises(api.TransitousError):
        await source.get()


async def test_catalog_must_match_one_actual_pole(monkeypatch):
    search = picker.Picker()
    opts = [HINT, HINT, {}, dict(HINT, type="ADDRESS"), dict(HINT, id="other"), dict(HINT, lat="bad"), dict(HINT, lon=0)]
    fetch = AsyncMock(side_effect=[opts, [PLACE], [PLACE], {"place": PLACE, "stopTimes": [_row(PLACE["stopId"])]}])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    hass = MagicMock(data={})
    await search.search(hass, "  ")
    fetch.assert_not_called()
    await search.search(hass, " Test ")
    assert list(search.choices) == ["Test 01"]
    assert fetch.await_args.args[2]["grouped"] == "false"
    await search.select(hass, "Test 01")
    assert search.stop == STOP
    assert search.lines == {"N00": "N00 → Test terminus"}
    event = parse_board({"stopTimes": [_row(PLACE["stopId"], agencyName="Test operator")]}, PLACE["stopId"])
    monkeypatch.setattr(picker, "schedule", AsyncMock(return_value=event))
    await search.refresh(hass)
    assert search.lines == {"N00": "N00 → Test terminus (Test operator)"}
    assert fetch.await_args.args[2]["stopId"] == PLACE["stopId"]
    with pytest.raises(api.TransitousError):
        picker._exact(STOP, [PLACE, dict(PLACE, stopId="pl-Warszawa_unknown")])
    with pytest.raises(api.TransitousError):
        picker._exact(STOP, [dict(PLACE, lat="nan"), dict(PLACE, lon=None), dict(PLACE, name="Test 02")])


@pytest.mark.parametrize(("pole", "parent", "label"), [
    ("00", "pl-Polish-Trains_000", "Test"), ("A12", "pl-Warszawa_example", "Test A12")
])
def test_platforms_resolve_to_one_station(pole, parent, label):
    hint = picker._candidate(dict(HINT, id=parent, name=label))
    assert hint.station
    assert hint.pole == pole
    platform = dict(PLACE, name=label, parentId=parent)
    stop = picker._exact(hint, [platform])
    assert stop.resolve([platform]) == parent


def test_prevent_duplicate_after_upgrading_a_numeric_identifier():
    data = picker.stop_data(STOP, "000")
    assert data["busstop_id"].startswith("t")
    entry = SimpleNamespace(version=2, data={"line": "000"}, options={}, subentries={
        "existing": SimpleNamespace(data={**data, "busstop_id": 1234})
    })
    assert picker.configured(entry, STOP)
    assert not picker.configured(entry, STOP, "existing")
    assert not picker.configured(entry, board.Stop(STOP.lat, STOP.lon, "Test", "02", False))


async def test_picker_groups_all_directions_and_persists_pole_kind(monkeypatch):
    search = picker.Picker()
    with pytest.raises(api.TransitousError, match="selected"):
        await search.refresh(None)
    search.stop = STOP
    rows = tuple(api.Departure("test", str(i), "S3", name, NOW, None, name == "C")
                 for i, name in enumerate(["B", "A", "A", "C"]))
    monkeypatch.setattr(picker, "schedule", AsyncMock(return_value=api.BoardPage(rows, None)))
    await search.refresh(None)
    assert search.lines == {"S3": "S3 → A, B"}
    data = picker.stop_data(STOP, "S3")
    assert board.Stop.from_sensor(data["transitous"]) == STOP
    entry = SimpleNamespace(version=2, data={"line": "S3"}, options={}, subentries={
        "existing": SimpleNamespace(data={"busstop_id": data["busstop_id"], "busstop_nr": "01"})
    })
    assert picker.configured(entry, STOP)


@pytest.fixture
def scheduled():
    """Run the actual coordinator logic without starting HA's background tasks."""
    instance = object.__new__(coordinator.ZTMStopCoordinator)
    instance.client = timetable.TransitousSource(None, STOP, "151")
    instance.stop_id, instance.stop_nr, instance.line = "1234", "01", "151"
    instance.walking_minutes = 2
    instance._plan_unsub = None
    instance._previous = None
    instance._started = False
    instance._api_error = False
    instance.last_update_success = True
    instance.data = timetable.ZTMDepartureData([], {}, NOW.date())
    return instance


async def test_initial_wait_for_a_busy_pole_has_a_deadline(scheduled, monkeypatch):
    lock = asyncio.Lock()

    async def blocked(_coordinator):
        """Stand in for an initial refresh queued behind another line."""
        await lock.acquire()

    monkeypatch.setattr(coordinator, "SETUP_DEADLINE", 0)
    monkeypatch.setattr(coordinator.DataUpdateCoordinator, "async_config_entry_first_refresh", blocked)
    async with lock:
        with pytest.raises(coordinator.ConfigEntryNotReady, match="Transitous") as failure:
            await scheduled.async_config_entry_first_refresh()
    assert failure.value.translation_domain == coordinator.DOMAIN
    assert failure.value.translation_key == "timetable_timeout"
    assert not scheduled._started


@pytest.mark.parametrize("existing", [None, "native_retry"])
async def test_legacy_setup_inherits_only_missing_translations(scheduled, monkeypatch, existing):
    failure = coordinator.ConfigEntryNotReady(translation_key=existing)
    failure.__cause__ = coordinator.UpdateFailed(
        "diagnostic", translation_domain=coordinator.DOMAIN, translation_key="timetable_unavailable",
    )
    monkeypatch.setattr(coordinator.DataUpdateCoordinator, "async_config_entry_first_refresh", AsyncMock(side_effect=failure))
    with pytest.raises(coordinator.ConfigEntryNotReady) as raised:
        await scheduled.async_config_entry_first_refresh()
    assert raised.value is failure
    assert raised.value.translation_key == (existing or "timetable_unavailable")
    assert not scheduled._started


async def test_provider_failure_never_becomes_an_empty_schedule(scheduled, monkeypatch):
    monkeypatch.setattr(timetable, "schedule", AsyncMock(side_effect=api.TransitousError("invalid")))
    scheduled._retry_soon = MagicMock()
    for started in (False, True):
        scheduled._started = started
        with pytest.raises(coordinator.UpdateFailed, match="line 151, stop 1234/01: invalid.*retry"):
            await scheduled._fetch()
        assert scheduled.api_error
        assert scheduled._retry_soon.call_count == int(started)


def test_status_is_local_to_today_and_recomputes_at_midnight(scheduled, monkeypatch):
    status = sensor.ZTMStatusSensor(scheduled, "151", "1234", "01")
    status.hass = MagicMock()
    track = MagicMock()
    monkeypatch.setattr(sensor, "async_track_point_in_time", track)
    monkeypatch.setattr(sensor.dt_util, "utcnow", lambda: NOW)
    scheduled.data.departures = [timetable.ZTMDepartureDataReading(dt=NOW + timedelta(minutes=10))]
    status._refresh()
    assert status.native_value == "no_service_today"
    track.assert_called_once_with(status.hass, status._wake_up, datetime(2026, 12, 23, 23, 0, 1, tzinfo=UTC))
    assert status._compute(NOW + timedelta(minutes=2)) == "running"
    scheduled.data.departures.append(timetable.ZTMDepartureDataReading(dt=NOW))
    assert status._compute(NOW) == "after_last_departure"
    assert status._compute(NOW - timedelta(minutes=1)) == "cannot_catch"
    scheduled.last_update_success = False
    assert status._compute(NOW) == "waiting"


def test_repeated_hour_timestamps_survive_the_sensor(scheduled):
    entity = sensor.ZTMSensor(scheduled, "original", "1234", "01", "151", 3)
    first = datetime(2026, 10, 25, 0, 20, tzinfo=UTC)
    rows = [timetable.ZTMDepartureDataReading(dt=first + timedelta(hours=i)) for i in range(2)]
    entity._update_departure_info(rows, first)
    assert entity.native_value == first
    assert entity.extra_state_attributes["Next 1, Departure Time"] == "02:20"
    assert entity.extra_state_attributes["Next 1, Departure Timestamp"] == rows[1].moment.isoformat()


def test_transitous_attributes_only_show_confirmed_metadata(scheduled):
    entity = sensor.ZTMSensor(scheduled, "original", "1234", "01", "151", 3)
    rows = [
        timetable.ZTMDepartureDataReading(dt=NOW, route_id="test_route", agency_name="Test operator",
                                         mode="REGIONAL_RAIL", wheelchair_confirmed=True),
        timetable.ZTMDepartureDataReading(dt=NOW + timedelta(minutes=5)),
    ]
    entity._update_departure_info(rows, NOW)
    attrs = entity.extra_state_attributes
    assert attrs["Line, Type"] == "Regional rail"
    assert attrs["Line, Operator"] == "Test operator"
    assert attrs["Line, Transport Mode"] == "REGIONAL_RAIL"
    assert attrs["Upcoming, Transitous Route ID"] == "test_route"
    assert attrs["Upcoming, Wheelchair Accessible"] is True
    assert "Next 1, Wheelchair Accessible" not in attrs
    assert "Upcoming, Brigade" not in attrs
    assert "Upcoming, Route ID" not in attrs
    assert "Stop, Street ID" not in attrs
    assert "Line, Full Timetable" not in attrs
    assert attrs["Stop, ID"] == "1234"
    entity._set_no_departures()
    assert "Upcoming, Transitous Route ID" not in entity.extra_state_attributes
    assert "Upcoming, Brigade" not in entity.extra_state_attributes
    assert "Note" not in entity.extra_state_attributes
    assert entity.extra_state_attributes["Timetable, Provider"] == "Transitous"
    scheduled.device_per_stop = True
    scheduled.data.departures = rows
    info = entities.device_info("151", scheduled)
    assert info["manufacturer"] == "Test operator"
    assert info["configuration_url"] is None
    assert info["model"] == "Regional rail"
    assert info["identifiers"] == {("ztm_warsaw", "line_151_1234_01")}


async def test_upgrade_retires_vehicles_but_keeps_stops_and_customizations(monkeypatch, scheduled):
    hass = MagicMock(data={})
    entry = MagicMock(options={"show_vehicles": True})
    entry.runtime_data = {"units": {"stop": {"client": scheduled.client, "coordinator": scheduled}}}
    registry, devices = MagicMock(), MagicMock()
    devices.async_get.return_value = SimpleNamespace(name_by_user=None, area_id=None, labels=set(), disabled_by=None)
    monkeypatch.setattr(sensor.er, "async_get", lambda _: registry)
    monkeypatch.setattr(geo_location.dr, "async_get", lambda _: devices)
    monkeypatch.setattr(geo_location, "MapLayers", MagicMock())
    records = [SimpleNamespace(
        unique_id=uid, domain=domain, entity_id=f"{domain}.{uid}", device_id=uid,
        platform="ztm_warsaw", name=name, icon=None, disabled_by=None,
    ) for uid, domain, name in [
        ("vehicle_151_test", "geo_location", None), ("stop_test", "geo_location", None),
        ("a_vehicle_distance", "sensor", None), ("b_vehicle_distance", "sensor", "Custom"),
    ]]
    monkeypatch.setattr(sensor.er, "async_entries_for_config_entry", lambda *_: records)
    monkeypatch.setattr(sensor.er, "async_entries_for_device", lambda *_: [])
    await geo_location.async_setup_entry(hass, entry, MagicMock())
    await sensor.async_setup_entry(hass, entry, MagicMock())
    devices.async_remove_device.assert_called_once_with("vehicle_151_test")
    assert [call.args[0] for call in registry.async_remove.call_args_list] == [
        "geo_location.vehicle_151_test", "sensor.a_vehicle_distance",
    ]
    registry.async_update_entity.assert_called_once_with(
        "sensor.b_vehicle_distance", disabled_by=sensor.er.RegistryEntryDisabler.INTEGRATION,
    )


@pytest.mark.parametrize(("line", "prefix", "query", "station"), [
    ("WKD", board.WKD_PREFIX, "WKD Test", False),
    ("R1", "pl-Polish-Trains_", "Test", True),
    ("RE31", "pl-Polish-Trains_", "Test", True),
])
async def test_regional_station_from_search_to_reload_and_board(monkeypatch, line, prefix, query, station):
    from custom_components.ztm_warsaw import utils

    ident = prefix + "test"
    sign = "Test" if station else "Test WKD"
    place = dict(PLACE, name=sign, stopId=ident + "_platform" if station else ident)
    if station:
        place["parentId"] = ident
    hint = dict(HINT, id=ident, name=query)
    dep = _row(place["stopId"], routeShortName=line, agencyId="KM" if station else None)
    dep["place"].update(place)
    page = {"place": {"stopId": ident}, "stopTimes": [dep]}
    fetch = AsyncMock(side_effect=[[place, dict(PLACE, name="Other 01")], *([[hint]] if station else []), [place], [place], page, [place], page])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    search = picker.Picker()
    hass = MagicMock(data={})
    await search.search(hass, query)
    await search.select(hass, sign)
    assert search.lines == {line: f"{line} → Test terminus" + (" (KM)" if station else "")}
    assert search.stop.name == sign
    assert utils.get_line_icon(line) == "mdi:train"
    assert utils.get_line_class(line) == "rail"
    if line == "WKD":
        assert utils.get_line_type(line) == "Urban rail"
        with pytest.raises(api.TransitousError):
            picker._exact(search.stop, [place, dict(place, stopId=ident + "_other")])
    saved = picker.stop_data(search.stop, line)
    if line == "WKD":
        assert board.Stop.from_sensor(picker.stop_data(search.stop, "A1")["transitous"]) == search.stop
        assert saved["transitous"].pop("wkd") is True  # Simulate the first WKD preview.
    else:
        assert "wkd" not in saved["transitous"]
    restored = board.Stop.from_sensor(saved["transitous"])
    assert restored == search.stop
    with pytest.raises(api.TransitousError):
        restored.resolve([dict(place, stopId="pl-Warszawa_test", parentId="pl-Warszawa_test")])
    result, _ = await board.Boards().get(hass, restored)
    assert [row.line for row in result.departures] == [line]
    assert fetch.await_args.args[2]["stopId"] == ident
    assert ("exactRadius" in fetch.await_args.args[2]) is not station


async def test_same_line_from_multiple_operators_is_never_merged(monkeypatch):
    search = picker.Picker()
    search.stop = STOP
    rows = tuple(api.Departure("test", str(i), line, destination, NOW, None, False,
                               agency_name=name, agency_id=ident)
                 for i, (line, destination, name, ident) in enumerate([
                     ("1", "A", "Operator", "a"), ("1", "B", "Operator", "b"),
                     ("1", "C", None, None), ("1", "D", "Operator", "a"),
                     ("2", "E", None, "c"), ("3", "F", "Other", None),
                 ]))
    page = api.BoardPage(rows, None)
    fetch = AsyncMock(return_value=page)
    monkeypatch.setattr(picker, "schedule", fetch)
    await search.refresh(None)
    assert len(search.lines) == 4
    choices = {operator: key for key, (_, operator) in search.routes.items()}
    assert search.lines[choices["id:a"]] == "1 → A, D (Operator (id:a))"
    assert search.lines[choices["id:b"]] == "1 → B (Operator (id:b))"
    assert search.lines["2"] == "2 → E (c)"
    assert search.lines["3"] == "3 → F (Other)"
    assert picker.stop_data(STOP, "1", "id:a")["transitous"]["operator"] == "id:a"
    assert {d.headsign for d in timetable.line_departures(page, "1", "id:a")} == {"A", "D"}
    with pytest.raises(api.TransitousError, match="Cannot confirm"):
        timetable.line_departures(page, "1", "id:missing")
    with pytest.raises(api.TransitousError, match="Multiple operators"):
        timetable.readings(page, "1")
    assert [r.kierunek for r in timetable.readings(page, "1", "id:b")] == ["B"]
    fetch.return_value = api.BoardPage(tuple(reversed(rows)), None)
    await search.refresh(None)
    assert {operator: key for key, (_, operator) in search.routes.items()} == choices


@pytest.mark.parametrize(("subentry_id", "location", "expected"), [
    ("original", STOP, "id:a"), ("original", None, ""), (None, STOP, ""),
])
async def test_runtime_keeps_operator_on_reload(hass, monkeypatch, subentry_id, location, expected):
    import custom_components.ztm_warsaw as integration
    from custom_components.ztm_warsaw.entries import StopUnit

    monkeypatch.setattr(integration, "async_stop_location", AsyncMock(return_value=location))
    unit = StopUnit("test", subentry_id, "1234", "01", "151")
    entry = SimpleNamespace(subentries={"original": SimpleNamespace(data={
        "transitous": {"operator": "id:a"},
    })})
    runtime = await integration._build_stops(hass, entry, [unit])
    await runtime[subentry_id]["coordinator"].async_shutdown()
    assert runtime[subentry_id]["client"].operator == expected


@pytest.mark.parametrize(("operator", "agency_id", "agency_name", "unresolved"), [
    ("id:a", None, "A", True),
    ("id:a", None, None, True),
    ("id:a", "b", "B", False),
    ("name:A", "a", "A", True),
    ("name:A", "b", None, True),
    ("name:A", "b", "B", False),
])
def test_operator_binding_never_confuses_missing_identity_with_no_service(operator, agency_id, agency_name, unresolved):
    row = api.Departure("test", "trip", "1", "A", NOW, None, False, agency_id=agency_id, agency_name=agency_name)
    page = api.BoardPage((row,), None)
    if unresolved:
        with pytest.raises(api.TransitousError, match="Cannot confirm"):
            timetable.readings(page, "1", operator)
    else:
        assert timetable.readings(page, "1", operator) == []
    assert timetable.readings(api.BoardPage((), None), "1", operator) == []


def test_cancelled_other_operator_does_not_block_legacy_schedule_or_live_board():
    running = api.Departure("test", "running", "1", "A", NOW, None, False, agency_id="a")
    cancelled_same = api.Departure("test", "cancelled-a", "1", "A", NOW, None, True, agency_id="a")
    cancelled_other = api.Departure("test", "cancelled-b", "1", "B", NOW, None, True, agency_id="b")
    page = api.BoardPage((running, cancelled_same, cancelled_other), None)
    assert [r.trip_id for r in timetable.readings(page, "1")] == ["running"]
    assert timetable.line_departures(page, "1") == [running, cancelled_same]
    assert timetable.line_departures(page, "1", "id:a") == [running, cancelled_same]
    cancelled = api.BoardPage((cancelled_same, cancelled_other), None)
    assert timetable.readings(cancelled, "1") == []
    assert timetable.line_departures(cancelled, "1", "id:a") == [cancelled_same]
    with pytest.raises(api.TransitousError, match="Multiple operators"):
        timetable.line_departures(cancelled, "1")


def test_saved_name_can_display_a_confirmed_cancellation():
    cancelled = api.Departure("test", "cancelled", "1", "A", NOW, None, True, agency_name="A")
    page = api.BoardPage((cancelled,), None)
    assert timetable.line_departures(page, "1", "name:A") == [cancelled]
    assert timetable.readings(page, "1", "name:A") == []


def test_unconfirmed_active_service_is_not_hidden_by_a_confirmed_cancellation():
    cancelled = api.Departure("test", "cancelled", "1", "A", NOW, None, True, agency_id="a")
    unknown = api.Departure("test", "unknown", "1", "A", NOW, None, False, agency_name="A")
    page = api.BoardPage((cancelled, unknown), None)
    with pytest.raises(api.TransitousError, match="Cannot confirm"):
        timetable.line_departures(page, "1", "id:a")
    with pytest.raises(api.TransitousError, match="Cannot confirm"):
        timetable.readings(page, "1", "id:a")


async def test_unconfirmed_operator_is_a_diagnostic_refresh_error(scheduled, monkeypatch):
    scheduled.client = timetable.TransitousSource(None, STOP, "151", "id:a")
    row = api.Departure("test", "trip", "151", "A", NOW, None, False, agency_name="A")
    monkeypatch.setattr(timetable, "schedule", AsyncMock(return_value=api.BoardPage((row,), None)))
    with pytest.raises(coordinator.UpdateFailed, match="Cannot confirm the saved operator"):
        await scheduled._fetch()
    assert scheduled.api_error


def test_holiday_without_departures_keeps_timestamp_unknown_but_status_explains_it(scheduled, monkeypatch):
    """An empty two-day calendar is not an API failure, nor a fabricated next departure."""
    monkeypatch.setattr(sensor.dt_util, "utcnow", lambda: NOW)
    entity = sensor.ZTMSensor(scheduled, "original", "1234", "01", "151", 3)
    entity._apply_coordinator_data(False)
    status = sensor.ZTMStatusSensor(scheduled, "151", "1234", "01")
    assert entity.native_value is None
    assert entity.extra_state_attributes["Upcoming, Headsign"] == "No service"
    assert entity.extra_state_attributes["Timetable, Provider"] == "Transitous"
    assert status._compute(NOW) == "no_service_today"
    scheduled._api_error = True
    assert status._compute(NOW) == "city_error"


async def test_same_sign_in_separate_towns(monkeypatch):
    search = picker.Picker()
    town = {"adminLevel": 8, "name": "Town"}
    other = dict(HINT, lat=52.4, areas=[{}, town])
    search._group([HINT, HINT, other])
    assert len(search.choices) == 2
    far = search.choices["Test 01 (Town)"]
    assert picker.stop_data(far, "1")["busstop_id"] != picker.stop_data(STOP, "1")["busstop_id"]
    assert not picker._same_place(picker.stop_data(far, "1")["transitous"], STOP, "")
    assert not picker._same_place({}, STOP, "")
    assert not picker._same_place(picker.stop_data(STOP, "1", "id:A")["transitous"], STOP, "id:B")
    assert not picker._same_place(picker.stop_data(STOP, "1")["transitous"], board.Stop(52.23, 21.01, "Other", "01", False), "")
    assert not picker._same_place(picker.stop_data(STOP, "1")["transitous"], board.Stop(52.23, 21.01, "Test", "00", True), "")
    assert picker._area({"areas": [None]}, 8) == ""
    assert picker._area({}, 6) == ""
    rail = dict(HINT, id="pl-Polish-Trains_test", name="Test")
    for areas in (None, [], [{"adminLevel": 6, "name": "powiat sochaczewski"}]):
        assert picker._candidate(dict(rail, areas=areas)) is None
    assert picker._candidate(dict(rail, areas=[{"adminLevel": 6, "name": "powiat pruszkowski"}])).station


async def test_mainline_choices_exclude_intercity_and_unidentified_trains(monkeypatch):
    search = picker.Picker()
    search.stop = board.Stop(52.23, 21.01, "Test", "00", True)
    rows = tuple(api.Departure("test", line, line, "A", NOW, None, False, agency_id=ident, agency_name=name)
                 for line, ident, name in [("S1", "SKM", None), ("R1", None, "Koleje Mazowieckie"),
                                          ("IC", "IC", "SKM Warszawa"), ("R2", None, None), ("L", "LKA", None)])
    monkeypatch.setattr(picker, "schedule", AsyncMock(return_value=api.BoardPage(rows, None)))
    await search.refresh(None)
    assert set(search.lines) == {"S1", "R1"}
    rail = picker.stop_data(board.Stop(52.23, 21.01, "Test", "80", True), "S1")
    assert picker._same_place(rail["transitous"], search.stop, "")
    with pytest.raises(api.TransitousError):
        board.Stop.from_sensor({**rail["transitous"], "Stop, Latitude": 49.5})


async def test_cached_schedule_without_location_has_no_invented_id(monkeypatch):
    monkeypatch.setattr(timetable, "schedule", AsyncMock(return_value=api.BoardPage((), None)))
    source = timetable.TransitousSource(MagicMock(data={}), STOP, "151")
    assert "boarding_id" not in (await source.get()).stop_info


def test_mixed_identities_share_a_station_pin_and_editor_key(scheduled):
    scheduled.data.stop_info = {**timetable.stop_info(STOP), "boarding_id": "pl-Polish-Trains_test"}
    entity = sensor.ZTMSensor(scheduled, "original", "1234", "80", "151", 3)
    entity._update_departure_info([timetable.ZTMDepartureDataReading(dt=NOW)], NOW)
    assert entity.extra_state_attributes["Stop, Transitous ID"] == "pl-Polish-Trains_test"
    station = sensor.ZTMSensor(scheduled, "new", "t123", "00", "R1", 3)
    station._renew_name()
    assert station._attr_translation_placeholders == {"stop": "Test"}
    entity._renew_name()
    assert entity._attr_translation_placeholders == {"stop": "Test 80"}
    layers = geo_location.MapLayers(None)
    add = MagicMock()
    for line, ident, pole in [("R1", "t123", "00"), ("S1", "1234", "80")]:
        coord = MagicMock(data=scheduled.data, stop_id=ident, stop_nr=pole, line=line)
        coord.client.stop = board.Stop(STOP.lat, STOP.lon, "Test", pole, True)
        layers._entries[line] = SimpleNamespace(runtime_data={"coordinator": coord})
        layers._adders[line] = add
    layers.refresh()
    add.assert_called_once()
    (pin,) = add.call_args.args[0]
    assert pin.name == "Test (R1, S1)"
    assert pin.unique_id == "pole_rail_test"


def test_identical_stop_names_do_not_merge_signs_or_networks():
    city = geo_location._pole_id(STOP)
    other = board.Stop(STOP.lat + 0.01, STOP.lon, "Test", "01", False)
    metro = board.Stop(STOP.lat, STOP.lon, "Test", "M1", True)
    rail = board.Stop(STOP.lat, STOP.lon, "Test", "00", True)
    wkd = board.Stop(STOP.lat, STOP.lon, "Test", "00", False, wkd=True)
    keys = {geo_location._pole_id(place) for place in (other, metro, rail, wkd)}
    assert len(keys) == 4
    assert city not in keys
    platform = board.Stop(STOP.lat + 0.0002, STOP.lon, "TEST", "80", True)
    assert geo_location._pole_id(platform) == geo_location._pole_id(rail)


def test_two_operators_at_one_sign_keep_the_same_marker_across_feed_changes():
    layers = geo_location.MapLayers(None)
    add = MagicMock()
    for line, operator in (("151", "id:one"), ("525", "id:two")):
        data = picker.stop_data(STOP, line, operator)
        coord = MagicMock(stop_id=data["busstop_id"], stop_nr=STOP.pole, line=line)
        coord.client = timetable.TransitousSource(None, STOP, line, operator)
        coord.data.stop_info = {**timetable.stop_info(STOP), "boarding_id": f"feed_{line}"}
        layers._entries[line] = SimpleNamespace(runtime_data={"coordinator": coord})
        layers._adders[line] = add
    layers.refresh()
    add.assert_called_once()
    (pin,) = add.call_args.args[0]
    assert pin.extra_state_attributes["Lines"] == "151, 525"
    assert pin.unique_id == "pole_city_52.23000_21.01000_01"


def test_timetable_span_uses_only_the_current_warsaw_day(scheduled, monkeypatch):
    """At 23:59 keep the morning departure but exclude tomorrow's midnight service."""
    monkeypatch.setattr(sensor.dt_util, "utcnow", lambda: NOW)
    rows = [timetable.ZTMDepartureDataReading(dt=NOW + timedelta(minutes=m)) for m in (1, -5, -1439, -1440)]
    scheduled.data = timetable.ZTMDepartureData(rows, {}, NOW.date())
    entity = sensor.ZTMSensor(scheduled, "original", "1234", "01", "151", 3)
    attrs = entity.extra_state_attributes
    assert attrs["Timetable, First Departure"] == "00:00"
    assert attrs["Timetable, Last Departure"] == "23:54"


async def test_grouped_search_finds_other_poles_and_restores_existing_stop(monkeypatch):
    hass = MagicMock(data={})
    search = picker.Picker()
    hint = dict(HINT, id="pl-Warszawa_114601", name="Test")
    sign = dict(PLACE, stopId="pl-Warszawa_114603", name="Test", stopCode="03")
    metro = dict(sign, stopId="pl-Warszawa_1146M:P1", parentId="pl-Warszawa_1146M", stopCode="C20")
    others = [dict(sign, stopId="pl-Warszawa_124603"), dict(sign, stopId=hint["id"], stopCode="01")]
    nearby = [sign, *others, metro, dict(metro, stopId="pl-Warszawa_1146M:P2")]
    page = {"place": sign, "stopTimes": [_row(sign["stopId"], tripId="current")]}
    fetch = AsyncMock(side_effect=[nearby, [sign, others[1]], [sign, others[1]], page])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    await search.search(hass, "Test")
    search.expand("Test (1146)")
    assert set(search.choices) == {"Test 01", "Test 03", "Test C20"}
    assert search.choices["Test C20"].resolve(nearby) == metro["parentId"]
    await search.select(hass, "Test 03")
    assert search.lines == {"N00": "N00 → Test terminus"}
    assert fetch.await_args.args[2]["stopId"] == sign["stopId"]
    restored = board.Stop.from_sensor({**picker.stop_data(STOP, "N00")["transitous"], "Stop, Number": "03"})
    assert restored == search.stop
    assert restored.resolve(nearby[:1]) == sign["stopId"]
    with pytest.raises(api.TransitousError):
        restored.resolve([others[1], dict(sign, stopCode="wrong"), dict(sign, name="Other")])
    with pytest.raises(api.TransitousError):
        restored.resolve(nearby)


@pytest.mark.parametrize("empty", [True, False])
async def test_expand_local_group_without_requesting_its_signs(monkeypatch, empty):
    from custom_components.ztm_warsaw import config_flow

    flow = config_flow.TransitousSteps()
    flow.hass = MagicMock(data={})
    flow.async_show_form = lambda **kwargs: kwargs
    flow._begin_search()

    sign = dict(PLACE, name="Test", stopCode="03", stopId="pl-Warszawa_114603")
    fetch = AsyncMock(return_value=[sign, dict(sign, stopId="pl-Warszawa_124603")])
    monkeypatch.setattr(api, "_request", fetch)
    assert (await flow.async_step_search({config_flow.CONF_QUERY: "Test"}))["step_id"] == "boarding"
    assert fetch.await_count == 1
    if empty:
        flow._selection.groups["Test (1146)"].clear()
    result = await flow.async_step_boarding({config_flow.CONF_STOP: "Test (1146)"})
    assert result["step_id"] == ("search" if empty else "boarding")
    assert list(flow._selection.choices) == ([] if empty else ["Test 03"])


async def test_exact_sign_search_never_substitutes_a_neighbor(monkeypatch):
    search = picker.Picker()
    hass = MagicMock(data={})
    sign = dict(PLACE, name="Test", stopCode="03", stopId="pl-Warszawa_114603")
    fetch = AsyncMock(side_effect=[{"place": sign}, api.StopNotFound(), {"place": dict(sign, stopCode="01")}])
    monkeypatch.setattr(api, "_request", fetch)
    await search.search(hass, "1146/03")
    assert list(search.choices) == ["Test 03"]
    assert fetch.await_args.args[2]["stopId"] == sign["stopId"]
    await search.search(hass, "1146 04")
    assert not search.choices
    with pytest.raises(api.TransitousError):
        await search.search(hass, "114603")


async def test_numeric_group_keeps_embedded_poles_without_stop_code(monkeypatch):
    hass = MagicMock(data={})
    search = picker.Picker()
    hint = dict(HINT, id="pl-Warszawa_114601")
    sign = dict(PLACE, stopId=hint["id"])
    nearby = [sign, dict(sign, stopId="pl-Warszawa_114602", name="Test")]
    page = {"place": sign, "stopTimes": [_row(sign["stopId"])]}
    fetch = AsyncMock(side_effect=[nearby, nearby, nearby, page])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    await search.search(hass, "Test")
    assert list(search.choices) == ["Test 01"]
    await search.select(hass, "Test 01")
    assert search.stop == STOP
    assert fetch.await_args.args[2]["stopId"] == sign["stopId"]


@pytest.mark.parametrize(("code", "line"), [("A14", "M1"), ("C11", "M2")])
async def test_metro_interchange_scopes_picker_and_live_board(monkeypatch, code, line):
    parent = "pl-Warszawa_interchange"
    places = [
        dict(PLACE, stopId=parent + ":1", parentId=parent, name="Test A14"),
        dict(PLACE, stopId=parent + ":2", parentId=parent, name="Test", stopCode="C11"),
    ]
    rows = []
    for i, place in enumerate(places, 1):
        for direction in ("North", "South"):
            row = _row(routeShortName=f"M{i}", headsign=direction, tripId=f"{i}-{direction}")
            row["place"].update(place)
            rows.append(row)
    hass = MagicMock(data={})
    fetch = AsyncMock(return_value={"place": {"stopId": parent}, "stopTimes": rows})
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=places))
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    search = picker.Picker()
    search.stop = board.Stop(STOP.lat, STOP.lon, "Test", code, True)
    await search.refresh(hass)
    assert search.lines == {line: f"{line} → North, South"}
    live, _ = await board.shared_boards(hass).get(hass, search.stop)
    assert [(d.line, d.headsign) for d in live.departures] == [(line, "North"), (line, "South")]
    assert [call.args[2]["mode"] for call in fetch.await_args_list] == ["SUBWAY", "SUBWAY"]


def test_missing_metro_platform_is_not_no_service():
    payload = {"stopTimes": [_row("pl-Warszawa_test")]}
    with pytest.raises(api.TransitousError, match="platform code"):
        parse_board(payload, "pl-Warszawa_test", station=True)


async def test_large_timetable_splits_at_an_exclusive_boundary(monkeypatch):
    middle = NOW + timedelta(days=1)
    rows = []
    for instant in (NOW, middle, middle + timedelta(days=1)):
        row = _row(tripId=instant.isoformat())
        row["place"]["scheduledDeparture"] = instant.isoformat()
        rows.append(row)
    data = {"place": {"stopId": "pole"}, "stopTimes": rows}
    fetch = AsyncMock(side_effect=[ResponseTooLarge(), data, data])
    monkeypatch.setattr(api, "_request", fetch)
    page = await api.async_schedule(None, "pole", False, NOW, NOW + timedelta(days=2))
    assert [d.scheduled for d in page.departures] == [NOW, middle]
    assert [call.args[2]["window"] for call in fetch.await_args_list] == ["172800", "86400", "86400"]
    assert fetch.await_args.args[2]["time"] == middle.isoformat()


@pytest.mark.parametrize(("seconds", "calls"), [(1, 1), (172800, 2)])
async def test_oversize_retries_are_bounded(monkeypatch, seconds, calls):
    fetch = AsyncMock(side_effect=ResponseTooLarge())
    monkeypatch.setattr(api, "_request", fetch)
    end = NOW + timedelta(seconds=seconds)
    with pytest.raises(ResponseTooLarge):
        await api.async_schedule(None, "pole", False, NOW, end)
    assert fetch.await_count == calls


async def test_failed_second_half_never_populates_the_schedule_cache(monkeypatch):
    hass = MagicMock(data={})
    data = {"place": PLACE, "stopTimes": [_row(PLACE["stopId"])]}
    fetch = AsyncMock(side_effect=[ResponseTooLarge(), data, api.TransitousError("offline"), data])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(api, "async_nearby", AsyncMock(return_value=[PLACE]))
    with pytest.raises(api.TransitousError, match="offline"):
        await timetable.schedule(hass, STOP, NOW)
    assert len((await timetable.schedule(hass, STOP, NOW)).departures) == 1
    assert fetch.await_count == 4


def test_changed_city_operator_is_not_a_confirmed_empty_timetable():
    running = _row("pl-Warszawa_01", agencyId="new")
    cancelled = _row("pl-Warszawa_01", agencyId="old", cancelled=True)
    page = parse_board({"stopTimes": [running]}, "pl-Warszawa_01")
    with pytest.raises(api.TransitousError, match="Cannot confirm"):
        timetable.readings(page, "N00", "id:old")
    assert len(timetable.readings(page, "N00", "id:new")) == 1
    assert timetable.readings(page, "N01", "id:old") == []
    page = parse_board({"stopTimes": [cancelled, running]}, "pl-Warszawa_01")
    assert timetable.readings(page, "N00", "id:old") == []


@pytest.mark.parametrize(("name", "group", "query"), [
    ("Stare Babice Rynek", "6115", "Stare Babice Rynek 01"),
    ("Stare Babice Wołodyjowskiego", "6147", "WOŁODYJOWSKIEGO"),
    ("Stare Babice Wołodyjowskiego", "6147", "  Wołodyjowskiego   01  "),
])
async def test_geocoder_collision_recovers_warsaw_poles(monkeypatch, name, group, query):
    """The geocoder can hide WTP behind a local operator, even if it returns other WTP hits."""
    hass = MagicMock(data={})
    search = picker.Picker()
    first = dict(PLACE, stopId=f"pl-Warszawa_{group}01", name=name, stopCode="01")
    second = dict(first, stopId=f"pl-Warszawa_{group}02", stopCode="02")
    wrong = dict(first, stopId="pl-Grodziskie-Przewozy-Autobusowe_123")
    fetch = AsyncMock(side_effect=[[wrong, first, second, first], [first, wrong]])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(picker, "schedule", AsyncMock(return_value=api.BoardPage((), None)))
    await search.search(hass, query)
    assert list(search.choices) == ([name + " 01"] if query.strip().endswith("01") else [name + " 01", name + " 02"])
    await search.select(hass, name + " 01")
    assert search.stop == board.Stop(first["lat"], first["lon"], name, "01", False)


async def test_catalog_refresh_and_failure(monkeypatch):
    hass = MagicMock(data={})
    clock = [0]
    monkeypatch.setattr(board, "monotonic", lambda: clock[0])
    new = dict(PLACE, stopId="pl-Warszawa_614701:1", name="Wołodyjowskiego", stopCode="01")
    fetch = AsyncMock(side_effect=[[], [PLACE], [PLACE, new], api.RateLimited("120"), [new]])
    monkeypatch.setattr(api, "_request", fetch)
    search = picker.Picker()
    with pytest.raises(api.TransitousError):
        await search.search(hass, "Test")
    await asyncio.gather(search.search(hass, "Test"), picker.Picker().search(hass, "1234"))
    await search.search(hass, "wolodyjowskiego")
    assert not search.choices
    assert fetch.await_count == 2
    clock[0] = 900
    await search.search(hass, "wolodyjowskiego")
    assert list(search.choices) == ["Wołodyjowskiego 01"]
    clock[0] += 901
    await search.search(hass, "6147")
    assert fetch.await_count == 3
    clock[0] += 86400
    await search.search(hass, "Test")
    assert search.choices
    assert fetch.await_count == 4
    clock[0] += 901
    await search.search(hass, "Test")
    assert not search.choices
    assert fetch.await_count == 5


def test_catalog_discards_invalid_rows():
    from custom_components.ztm_warsaw.providers.catalog import build

    assert len(build([{}, PLACE, dict(PLACE, lat="bad"), dict(PLACE, lon=0)])) == 1


async def test_invalid_rail_response_and_invalid_signs(monkeypatch):
    search = picker.Picker()
    search._group([{}, dict(HINT, lat=None), dict(HINT, lon=0), dict(HINT, id="other")])
    assert not search.choices
    rail = dict(PLACE, stopId="pl-Polish-Trains_station", name="Test")
    monkeypatch.setattr(api, "_request", AsyncMock(side_effect=[[PLACE, rail], {}]))
    with pytest.raises(api.TransitousError, match="Transitous returned malformed stop search results"):
        await search.search(MagicMock(data={}), "Test")


def test_timetable_survives_only_a_bounded_failure_with_a_future_departure(scheduled, monkeypatch):
    scheduled.last_update_success = False
    scheduled._api_error = True
    scheduled.last_update_success_time = NOW - timedelta(minutes=65)
    scheduled.data.departures = [timetable.ZTMDepartureDataReading(dt=NOW + timedelta(hours=4))]
    monkeypatch.setattr(sensor.dt_util, "utcnow", lambda: NOW)
    entry = sensor.ZTMSensor(scheduled, "original", "1234", "01", "151", 3)
    assert entry.available
    assert entry.extra_state_attributes["Timetable, Stale"]
    assert not scheduled.is_fresh(NOW)
    assert not scheduled.is_usable(NOW + timedelta(minutes=55))
    scheduled.data.departures.clear()
    assert not entry.available
    scheduled.last_update_success = True
    assert "Timetable, Stale" not in entry.extra_state_attributes


def test_plan_expiry_is_not_extended_by_retry(scheduled, monkeypatch):
    scheduled.hass = MagicMock()
    scheduled.async_update_listeners = MagicMock()
    scheduled.last_update_success_time = NOW - timedelta(minutes=80)
    later = MagicMock()
    monkeypatch.setattr(coordinator, "async_call_later", later)
    monkeypatch.setattr(coordinator.dt_util, "utcnow", lambda: NOW)
    scheduled._limit_plan()
    scheduled._limit_plan()
    later.assert_called_once_with(scheduled.hass, 2400, scheduled._expire_plan)
    scheduled._expire_plan(NOW)
    scheduled.async_update_listeners.assert_called_once()
    scheduled._limit_plan()
    scheduled._cancel_plan_expiry()
    later.return_value.assert_called_once()
    scheduled.last_update_success_time = NOW - timedelta(hours=3)
    scheduled._limit_plan()
    assert later.call_count == 2
