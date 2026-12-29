"""Exercise Transitous boarding rules offline using synthetic MOTIS responses."""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.ztm_warsaw import client as adapter, transitous as api
from custom_components.ztm_warsaw.providers import transport
from custom_components.ztm_warsaw.providers.transitous import parse_board


def _row(stop: str = "pole", **changes):
    """Build a minimal scheduled night departure that tests can turn into a live one."""
    return {
        "place": {
            "stopId": stop,
            "scheduledDeparture": "2026-12-24T00:03:00+01:00",
            "departure": "2026-12-23T23:04:00Z",
            "departureTimestampReason": "NO_RT_DATA",
        },
        "routeShortName": "N00",
        "headsign": "Test terminus",
        "tripId": "night",
        "realTime": False,
        "cancelled": False,
        "tripCancelled": False,
        "pickupDropoffType": "NORMAL",
        **changes,
    }


@pytest.mark.parametrize("flag", ["ACCESSIBLE", "NOT_ACCESSIBLE", "UNKNOWN", None, True, 1, {}])
def test_wheelchair_access_needs_positive_trip_evidence(flag):
    calls = [_row(wheelchairAccessible=flag), _row(), _row(wheelchairAccessible=flag, tripCancelled=True)]
    page = parse_board({"stopTimes": calls}, "pole")
    assert [trip.wheelchair_confirmed for trip in page.departures] == [flag == "ACCESSIBLE", False, False]



@pytest.mark.parametrize("value", [None, "", " ", 42, {}])
def test_optional_metadata_does_not_invalidate_timetable(value):
    (event,) = parse_board({"stopTimes": [_row(routeId=value, agencyName=value, mode=value, agencyId=value)]}, "pole").departures
    assert (event.route_id, event.agency_name, event.mode, event.agency_id) == (None, None, None, None)


def test_only_the_requested_pole_and_no_false_zero_delay():
    page = parse_board(
        {"stopTimes": [_row("other"), _row(), _row(pickupDropoffType="NOT_ALLOWED")], "nextPageCursor": "later"},
        "pole",
    )
    assert page.next_cursor == "later"
    assert page.departures == (
        api.Departure(
            "pole", "night", "N00", "Test terminus", datetime(2026, 12, 23, 23, 3, tzinfo=UTC), None, False
        ),
    )


@pytest.mark.parametrize("reason", ["OBSERVED", "PREDICTED", "PROPAGATED", "INCONSISTENT_RT", "NO_RT_DATA"])
def test_departure_specific_realtime(reason):
    row = _row(realTime=True)
    row["place"]["departureTimestampReason"] = reason
    (event,) = parse_board({"stopTimes": [row]}, "pole").departures
    if reason in {"INCONSISTENT_RT", "NO_RT_DATA"}:
        assert event.estimated is None
    else:
        assert event.estimated == datetime(2026, 12, 23, 23, 4, tzinfo=UTC)


@pytest.mark.parametrize("flag", ["cancelled", "tripCancelled"])
def test_preserve_cancelled_calls_without_offering_departure(flag):
    row = _row(realTime=True, pickupDropoffType="NOT_ALLOWED", **{flag: True})
    row["place"]["departureTimestampReason"] = "PREDICTED"
    (event,) = parse_board({"stopTimes": [row]}, "pole").departures
    assert event.cancelled
    assert event.estimated is None


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"stopTimes": {}},
        {"stopTimes": [None]},
        {"stopTimes": [_row(), {}]},
        {"stopTimes": [_row(cancelled="false")]},
        {"stopTimes": [_row(pickupDropoffType="unknown")]},
        {"stopTimes": [_row(place={"stopId": "pole", "scheduledDeparture": "2026-12-24T06:00:00"})]},
        {"stopTimes": [_row(tripId="")]},
    ],
)
def test_bad_data_is_never_an_empty_timetable(payload):
    with pytest.raises(api.TransitousError):
        parse_board(payload, "pole")


