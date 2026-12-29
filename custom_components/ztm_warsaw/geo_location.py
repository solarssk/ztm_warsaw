"""The map: one pin for every stop pole and one for every vehicle of the lines that show theirs.

Each thing on the map has exactly one owner, so nothing is drawn twice however many lines and stops are set up:

* **A stop pole** is one pin whatever number of the user's lines stop there (the lines are in its ``Lines`` attribute and in its
  name, which the map card writes under the pin). Poles belong to the whole integration, not to a line: ``MapLayers`` keeps one
  pin per pole and lets one of the loaded lines host it (the entity is added through that line's platform), and hands it over to
  another line when the host is unloaded.
* **A vehicle** is one pin, with the badge of its line, and belongs to its line (a line is one entry, so a vehicle cannot be drawn
  by two). The line’s map option controls its vehicles independently of distance sensors.

A stop's registry record belongs to its current host entry, without a line-specific device or subentry.
The pins of the vehicles have a unique ID and sit on a device of their line, as Home Assistant's documentation allows for
entities that come and go. A missing GPS position removes only the live state. Two successive GPS snapshots retire missing default registrations,
preserving customizations on pins and their shared device independently. A map card lists them all with ``geo_location_sources: [ztm_warsaw]``. The entity ID of
a vehicle is based on its line and fleet number. The line appears on the badge and device. Only the display name changes with the duty and destination.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from functools import partial
from types import MappingProxyType
from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util, slugify

from .board import Stop
from .const import CONF_GPS_MAP, DOMAIN
from .gps import GPSFeed, gps_feed, position_lifetime
from .coordinator import ZTMStopCoordinator
from .entity import stop_info_of, stop_place
from .entries import SUBENTRY_VEHICLES, runtimes, stop_units, vehicles_id
from .migration import async_stop_location
from .runtime import ZtmConfigEntry
from .utils import get_line_badge, get_line_type, get_stop_badge
from .providers.gps_wire import MAX_AGE_SECONDS
from .providers.vehicles import Vehicle, bearing_deg, distance_m

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0  # nothing is fetched here: the pins show what the coordinators and the feed already hold

LAYERS_KEY = f"{DOMAIN}_map"  # in hass.data: the MapLayers of the instance


def _line_order(line: str) -> tuple[int, int, str]:
    """The order lines are listed in: numbers first (126 before 176), then the others (N64, S3)."""
    return (0, int(line), line) if line.isdigit() else (1, 0, line)


HEADING_WITHIN = timedelta(minutes=40)  # how far from now a departure of the brigade may be to say where its vehicle is heading
MOVED_AT_LEAST = 25  # metres between two positions for a speed and a course to be worked out (a vehicle that stands still reports noise)
MAX_SPEED = 120  # km/h: more is a jump of the position, not a bus


@dataclass(frozen=True)
class Planned:
    """Destination and nearby stop of an exact trip match."""

    direction: str
    stop: str | None
    departure: str | None  # the local time, ISO 8601


def _nearest_departure(coordinator: ZTMStopCoordinator, trip_id: str, now: Any) -> tuple[timedelta, Any] | None:
    """Use the exact service instance even on long journeys.
    """
    best: tuple[timedelta, Any] | None = None
    for reading in coordinator.known():
        key = reading.trip_id
        if reading.dt is None or key != trip_id or reading.kierunek in ("", "unknown"):
            continue
        gap = abs(reading.dt - now)
        if best is None or gap < best[0]:
            best = (gap, reading)
    return best


def planned_of(entry: ZtmConfigEntry, trip_id: str) -> Planned | None:
    """Find the nearest stop on the exact service instance."""
    now = dt_util.utcnow()
    best: tuple[timedelta, Any, ZTMStopCoordinator] | None = None
    for runtime in runtimes(entry).values():
        coordinator: ZTMStopCoordinator = runtime["coordinator"]
        found = _nearest_departure(coordinator, trip_id, now)
        if found is not None and (best is None or found[0] < best[0]):
            best = (found[0], found[1], coordinator)
    if best is None:
        return None
    gap, reading, coordinator = best
    if gap > HEADING_WITHIN:
        # A long trip confirms the headsign, not a reason to disclose a configured stop.
        return Planned(reading.kierunek, None, None)
    name = stop_info_of(coordinator).get("nazwa_zespolu")
    stop = f"{name} {coordinator.stop_nr}" if name else f"{coordinator.stop_id}/{coordinator.stop_nr}"
    return Planned(reading.kierunek, stop, dt_util.as_local(reading.dt).isoformat())


async def _withdraw(pin: "_Pin") -> None:
    """Hide a missing GPS marker without deleting its identity or its settings."""
    if pin.hass is not None and pin.entity_id:
        await pin.async_remove(force_remove=True)


class _Pin(GeolocationEvent):
    """What the pins have in common: a source (what a map card lists), no polling, the distance from home as the state."""

    _attr_should_poll = False
    _attr_source = DOMAIN
    _full_name: str = ""  # what the pin says about itself; the entity ID is made from the shorter name it is added with

    async def async_added_to_hass(self) -> None:
        """Once added (and its ID made from the short name), say the full name."""
        if self._full_name:
            self._attr_name = self._full_name

    def _set_place(self, latitude: float, longitude: float) -> None:
        """Move the pin and work out how far it is from the home of the Home Assistant instance, which is the state. Home Assistant gives
        it in the length unit of the instance (kilometres, or miles for US customary units), and that is what is kept."""
        self._attr_latitude, self._attr_longitude = latitude, longitude
        home = self.hass.config.distance(latitude, longitude) if self.hass is not None else None
        self._attr_distance = round(home, 1) if home is not None else None
        if self.hass is not None:
            self._attr_unit_of_measurement = self.hass.config.units.length_unit  # the state is a distance: say in what

    def _publish(self) -> None:
        """Write the new state, when the pin is on the map already."""
        if self.hass is not None and self.entity_id:
            self.async_write_ha_state()


class PoleMarker(_Pin):
    """The pin of one stop pole: the sign with its number, named after the stop and the lines that stop there."""

    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, stop_id: str, stop_nr: str, unique_id: str) -> None:
        """A pin for a pole; ``update`` gives it a name, a place and its lines."""
        self.hass = hass
        self._stop_id, self._stop_nr = stop_id, stop_nr
        self._attr_unique_id = unique_id
        self._attr_entity_picture = get_stop_badge(stop_nr)
        self._lines: list[str] = []

    def update(self, name: str | None, latitude: float, longitude: float, lines: list[str]) -> None:
        """Take the stop's name, its place and the lines that stop at it (in order), and show them."""
        self._lines = lines
        label = f"{name} {self._stop_nr}" if name else f"{self._stop_id}/{self._stop_nr}"
        if name and self._stop_nr == "00":
            label = name
        self._attr_name = f"{label} ({', '.join(lines)})"
        self._set_place(latitude, longitude)
        self._publish()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The stop and the lines that stop at it."""
        return {"Stop, ID": self._stop_id, "Stop, Number": self._stop_nr, "Lines": ", ".join(self._lines)}


class VehiclePin(_Pin):
    """Let HA supply the line from the device and show just the duty or fleet number within it."""

    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, line: str, vehicle: Vehicle, planned: Planned | None = None, details: dict[str, Any] | None = None) -> None:
        """A pin for a vehicle of ``line`` at the place the GPS feed last reported it, with what the timetable and the City's fleet say about it."""
        self.hass = hass
        self._line = line
        self._speed: int | None = None
        self._course: int | None = None
        self._attr_unique_id = f"vehicle_{line}_{vehicle.number}"
        self._attr_entity_picture = get_line_badge(line)
        self._attr_name = vehicle.number  # HA prefixes the device name when generating the entity ID
        self._vehicle: Vehicle | None = None
        self.move(vehicle, planned, details)

    def move(self, vehicle: Vehicle, planned: Planned | None = None, details: dict[str, Any] | None = None) -> None:
        """Refresh the label from this observation without changing the registered vehicle ID."""
        self._attr_attribution = vehicle.attribution
        before, self._vehicle = self._vehicle, vehicle
        self._planned, self._details = planned, details or {}
        label = f"Brigade {vehicle.brigade}" if vehicle.brigade else f"Vehicle {vehicle.number}"
        self._full_name = f"{label} → {planned.direction}" if planned else label
        if self._details.get("Last known position"):
            self._full_name += f" · ◷ {dt_util.as_local(vehicle.moment):%H:%M:%S}"
            self._speed = self._course = None
        elif before is not None and before.moment != vehicle.moment:
            self._take_motion(before, vehicle)
        if self.entity_id:
            self._attr_name = self._full_name
        self._set_place(vehicle.latitude, vehicle.longitude)
        self._publish()

    def _take_motion(self, before: Vehicle, now: Vehicle) -> None:
        """The speed (km/h) and the course (degrees) between two positions; a vehicle that has hardly moved keeps what it had, and a speed
        no bus reaches (a jump of the position) is not taken."""
        metres = distance_m(before.latitude, before.longitude, now.latitude, now.longitude)
        seconds = (now.moment - before.moment).total_seconds()
        if metres < MOVED_AT_LEAST or seconds <= 0:
            return
        speed = metres / seconds * 3.6
        if speed <= MAX_SPEED:
            self._speed = round(speed)
            self._course = bearing_deg(before.latitude, before.longitude, now.latitude, now.longitude)

    @property
    def device_info(self) -> DeviceInfo:
        """The device of the vehicles of the line, so that they are listed under it on the integration's page."""
        return DeviceInfo(
            identifiers={(DOMAIN, f"vehicles_{self._line}")},
            name=f"Line {self._line}",
            manufacturer="Zarząd Transportu Miejskiego",
            entry_type=DeviceEntryType.SERVICE,
            model=f"Vehicles on the map ({get_line_type(self._line)})",
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose current GPS, motion and confirmed timetable details."""
        vehicle = self._vehicle
        assert vehicle is not None, "a pin always has a position"
        planned = self._planned
        return {
            "Line": self._line,
            **({"Direction": planned.direction} if planned else {}),
            **({"Scheduled at": planned.stop, "Scheduled departure": planned.departure} if planned and planned.stop else {}),
            **({"Brigade": vehicle.brigade} if vehicle.brigade else {}),
            "Vehicle number": vehicle.number,
            **self._details,
            **({"Speed, km/h": self._speed, "Course, degrees": self._course} if self._speed is not None and self._course is not None else {}),
            "Position time": vehicle.moment.isoformat(),
        }


def _pole_id(stop: Stop) -> str:
    """Identify a saved boarding place independently of routes, agencies and provider feed IDs."""
    if stop.wkd:
        return f"pole_wkd_{stop.lat:.5f}_{stop.lon:.5f}"
    if stop.station and not stop.pole[0].isalpha():
        # Rail searches may return different platforms of the same named station.
        return f"pole_rail_{stop.name.casefold()}"
    return f"pole_city_{stop.lat:.5f}_{stop.lon:.5f}_{stop.pole}"


async def _configured_hosts(hass: HomeAssistant, host_id: str) -> dict[str, str]:
    """Find hosts from stored configuration even when no coordinator has loaded."""
    owners: dict[str, str] = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.entry_id == host_id:
            continue
        for unit in stop_units(entry):
            if stop := await async_stop_location(hass, entry, unit, persist=False):
                owners.setdefault(_pole_id(stop), entry.entry_id)
    return owners


async def async_rehome_poles(hass: HomeAssistant, host_id: str, keep: set[str]) -> None:
    """Transfer obsolete pins before HA clears the host, even if a sibling is awaiting setup."""
    registry = er.async_get(hass)
    pending = {
        record.unique_id: record.entity_id
        for record in er.async_entries_for_config_entry(registry, host_id)
        if record.platform == DOMAIN and record.domain == "geo_location"
        and record.unique_id.startswith("pole_") and record.unique_id not in keep
    }
    if not pending:
        return

    owners = await _configured_hosts(hass, host_id)
    # Legacy storage reads may have yielded to another line taking ownership.
    for record in er.async_entries_for_config_entry(registry, host_id):
        if pending.get(record.unique_id) != record.entity_id:
            continue
        if owner := owners.get(record.unique_id):
            registry.async_update_entity(record.entity_id, config_entry_id=owner, config_subentry_id=None)
        else:
            registry.async_remove(record.entity_id)


@dataclass
class _Place:
    """Keep the original stop attributes and the current host separate from registry identity."""

    host: str
    stop_id: str
    number: str
    name: str | None
    lat: float
    lon: float
    lines: set[str]


class MapLayers:
    """The poles on the map of one Home Assistant instance: one pin for each, hosted by one of the loaded lines (see the module)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Nothing is loaded yet."""
        self._hass = hass
        self._entries: dict[str, ZtmConfigEntry] = {}  # the loaded lines, in the order they came
        self._adders: dict[str, AddConfigEntryEntitiesCallback] = {}
        self._unsubs: dict[str, list[CALLBACK_TYPE]] = {}
        self._markers: dict[str, tuple[str, PoleMarker]] = {}  # pole -> (the line entry that hosts it, its pin)

    def add_entry(self, entry: ZtmConfigEntry, adder: AddConfigEntryEntitiesCallback) -> None:
        """A line has loaded: its poles are on the map (if they are not already), and the map follows what its coordinators learn."""
        self._entries[entry.entry_id] = entry
        self._adders[entry.entry_id] = adder
        self._unsubs[entry.entry_id] = [r["coordinator"].async_add_listener(self.refresh) for r in runtimes(entry).values()]
        self.refresh()

    def drop_entry(self, entry_id: str) -> None:
        """A line is unloaded: its pins are taken away (also here, so that none is left on the map whatever the platform did); the poles another line also serves move to that line."""
        for unsub in self._unsubs.pop(entry_id, []):
            unsub()
        self._entries.pop(entry_id, None)
        self._adders.pop(entry_id, None)
        for pole in [p for p, (host, _pin) in self._markers.items() if host == entry_id]:
            _host, pin = self._markers.pop(pole)
            if pin.hass is not None:  # Home Assistant takes it away with the platform; this makes sure, so that no pin is left behind
                self._hass.async_create_task(pin.async_remove())  # when a new one is made for the pole by the refresh below
        self.refresh()

    @callback
    def refresh(self) -> None:
        """Make the pins what the loaded lines say: one for each pole with a place, named for the lines that stop there."""
        wanted = self._boarding_places()
        for pole in self._markers.keys() - wanted.keys():
            _host, pin = self._markers.pop(pole)
            self._hass.async_create_task(_withdraw(pin))
        for pole, place in wanted.items():
            ordered = sorted(place.lines, key=_line_order)
            if pole in self._markers:
                self._markers[pole][1].update(place.name, place.lat, place.lon, ordered)
                continue
            pin = PoleMarker(self._hass, place.stop_id, place.number, pole)
            pin.update(place.name, place.lat, place.lon, ordered)
            self._markers[pole] = (place.host, pin)
            self._adders[place.host]([pin])

    def _boarding_places(self) -> dict[str, _Place]:
        """Group lines by the saved location even when a live provider ID is unavailable."""
        wanted: dict[str, _Place] = {}
        for entry_id, entry in self._entries.items():
            for runtime in runtimes(entry).values():
                coordinator = runtime["coordinator"]
                info = stop_info_of(coordinator)
                place = stop_place(info)
                stop = coordinator.client.stop
                if place is None or stop is None:
                    continue
                name = info.get("nazwa_zespolu")
                item = wanted.setdefault(_pole_id(stop), _Place(
                    entry_id, str(coordinator.stop_id), str(coordinator.stop_nr),
                    name if isinstance(name, str) else None, *place, set(),
                ))
                item.lines.add(str(coordinator.line))
        return wanted


class LineVehicles:
    """The vehicles of one line on the map (a line with ``gps_map`` on): a pin for each, added when it appears, moved when the City
    reports it again, and taken away when it is not reported any more or its position is too old."""

    def __init__(
        self, hass: HomeAssistant, line: str, feed: GPSFeed, adder: AddConfigEntryEntitiesCallback, planned: Callable[[str], Planned | None] | None = None,
        reconcile: Callable[[set[str]], None] | None = None,
    ) -> None:
        """Subscribe to one line and reconcile exact trip matches with the registry."""
        self._hass, self._line, self._feed, self._adder = hass, line, feed, adder
        self._planned = planned or (lambda _trip_id: None)
        self._reconcile = reconcile
        self._registered: set[str] | None = None
        self._previous: tuple[int, set[str], bool] | None = None
        self._pins: dict[str, VehiclePin] = {}
        self._unsub: Callable[[], None] | None = None

    def start(self) -> None:
        """Ask the feed for this line (it polls while any line wants vehicles) and show what it has."""
        self._unsub = self._feed.subscribe(lambda: self._line, self._update)
        self._update()

    def stop(self) -> None:
        """Stop following; Home Assistant takes the pins away with the platform."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        self._pins.clear()
        self._registered = None
        self._previous = None

    def _details_for(self, vehicle: Vehicle) -> dict[str, Any]:
        """Only identify an unambiguous trip so an old board can detect a reassigned pin."""
        details: dict[str, Any] = {}
        if vehicle.trip_id and self._feed.find(self._line, vehicle.trip_id, include_last=True):
            details["Trip ID"] = vehicle.trip_id
        upcoming = [key for key in vehicle.upcoming_trips if self._feed.find(self._line, key, include_last=True)]
        if upcoming:
            details["Upcoming trip IDs"] = upcoming
        if details and vehicle.assignment_time is not None:
            details["Trip match"] = "schedule"
            details["Position lifetime, seconds"] = position_lifetime(vehicle)
        if vehicle.age(dt_util.utcnow()).total_seconds() >= MAX_AGE_SECONDS:
            details["Last known position"] = True
        return details

    @callback
    def _update(self) -> None:
        """Bring the pins in line with the vehicles the feed holds for this line."""
        now = {vehicle.number: vehicle for vehicle in self._feed.vehicles_of(self._line, include_last=True)}
        for number in [n for n in self._pins if n not in now]:
            missing = self._pins.pop(number)
            task = _withdraw(missing)
            self._hass.async_create_task(task)
        fresh = []
        for number, vehicle in now.items():
            details = self._details_for(vehicle)
            if vehicle.trip_id and "Trip ID" not in details:
                # A disputed trip cannot reliably identify either the duty or the direction.
                vehicle = replace(vehicle, brigade="")
                planned = None
            else:
                planned = self._planned(vehicle.trip_id) if vehicle.trip_id else None
            if number in self._pins:
                self._pins[number].move(vehicle, planned, details)
            else:
                pin = self._pins[number] = VehiclePin(self._hass, self._line, vehicle, planned, details)
                fresh.append(pin)
        if fresh:
            self._adder(fresh)
        self._sync_registry()

    def _sync_registry(self) -> None:
        """Retire a default registration only after two distinct full GPS snapshots omit it."""
        if self._reconcile is None:
            return
        backup = self._feed.backup_active(self._line)
        if not self._feed.has_polled(self._line):
            self._previous = None
            return
        stamp, numbers = self._feed.registry_snapshot(self._line)
        previous = self._previous if self._previous and self._previous[2] == backup else None
        if previous and stamp <= previous[0]:
            return
        self._previous = stamp, numbers, backup
        if previous is None:
            return
        keep = {f"vehicle_{self._line}_{number}" for number in previous[1] | numbers | set(self._pins)}
        if keep != self._registered:
            self._reconcile(keep)
            self._registered = keep


def _custom_device(devices: dr.DeviceRegistry, device_id: str) -> bool:
    """A name or area on the shared line device belongs to the device alone."""
    device = devices.async_get(device_id)
    return bool(device and any((device.name_by_user, device.area_id, device.labels, device.disabled_by)))


def _custom_pin(entity: er.RegistryEntry) -> bool:
    """Preserve overrides, ignoring HA's automatic exclusion of map pins from Assist."""
    original = entity.unique_id.replace("vehicle_", "line_", 1).lower()
    line, _, number = original.removeprefix("line_").partition("_")
    prefix = f"geo_location.line_{line}_vehicles_map_"
    generated = {f"geo_location.{original}", f"{prefix}{original}", f"{prefix}{number}"}
    # Older releases sometimes generated the object ID from a brigade and
    # destination. Only recognise a matching automatic name, never a user alias.
    legacy = getattr(entity, "original_name", None)
    if isinstance(legacy, str) and legacy.startswith(f"Line {line.upper()} Brigade "):
        generated.add(f"geo_location.{slugify(legacy)}")
    return any((
        entity.entity_id not in generated, entity.name, entity.icon, entity.area_id,
        entity.labels, any(isinstance(alias, str) for alias in entity.aliases), entity.disabled_by, entity.hidden_by,
        entity.options and entity.options != {"conversation": {"should_expose": False}},
    ))


def _forget_vehicles(hass: HomeAssistant, config_entry: ZtmConfigEntry, keep: set[str]) -> None:
    """Take the registry entries of the vehicle pins of this line out, except those whose unique ID is in ``keep`` (vehicles the feed
    still reports, whose settings the user may have changed), and the devices that are left with nothing on them."""
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, config_entry.entry_id):
        if entity.platform != DOMAIN or entity.domain != "geo_location" or not entity.unique_id.startswith("vehicle_") or entity.unique_id in keep:
            continue
        if config_entry.options.get(CONF_GPS_MAP) and _custom_pin(entity):
            continue
        registry.async_remove(entity.entity_id)
        device_id = entity.device_id
        if device_id and not er.async_entries_for_device(registry, device_id) and not _custom_device(devices, device_id):
            devices.async_remove_device(device_id)


