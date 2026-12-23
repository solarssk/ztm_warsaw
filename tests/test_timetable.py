"""Exercise Transitous schedules and stop selection offline, including midnight and DST."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.ztm_warsaw import board, picker, timetable, transitous as api
from custom_components.ztm_warsaw.client import ZTMApiError, ZTMStopClient
from tests.compat.transitous_fixture import PLACE
from tests.test_transitous import _row

STOP = board.Stop(PLACE["lat"], PLACE["lon"], "Test", "01", False)
HINT = {**PLACE, "type": "STOP", "id": "pl-Warszawa_group"}
NOW = datetime(2026, 12, 23, 22, 59, tzinfo=UTC)


@pytest.mark.parametrize(("day", "hours"), [("2026-03-28", 47), ("2026-10-24", 49), ("2026-12-24", 48)])
def test_two_warsaw_calendar_days(day, hours):
    start, end = timetable.window(datetime.fromisoformat(day + "T12:00Z"))
    assert end - start == timedelta(hours=hours)
    assert start.astimezone(timetable.WARSAW).hour == 0
    assert end.astimezone(timetable.WARSAW).hour == 0


async def test_shared_schedule_over_midnight_filters_neighbors_and_other_lines(monkeypatch):
    hass = SimpleNamespace(data={})
    row = _row(PLACE["stopId"])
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
    assert dep.brygada == "Not available"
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


async def test_geocoder_must_match_one_actual_pole(monkeypatch):
    search = picker.Picker()
    opts = [HINT, HINT, {}, dict(HINT, type="ADDRESS"), dict(HINT, id="other"), dict(HINT, lat="bad"), dict(HINT, lon=0)]
    fetch = AsyncMock(side_effect=[opts, [PLACE], [PLACE], {"place": PLACE, "stopTimes": [_row(PLACE["stopId"])]}])
    monkeypatch.setattr(api, "_request", fetch)
    monkeypatch.setattr(timetable.dt_util, "utcnow", lambda: NOW)
    hass = SimpleNamespace(data={})
    await search.search(hass, "  ")
    fetch.assert_not_called()
    await search.search(hass, " Test ")
    assert list(search.choices) == ["Test 01"]
    assert fetch.await_args.args[2]["text"] == "Test"
    await search.select(hass, "Test 01")
    assert search.stop == STOP
    assert search.lines == {"N00": "N00 → Test terminus"}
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


async def test_city_transport_is_disabled_even_for_an_old_client():
    session = MagicMock()
    client = ZTMStopClient(session, "", "1234", "01", "000")
    with pytest.raises(ZTMApiError):
        await client._attempt("unused", None, True, "GET", None, None, False, 1, 1)
    session.request.assert_not_called()