@pytest.fixture
def session(monkeypatch):
    """Replace the shared HA session and component version lookup without opening sockets."""
    client = MagicMock()
    monkeypatch.setattr(adapter, "async_get_clientsession", lambda hass: client)
    monkeypatch.setattr(adapter, "user_agent", AsyncMock(return_value="ztm_warsaw/test"))
    response = client.get.return_value.__aenter__.return_value
    response.status = 200
    response.json = AsyncMock(return_value={"stopTimes": []})
    response.headers = {}
    response.content_type = "application/json"
    response.content = MagicMock()

    async def chunks(_size):
        """Simulate a streaming HTTP body without opening a socket."""
        yield json.dumps(await response.json()).encode()

    response.content.iter_chunked.side_effect = chunks
    return client, response


async def test_exact_pole_on_christmas_eve(session):
    client, _ = session
    board = await api.async_board(None, "pole", when=datetime.fromisoformat("2026-12-24T06:00:00+01:00"))
    assert board == api.BoardPage((), None)
    client.get.assert_called_once_with(
        "https://api.transitous.org/api/v6/stoptimes",
        params={
            "stopId": "pole",
            "n": "20",
            "radius": "0",
            "exactRadius": "true",
            "time": "2026-12-24T05:00:00+00:00",
        },
        headers={"User-Agent": "ztm_warsaw/test", "Accept-Encoding": "identity"},
        allow_redirects=False,
        auto_decompress=False,
    )


async def test_station_includes_only_its_own_platforms(session):
    client, response = session
    row = _row("platform", routeShortName="S00")
    row["place"]["parentId"] = "station"
    response.json.return_value = {"stopTimes": [_row("other"), row]}
    page = await api.async_board(None, "station", station=True, cursor="later")
    assert [d.stop_id for d in page.departures] == ["platform"]
    assert client.get.call_args.kwargs["params"] == {"stopId": "station", "pageCursor": "later", "n": "20"}


async def test_first_rail_page_reaches_the_next_morning_in_one_request(session):
    client, response = session
    station = "pl-Polish-Trains_test"
    evening = _row(station, tripId="today", routeShortName="S4", headsign="South")
    morning = _row(station, tripId="tomorrow", routeShortName="S4", headsign="South")
    evening["place"]["scheduledDeparture"] = "2026-12-28T22:41:00+01:00"
    morning["place"]["scheduledDeparture"] = "2026-12-29T05:41:00+01:00"
    events = [evening, *[_row("other") for _ in range(42)], morning]

    async def limited_response():
        """Return only as many events as the station query actually requested."""
        return {"stopTimes": events[:int(client.get.call_args.kwargs["params"]["n"])]}

    response.json.side_effect = limited_response
    page = await api.async_board(None, station, station=True)
    assert [event.trip_id for event in page.departures] == ["today", "tomorrow"]
    client.get.assert_called_once()


async def test_invalid_page_arguments_do_not_contact_provider(session):
    client, _ = session
    with pytest.raises(ValueError):
        await api.async_board(None, "pole", when=datetime(2026, 12, 24))
    with pytest.raises(ValueError):
        await api.async_board(None, "pole", when=datetime.now(UTC), cursor="next")
    client.get.assert_not_called()


async def test_retry_after_is_passed_up_without_retry(session):
    client, response = session
    response.status = 429
    response.headers = {"Retry-After": "180"}
    with pytest.raises(api.RateLimited) as error:
        await api.async_board(None, "pole")
    assert error.value.retry_after == "180"
    client.get.assert_called_once()


async def test_http_and_transport_errors(session):
    _, response = session
    response.status = 503
    with pytest.raises(api.TransitousError, match="503"):
        await api.async_board(None, "pole")
    response.status = 200
    response.json.side_effect = TimeoutError
    with pytest.raises(api.TransitousError, match="request failed"):
        await api.async_board(None, "pole")

