"""An offline public stop for the production provider on both supported HA versions."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

PLACE = {"name": "Test 01", "lat": 52.23, "lon": 21.01, "stopId": "pl-Warszawa_example"}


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
            "routeShortName": "151", "headsign": "Test destination", "tripId": "synthetic",
            "pickupDropoffType": "NORMAL", "cancelled": False, "tripCancelled": False, "realTime": False,
        }],
    }


async def install(hass):
    """Exercise all setup screens and assert that no city client or token is used."""
    flow = hass.config_entries.flow
    with (
        patch("custom_components.ztm_warsaw.transitous._request", side_effect=respond) as requests,
        patch("custom_components.ztm_warsaw.ZTMStopClient") as old,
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
        old.assert_not_called()
        entry = result["result"]
        assert entry.data["api_key"] == ""
        (stop,) = entry.subentries.values()
        assert stop.data["busstop_nr"] == "01"
        return entry, f"sensor.line_151_from_{stop.data['busstop_id']}_01"
