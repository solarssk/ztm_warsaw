"""An offline public stop for the production provider on both supported HA versions."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

from tests.compat.gps_fixture import TRIP, _assignment, _event, _fleet, _header, _report

PLACE = {"name": "Test 01", "lat": 52.23, "lon": 21.01, "stopId": "pl-Warszawa_123401"}


async def respond(_hass, url, params):
    """Use a misleading group ID and require the precise one for the timetable."""
    if url.endswith("/v1/geocode"):
        return [{**PLACE, "id": "pl-Warszawa_group", "type": "STOP"}]
    if url.endswith("/map/stops"):
        return [PLACE]
    if not url.endswith("/stoptimes") or params.get("stopId") != PLACE["stopId"]:
        raise AssertionError("Unexpected provider call")
    stamp = datetime.now(UTC) + timedelta(minutes=45)
    return {
        "place": PLACE,
        "stopTimes": [{
            "place": {**PLACE, "scheduledDeparture": stamp.isoformat()},
            "routeShortName": "151", "headsign": "Test destination", "tripId": TRIP,
            "routeId": "synthetic_route", "agencyName": "Test operator", "agencyId": "synthetic_agency", "mode": "BUS", "wheelchairAccessible": "ACCESSIBLE",
            "pickupDropoffType": "NORMAL", "cancelled": False, "tripCancelled": False, "realTime": False,
        }],
    }


async def install(hass):
    """Exercise all setup screens and assert that no city client or token is used."""
    flow = hass.config_entries.flow
    with (
        patch("custom_components.ztm_warsaw.transitous._request", side_effect=respond) as requests,
    ):
        result = await flow.async_init("ztm_warsaw", context={"source": "user"})
        assert result["step_id"] == "search", result
        result = await flow.async_configure(result["flow_id"], {"query": "Test"})
        assert result["step_id"] == "boarding", result
        result = await flow.async_configure(result["flow_id"], {"stop": "Test 01"})
        assert result["step_id"] == "route", result
        result = await flow.async_configure(result["flow_id"], {"line": "151"})
        await hass.async_block_till_done()
        assert result["type"] == "create_entry", result
        assert requests.await_count == 4
        entry = result["result"]
        assert entry.data["api_key"] == ""
        (stop,) = entry.subentries.values()
        assert stop.data["busstop_nr"] == "01"
        assert stop.data["transitous"]["operator"] == "id:synthetic_agency"
        return entry, f"sensor.line_151_from_{stop.data['busstop_id']}_01"


async def _exercise_outage(hass, entry, entity_id, pin_id, feed):
    """Use a loaded line and the native registries to verify both provider transitions."""
    from homeassistant.helpers import entity_registry as er

    from custom_components.ztm_warsaw import card, gps, transitous

    (unit,) = entry.runtime_data["units"].values()
    coordinator = unit["coordinator"]
    coordinator.walking_minutes = 35
    stamp = int(datetime.now(UTC).timestamp()) - 3
    stale = _header(stamp - 3600)
    fallback = _header(stamp) + _event(number=b"TEST01", lat=PLACE["lat"] + 0.001, stamp=stamp)
    duties = _fleet(_report("TEST01", stamp=stamp, headsign="Test destination"))
    positions = _header(stamp) + _assignment(number=b"TEST01", vehicle=b"3:TEST01", stamp=stamp, lat=PLACE["lat"] + 0.001)
    newer = _header(stamp + 1) + _assignment(number=b"TEST01", vehicle=b"3:TEST01", stamp=stamp + 1, lat=PLACE["lat"] + 0.001)
    registry = er.async_get(hass)
    retired = registry.async_get_or_create(
        "geo_location", "ztm_warsaw", "vehicle_151_9998", config_entry=entry,
        suggested_object_id="line_151_vehicles_map_line_151_9998",
    ).entity_id
    assert len(list(coordinator.known())) == 1
    with (
        patch.object(gps, "_download", side_effect=[stale, duties, fallback, positions, duties, fallback, newer, duties]),
    ):
        for recovering in (True, True, False):
            with patch.object(gps, "monotonic", return_value=max(feed._next, feed._backup_next) + 1):
                await feed.poll()
            assert feed.backup_active("151") == recovering
    await hass.async_block_till_done()
    pin = hass.states.get(pin_id)
    distance = hass.states.get(entity_id + "_vehicle_distance")
    assert pin.attributes["Trip match"] == "schedule"
    assert pin.attributes["Trip ID"] == TRIP
    assert "zbiorkom.live" in pin.attributes["attribution"] == distance.attributes["attribution"]
    assert round(float(distance.state)) == 111
    trip = transitous.Departure("test", TRIP, "151", "Test destination", datetime.now(UTC), None, False)
    connection = MagicMock()
    assert card._pin(hass, connection, trip)["gps"] == {"entity": pin_id, "trip": TRIP}
    assert registry.async_get(retired) is not None
    assert not feed.backup_active("151")
    last = _header(stamp + 2) + _assignment(number=b"TEST01", vehicle=b"3:TEST01", stamp=stamp + 2)
    with (
        patch.object(gps, "_download", side_effect=[last, duties]),
        patch.object(gps, "monotonic", return_value=max(feed._next, feed._backup_next) + 1),
    ):
        await feed.poll()
    await hass.async_block_till_done()
    assert registry.async_get(retired) is None
    assert registry.async_get(pin_id) is not None
    with (
        patch.object(gps, "_download", side_effect=[positions, gps.FeedError("HTTP 503", 120)]),
        patch.object(gps, "monotonic", return_value=max(feed._next, feed._backup_next) + 1),
    ):
        await feed.poll()
    await hass.async_block_till_done()
    line_pin = hass.states.get(pin_id)
    assert line_pin.attributes["Vehicle number"] == "TEST01"
    assert "Trip ID" not in line_pin.attributes
    assert "Trip match" not in line_pin.attributes
    assert card._pin(hass, connection, trip) == {}
    assert hass.states.get(entity_id + "_vehicle_distance").state == "unknown"
    assert not feed.has_polled("151")
    with (
        patch.object(gps, "_download", side_effect=[stale, fallback]),
        patch.object(gps, "monotonic", return_value=max(feed._next, feed._backup_next) + 1),
    ):
        await feed.poll()
        assert feed.backup_active("151")
    await hass.async_block_till_done()
    assert "Trip match" not in hass.states.get(pin_id).attributes
    assert "mkuran.pl" in hass.states.get(pin_id).attributes["attribution"]
    assert card._pin(hass, connection, trip)["gps"]["entity"] == pin_id


async def exercise_gps(hass, entry, entity_id):
    """Enable both native selectors, verify a trip and map pin, then unload via options."""
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    from custom_components.ztm_warsaw import gps

    async def positions(_hass, url, _limit):
        """Pass both Zbiorkom reports through the real decoder and feed."""
        stamp = int(datetime.now(UTC).timestamp()) - 5
        if url == gps.DUTIES:
            return _fleet(_report("TEST01", stamp=stamp, headsign="Test destination"))
        assert url == gps.POSITIONS
        return _header(stamp) + _assignment(number=b"TEST01", vehicle=b"3:TEST01", lat=PLACE["lat"] + 0.001, stamp=stamp)

    async def select(enabled):
        """Commit both choices through the same options flow as the HA frontend."""
        manager = hass.config_entries.options
        result = await manager.async_init(entry.entry_id)
        assert result["step_id"] == "gps", result
        result = await manager.async_configure(result["flow_id"], {"gps_map": enabled, "gps_distance": enabled})
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()

    # Simulate an existing 1.2 fleet with a returning bus and a retired brigade pin.
    devices = dr.async_get(hass)
    registry = er.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("ztm_warsaw", "vehicles_151")}, name="Line 151",
    )
    def register(number, name):
        """Seed a real HA registry entry with the pre-grouping identifiers."""
        return registry.async_get_or_create(
            "geo_location", "ztm_warsaw", f"vehicle_151_{number}", config_entry=entry,
            device_id=device.id, suggested_object_id=name, original_name=name,
        ).entity_id

    retired = register("9999", "Line 151 Brigade 12 → Test")
    returning = register("TEST01", "Line 151 TEST01")
    stop_ids = set(entry.subentries)
    feed = gps.gps_feed(hass)
    with patch.object(gps, "_download", side_effect=positions) as fetch, patch(
        "custom_components.ztm_warsaw.transitous._request", side_effect=respond
    ):
        await select(True)
        assert fetch.await_count == 2
        (unit,) = entry.runtime_data["units"].values()
        coordinator = unit["coordinator"]
        coordinator.walking_minutes = 35
        feed._publish()
        await hass.async_block_till_done()
        distance = hass.states.get(entity_id + "_vehicle_distance")
        assert distance and distance.attributes["Status"] == "tracking", distance
        assert round(float(distance.state)) == 111
        assert "zbiorkom.live" in distance.attributes["attribution"]
        pins = [s for s in hass.states.async_all("geo_location") if s.attributes.get("Vehicle number") == "TEST01"]
        assert len(pins) == 1
        assert pins[0].attributes['Trip ID'] == TRIP
        assert pins[0].attributes["attribution"] == distance.attributes["attribution"]
        pin_id = pins[0].entity_id
        assert pin_id == returning
        (sid,) = set(entry.subentries) - stop_ids
        assert entry.subentries[sid].subentry_type == "vehicles"
        assert registry.async_get(entity_id).config_subentry_id in stop_ids
        for ident in (retired, returning):
            pin = registry.async_get(ident)
            assert pin.device_id == device.id and pin.config_subentry_id == sid
        moved = devices.async_get(device.id)
        if hasattr(moved, "config_subentry_id"):
            assert moved.config_subentry_id == sid
        else:
            assert moved.config_entries_subentries[entry.entry_id] == {sid}
        feed._publish()
        await hass.async_block_till_done()
        assert registry.async_get(retired) is not None
        assert "Brigade" not in pins[0].attributes
        original = feed._positions
        feed._positions = (replace(original[0], brigade="04"),)
        feed._publish()
        await hass.async_block_till_done()
        assert hass.states.get(pin_id).attributes["Brigade"] == "04"
        assert registry.async_get(pin_id).has_entity_name
        assert hass.states.get(pin_id).name == "Line 151 Brigade 04 → Test destination"
        assert hass.states.get(pin_id).attributes["Vehicle number"] == "TEST01"
        feed._positions = original
        feed._publish()
        await hass.async_block_till_done()
        assert "Brigade" not in hass.states.get(pin_id).attributes
        assert hass.states.get(pin_id).name == "Line 151 Vehicle TEST01 → Test destination"
        registry.async_update_entity(pin_id, name="Test pin")
        await hass.async_block_till_done()
        saved = feed._positions
        feed._positions = ()
        feed._publish()
        await hass.async_block_till_done()
        assert hass.states.get(pin_id) is None
        assert registry.async_get(pin_id).name == "Test pin"
        feed._positions = saved
        feed._publish()
        await hass.async_block_till_done()
        assert hass.states.get(pin_id).attributes["Vehicle number"] == "TEST01"
        assert registry.async_get(pin_id).name == "Test pin"
        registry.async_update_entity(pin_id, name=None)
        registry.async_update_entity_options(pin_id, "conversation", {"should_expose": False})
        await hass.async_block_till_done()
        feed._positions = ()
        feed._publish()
        await hass.async_block_till_done()
        assert hass.states.get(pin_id) is None
        assert registry.async_get(pin_id) is not None
        stamp = feed._last
        feed._accept(gps.Snapshot(stamp + 1, 0, 0, (), verified_lines=frozenset({"151"})), {"151"})
        feed._publish()
        await hass.async_block_till_done()
        assert registry.async_get(pin_id) is not None
        assert registry.async_get(retired) is None
        assert hass.states.get(retired) is None
        feed._accept(gps.Snapshot(stamp + 2, 0, 0, (), verified_lines=frozenset({"151"})), {"151"})
        feed._publish()
        await hass.async_block_till_done()
        assert registry.async_get(pin_id) is None
        feed._accept(gps.Snapshot(stamp + 3, 1, 1, saved, verified_lines=frozenset({"151"})), {"151"})
        feed._publish()
        await hass.async_block_till_done()
        assert hass.states.get(pin_id).attributes["Trip ID"] == TRIP
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert set(entry.subentries) == stop_ids | {sid}
        assert registry.async_get(pin_id).config_subentry_id == sid
        # A reload drops old positions and respects the existing poll interval.
        with patch.object(gps, "monotonic", return_value=feed._next + 1):
            await feed.poll()
        await hass.async_block_till_done()
        assert hass.states.get(pin_id).attributes["Trip ID"] == TRIP
        assert entry.options["gps_map"] and entry.options["gps_distance"]
        await _exercise_outage(hass, entry, entity_id, pin_id, feed)
        hass.config_entries.async_remove_subentry(entry, sid)
        await hass.async_block_till_done()
        assert not entry.options["gps_map"] and entry.options["gps_distance"]
        assert set(entry.subentries) == stop_ids
        await select(True)
        await select(False)
        assert set(entry.subentries) == stop_ids
        assert hass.states.get(entity_id + "_vehicle_distance") is None
        assert hass.states.get(pins[0].entity_id) is None
        assert not feed._wants and feed._unsub is None and feed._expiry is None
        assert hass.states.get(entity_id).attributes["Upcoming, Headsign"] == "Test destination"