async def test_nearby_requests_ungrouped_stops_and_rejects_bad_lists(session):
    client, response = session
    response.json.return_value = [{"name": "Test 01"}]
    assert await api.async_nearby(None, 0, 0) == response.json.return_value
    assert client.get.call_args.kwargs["params"]["grouped"] == "false"
    response.json.return_value = [None]
    with pytest.raises(api.TransitousError):
        await api.async_nearby(None, 0, 0)


@pytest.mark.parametrize(("encoding", "content_type", "reason"), [
    ("gzip", "application/json", "encoding"),
    ("identity", "text/html", "type"),
])
async def test_reject_unexpected_representation(session, encoding, content_type, reason):
    _, response = session
    response.headers = {"Content-Encoding": encoding}
    response.content_type = content_type
    with pytest.raises(api.TransitousError, match=reason):
        await api.async_board(None, "pole")
    response.content.iter_chunked.assert_not_called()


async def test_streaming_limit_rejects_large_chunked_json(session, monkeypatch):
    _, response = session
    monkeypatch.setattr(transport, "_MAX_BYTES", 16)

    async def chunks(_size):
        """A response without Content-Length can still exceed the byte limit."""
        yield b" " * 12
        yield b" " * 12
        pytest.fail("Read beyond the body limit")

    response.content.iter_chunked.side_effect = chunks
    with pytest.raises(api.TransitousError, match="too large"):
        await api.async_board(None, "pole")


@pytest.mark.parametrize("payload", [b"not json", b"[" * 5000 + b"]" * 5000], ids=["invalid-json", "nested-json"])
async def test_invalid_json_and_deeply_nested_json_are_request_errors(session, payload):
    _, response = session

    async def chunks(_size):
        """Yield the malformed or deeply nested payload."""
        yield payload

    response.content.iter_chunked.side_effect = chunks
    with pytest.raises(api.TransitousError):
        await api.async_board(None, "pole")


async def test_missing_sign_is_not_an_empty_timetable(session):
    _, response = session
    response.status = 404
    assert await api.async_sign(None, "1146", "03") is None
    with pytest.raises(api.TransitousError):
        await api.async_board(None, "pl-Warszawa_114603")


async def test_warsaw_live_window_keeps_late_trips_and_honours_busy_servers(session):
    client, response = session
    before = datetime.now(UTC).timestamp()
    await api.async_board(None, "pl-Warszawa_test")
    params = client.get.call_args.kwargs["params"]
    assert params["n"] == "40"
    assert before - 1801 <= datetime.fromisoformat(params["time"]).timestamp() <= datetime.now(UTC).timestamp() - 1800
    response.status = 503
    response.headers = {"Retry-After": "100"}
    with pytest.raises(api.ServiceUnavailable) as error:
        await api.async_board(None, "pl-Warszawa_test")
    assert error.value.retry_after == "100"


def _street_row(offset: int):
    """Build a unique call near the page boundary, in seconds from the current time."""
    row = _row("pl-Warszawa_test", tripId=str(offset))
    at = datetime.now(UTC) + timedelta(seconds=offset)
    row["place"]["scheduledDeparture"] = at.isoformat(timespec="seconds")
    return row


@pytest.mark.parametrize("cursor", [None, "more"])
async def test_busy_pole_retains_late_trips_and_restores_upcoming_updates(session, cursor):
    client, response = session
    past = [_street_row(-10 * i) for i in range(25, 0, -1)]
    upcoming = [_street_row(60 * i) for i in range(1, 21)]
    current = [dict(upcoming[0], tripCancelled=True), *upcoming[1:]]
    current[-1]["realTime"] = True
    current[-1]["place"]["departureTimestampReason"] = "PREDICTED"
    current[-1]["place"]["departure"] = current[-1]["place"]["scheduledDeparture"]
    response.json.side_effect = [
        {"stopTimes": past + upcoming[:15], "nextPageCursor": cursor},
        {"stopTimes": current, "nextPageCursor": "after-current"},
    ]
    page = await api.async_board(None, "pl-Warszawa_test")
    lookback, latest = [call.kwargs["params"] for call in client.get.call_args_list]
    assert (lookback["n"], latest["n"]) == ("40", "20")
    assert datetime.fromisoformat(latest["time"]) - datetime.fromisoformat(lookback["time"]) == timedelta(minutes=30)
    assert page.next_cursor == "after-current"
    assert [d.trip_id for d in page.departures] == [row["tripId"] for row in past + upcoming]
    assert page.departures[25].cancelled
    assert page.departures[-1].estimated == page.departures[-1].scheduled