def _move_device(devices: dr.DeviceRegistry, device: dr.DeviceEntry, entry_id: str, sid: str) -> None:
    """Move in place. Older Core stores multiple memberships and needs two operations."""
    if hasattr(device, "config_subentry_id"):
        if device.config_subentry_id != sid:
            devices.async_update_device(device.id, new_config_subentry_id=sid)
        return
    # Attach first: removing the only membership would delete the device.
    devices.async_update_device(device.id, add_config_entry_id=entry_id, add_config_subentry_id=sid)
    devices.async_update_device(device.id, remove_config_entry_id=entry_id, remove_config_subentry_id=None)


def _fleet_group(hass: HomeAssistant, entry: ZtmConfigEntry, line: str) -> str:
    """Reparent existing vehicle registrations before the first new GPS fix."""
    sid = vehicles_id(entry)
    if sid is None:
        group = ConfigSubentry(subentry_type=SUBENTRY_VEHICLES, title="Vehicles", unique_id=SUBENTRY_VEHICLES, data=MappingProxyType({}))
        hass.config_entries.async_add_subentry(entry, group)
        sid = group.subentry_id
    # Core immediately removes pins whose subentry differs when the device moves.
    registry = er.async_get(hass)
    for pin in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (pin.platform == DOMAIN and pin.domain == "geo_location" and pin.unique_id.startswith(f"vehicle_{line}_")
                and pin.config_subentry_id != sid):
            registry.async_update_entity(pin.entity_id, config_entry_id=entry.entry_id, config_subentry_id=sid)
    devices = dr.async_get(hass)
    # Different config entries can share a device identifier.
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if (DOMAIN, f"vehicles_{line}") in device.identifiers:
            _move_device(devices, device, entry.entry_id, sid)
            break
    return sid


