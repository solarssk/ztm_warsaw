"""Serve the bundled Lovelace card and read a single authorised entity's live board."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import async_response, websocket_command
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, entity_registry as er

from .board import Boards, Stop, shared_boards
from .const import DOMAIN
from .entries import runtimes
from .gps import GPSFeed, KEY as GPS_KEY
from .timetable import TransitousSource, line_departures
from .transitous import Departure, TransitousError

_LOGGER = logging.getLogger(__name__)


# Core 2026.1 defines this in http. The CI version re-exports it there
# but exposes its type to strict mypy only in http.server.
if TYPE_CHECKING:
    from homeassistant.components.http.server import StaticPathConfig
else:
    from homeassistant.components.http import StaticPathConfig

_URL = "/ztm_warsaw/ztm-warsaw-card.js"
_CACHE = f"{DOMAIN}_boards"


async def async_register_card(hass: HomeAssistant, _component: str) -> None:
    """Register once when HA has a frontend, including when it loads after this integration."""
    from homeassistant.components.frontend import add_extra_js_url

    if hass.data.get(f"{DOMAIN}_card_registered"):
        return
    path = Path(__file__).parent / "frontend" / "ztm-warsaw-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(_URL, str(path), False)])
    shared_boards(hass)
    websocket_api.async_register_command(hass, websocket_board)
    revision = sha256(await hass.async_add_executor_job(path.read_bytes)).hexdigest()[:16]
    add_extra_js_url(hass, f"{_URL}?v={revision}")
    hass.data[f"{DOMAIN}_card_registered"] = True


def _boarding_place(hass: HomeAssistant, entry: er.RegistryEntry, attrs: Mapping[str, Any]) -> tuple[Stop, str]:
    """Use the verified mapping even when a migrated sensor retains its original pole number."""
    config = hass.config_entries.async_get_entry(entry.config_entry_id) if entry.config_entry_id else None
    runtime = runtimes(config).get(entry.config_subentry_id) if config else None
    if runtime and isinstance(source := runtime["client"], TransitousSource):
        if source.stop is None:
            raise TransitousError("Boarding place unavailable")
        return source.stop, source.operator
    return Stop.from_sensor(attrs), ""


def _pin(hass: HomeAssistant, connection: ActiveConnection, departure: Departure) -> dict[str, Any]:
    """Link only a uniquely matched, readable map entity. Never start GPS for a board."""
    feed: GPSFeed | None = hass.data.get(GPS_KEY)
    if not feed or departure.cancelled or departure.detail_cancelled:
        return {}
    vehicle = feed.find(departure.line, departure.trip_id, include_last=True)
    if not vehicle:
        if not feed.outage(departure.line):
            return {}
        return {"gps_unavailable": True, "city_maintenance": feed.city_notice.status == "maintenance"}
    unique = f"vehicle_{departure.line}_{vehicle.number}"
    pin = er.async_get(hass).async_get_entity_id("geo_location", DOMAIN, unique)
    if not pin or not connection.user.permissions.check_entity(pin, POLICY_READ):
        return {}
    state = hass.states.get(pin)
    if not state:
        return {}
    attrs = state.attributes
    upcoming = attrs.get("Upcoming trip IDs")
    if attrs.get("Trip ID") != departure.trip_id and not (isinstance(upcoming, (list, tuple)) and departure.trip_id in upcoming):
        return {}
    result: dict[str, Any] = {"gps": {"entity": pin, "trip": departure.trip_id}}
    if vehicle.wheelchair and vehicle.assignment_time is None:
        result["wheelchair"] = vehicle.wheelchair == 2
    return result


@websocket_command({"type": "ztm_warsaw/board", "entity_id": cv.entity_id})
@async_response
async def websocket_board(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Never accept user-supplied coordinates or return another line's departures."""
    entity = msg.get("entity_id")
    if not entity:
        connection.send_error(msg["id"], "invalid_format", "Missing entity_id")
        return
    entry = er.async_get(hass).async_get(entity)
    if not (
        connection.user.permissions.check_entity(entity, POLICY_READ)
        and entry
        and entry.domain == "sensor"
        and entry.platform == DOMAIN
    ):
        connection.send_error(msg["id"], "unauthorized", "Access denied")
        return
    state = hass.states.get(entity)
    if state is None or state.state == "unavailable":
        connection.send_error(msg["id"], "unavailable", "Sensor unavailable")
        return
    attrs = state.attributes
    try:
        stop, operator = _boarding_place(hass, entry, attrs)
        boards: Boards = hass.data[_CACHE]
        page, age = await boards.get(hass, stop)
        departures = line_departures(page, str(attrs["Line, Number"]), operator)
    except TransitousError as err:
        _LOGGER.debug("Could not load live departures for %s (%s). The scheduled timetable is updated separately", entity, err)
        connection.send_error(msg["id"], "unavailable", "Board unavailable")
        return
    rows = [
        {
            "trip": d.trip_id,
            "scheduled": d.scheduled.isoformat(),
            "estimated": d.estimated.isoformat() if d.estimated else None,
            "headsign": d.headsign,
            "cancelled": d.cancelled,
            **({"zbiorkom": {
                "estimated": d.detail_estimated.isoformat() if d.detail_estimated else None,
                "cancelled": d.detail_cancelled,
            }} if d.from_zbiorkom else {}),
            **({"wheelchair": True} if d.wheelchair_confirmed else {}),
            **_pin(hass, connection, d),
        }
        for d in departures
    ]
    result = {"rows": rows, "age": age}
    if boards.diagnostics(stop).get("zbiorkom") in ("cooldown", "timeout", "unavailable", "rate_limited"):
        result["forecast_unavailable"] = True
    connection.send_result(msg["id"], result)