@pytest.mark.parametrize("count", [2, 20])
async def test_no_extra_query_when_the_board_is_complete_or_has_twenty_upcoming(session, count):
    client, response = session
    rows = [_street_row(-120)] + [_street_row(i * 60) for i in range(1, count + 1)]
    response.json.return_value = {"stopTimes": rows, "nextPageCursor": "later" if count == 20 else None}
    page = await api.async_board(None, "pl-Warszawa_test")
    client.get.assert_called_once()
    assert len(page.departures) == count + 1


async def test_excluded_calls_cannot_consume_the_live_window(session):
    client, response = session
    response.json.side_effect = [
        {"stopTimes": [_row("pl-Warszawa_test", pickupDropoffType="NOT_ALLOWED") for _ in range(40)]},
        {"stopTimes": [_street_row(180)]},
    ]
    page = await api.async_board(None, "pl-Warszawa_test")
    assert client.get.call_count == 2
    assert [trip.trip_id for trip in page.departures] == ["180"]


@pytest.mark.parametrize(("error", "reason"), [
    (TimeoutError, "timed out"),
    (aiohttp.ClientConnectionError, "ClientConnectionError"),
    (ValueError, "readable JSON"),
    (RecursionError, "readable JSON"),
])
async def test_transport_distinguishes_failures_without_logging_raw_details(session, error, reason):
    _, response = session
    response.json.side_effect = error("synthetic-private-detail")
    with pytest.raises(api.TransitousError, match=reason) as failure:
        await api.async_board(None, "pole")
    assert "synthetic-private-detail" not in str(failure.value)
    assert failure.value.__suppress_context__


@pytest.mark.parametrize("scheduled", [False, True])
async def test_empty_cursor_ends_an_empty_warsaw_board(session, scheduled):
    client, response = session
    stop = "pl-Warszawa_000001"
    response.json.return_value = {
        "place": {"stopId": stop}, "stopTimes": [], "previousPageCursor": "", "nextPageCursor": "",
    }
    if scheduled:
        start = datetime(2026, 12, 23, 18, tzinfo=UTC)
        page = await api.async_schedule(None, stop, False, start, start + timedelta(hours=2))
    else:
        page = await api.async_board(None, stop)
    assert page == api.BoardPage((), None)
    client.get.assert_called_once()


async def test_last_page_keeps_departures_without_requesting_another_page(session):
    client, response = session
    response.json.return_value = {"stopTimes": [_street_row(180)], "nextPageCursor": ""}
    page = await api.async_board(None, "pl-Warszawa_test")
    assert [trip.trip_id for trip in page.departures] == ["180"]
    assert page.next_cursor is None
    client.get.assert_called_once()


@pytest.mark.parametrize("cursor", [False, 0, [], {}, "  "])
def test_invalid_cursor_is_not_a_valid_end_of_results(cursor):
    payload = {"stopTimes": [_row()], "nextPageCursor": cursor}
    with pytest.raises(api.TransitousError):
        parse_board(payload, "pole")


def test_empty_cursor_does_not_hide_a_broken_departure():
    payload = {"stopTimes": [_row(), _row(tripId="")], "nextPageCursor": ""}
    with pytest.raises(api.TransitousError):
        parse_board(payload, "pole")