async def async_setup_entry(hass: HomeAssistant, config_entry: ZtmConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    """Show stops and optionally the live vehicle layer."""
    layers: MapLayers = hass.data.setdefault(LAYERS_KEY, MapLayers(hass))
    configured = {_pole_id(stop) for rt in runtimes(config_entry).values() if (stop := rt["client"].stop) is not None}
    await async_rehome_poles(hass, config_entry.entry_id, configured)
    layers.add_entry(config_entry, async_add_entities)
    config_entry.async_on_unload(lambda: layers.drop_entry(config_entry.entry_id))
    if not config_entry.options.get(CONF_GPS_MAP) or not runtimes(config_entry):
        _forget_vehicles(hass, config_entry, set())
        if (sid := vehicles_id(config_entry)) and not config_entry.options.get(CONF_GPS_MAP):
            hass.config_entries.async_remove_subentry(config_entry, sid)
        return
    line = next(iter(runtimes(config_entry).values()))["coordinator"].line
    feed = gps_feed(hass)
    add_pins = partial(async_add_entities, config_subentry_id=_fleet_group(hass, config_entry, line))
    pins = LineVehicles(
        hass, line, feed, add_pins, lambda trip_id: planned_of(config_entry, trip_id),
        lambda keep: _forget_vehicles(hass, config_entry, keep),
    )
    pins.start()
    config_entry.async_on_unload(pins.stop)
