"""One opt-in GPS stream per Home Assistant instance, independent of the timetable."""

from __future__ import annotations

import asyncio
import logging
from copy import replace
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
from typing import Any

import aiohttp
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.util import dt as dt_util

from .board import _retry_seconds
from .client import user_agent
from .const import DOMAIN
from .entries import runtimes
from .gps_backup import POSITIONS, UPDATES, UPDATE_LIMIT, Schedule, parse_backup
from .gps_notice import CityNotice
from .gps_wire import MAX_AGE_SECONDS, MAX_BYTES, InvalidFeed, Snapshot, StaleFeed, parse
from .vehicles import POLL_EVERY, Vehicle, Wanted

_LOGGER = logging.getLogger(__name__)
URL = "https://mkuran.pl/gtfs/warsaw/vehicles.pb"
KEY = f"{DOMAIN}_gps"


class FeedError(Exception):
    """Expose a short, controlled reason and an optional server-requested pause."""

    def __init__(self, reason: str, delay: float = 0) -> None:
        """Never retain the response body, headers, URL or native exception text."""
        super().__init__(reason)
        self.delay = delay


class ExpiredSnapshot(FeedError):
    """A responding server can resume current positions on its next update."""


async def _download(hass: HomeAssistant, url: str = URL, limit: int = MAX_BYTES) -> bytes:
    """Use HA's TLS session and a fixed URL with no credentials, redirects or compression."""
    headers = {"User-Agent": await user_agent(hass), "Accept-Encoding": "identity", "Cache-Control": "no-cache"}
    session = async_get_clientsession(hass)
    async with asyncio.timeout(12), session.get(
        url, headers=headers, allow_redirects=False, auto_decompress=False,
    ) as response:
        if response.status != 200:
            delay = _retry_seconds(response.headers.get("Retry-After")) if response.status in (429, 503) else 0
            raise FeedError(f"HTTP {response.status}", delay)
        if response.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise FeedError("unexpected encoding")
        body = bytearray()
        async for part in response.content.iter_chunked(32768):
            if len(body) + len(part) > limit:
                raise FeedError("response too large")
            body.extend(part)
        return bytes(body)


def _schedule(hass: HomeAssistant, lines: set[str]) -> Schedule:
    """Copy only active lines from already loaded timetables before entering the executor."""
    now = dt_util.utcnow()
    return {
        (reading.trip_id, reading.kierunek)
        for entry in hass.config_entries.async_entries(DOMAIN)
        for unit in runtimes(entry).values()
        if (coordinator := unit["coordinator"]).line.upper() in lines and coordinator.is_usable(now)
        for reading in coordinator.known()
        if reading.trip_id and reading.kierunek not in ("", "unknown")
    }


@dataclass
class _TripUpdates:
    """An assignment outage must neither stop map polling nor bypass Retry-After."""

    retry_at: float = 0.0
    error: str | None = None

    async def read(self, hass: HomeAssistant) -> bytes | None:
        """Never reuse an earlier assignment after an unsuccessful download."""
        if monotonic() < self.retry_at:
            return None
        self.error = None
        try:
            return await _download(hass, UPDATES, UPDATE_LIMIT)
        except FeedError as err:
            self.error = str(err)
            self.retry_at = monotonic() + err.delay
        except TimeoutError:
            self.error = "timeout"
        except aiohttp.ClientError:
            self.error = "connection error"
        return None


async def fetch(
    hass: HomeAssistant, lines: set[str], *, backup: bool = False, assignments: _TripUpdates | None = None,
) -> Snapshot:
    """Classify failures for logs and keep protobuf work off the event loop."""
    try:
        if backup:
            positions = await _download(hass, POSITIONS)
            source = assignments or _TripUpdates()
            updates = await source.read(hass)
            snapshot = await hass.async_add_executor_job(
                parse_backup, positions, updates, lines, dt_util.utcnow().timestamp(), _schedule(hass, lines),
            )
            if snapshot.assignment_error:
                source.error = snapshot.assignment_error
        else:
            data = await _download(hass)
            snapshot = await hass.async_add_executor_job(parse, data, lines, dt_util.utcnow().timestamp())
        # A header alone is legal GTFS-RT. A citywide blackout is not a fleet
        # inventory and must never retire registered vehicles on every line.
        if not snapshot.received:
            raise ExpiredSnapshot("no vehicle positions across Warsaw")
        return snapshot
    except TimeoutError:
        raise FeedError("timeout") from None
    except aiohttp.ClientError:
        raise FeedError("connection error") from None
    except StaleFeed as err:
        raise ExpiredSnapshot(str(err)) from None
    except InvalidFeed:
        raise FeedError("invalid snapshot") from None


def _age(vehicle: Vehicle, now: datetime) -> float:
    """Wake at the first expiry of an observation or its assignment evidence."""
    return max(vehicle.age(now).total_seconds(), now.timestamp() - (vehicle.assignment_time or now.timestamp()))


def _current(vehicle: Vehicle, now: datetime) -> Vehicle:
    """An older assignment may expire before its position. Preserve just the line pin."""
    if vehicle.assignment_time is not None and now.timestamp() - vehicle.assignment_time >= MAX_AGE_SECONDS:
        vehicle = replace(vehicle, trip_id=None, assignment_time=None)
    return vehicle


class GPSFeed:
    """Share one timer, one in-flight request and one failure backoff across all lines."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Start idle. No subscriber means no timer and no positions retained."""
        self.hass = hass
        self._wants: dict[Wanted, CALLBACK_TYPE] = {}
        self._unsub: CALLBACK_TYPE | None = None
        self._expiry: CALLBACK_TYPE | None = None
        self._pending_lines: set[str] | None = None
        self._next = 0.0
        self._backup_next = 0.0
        self._assignments = _TripUpdates()
        self.city_notice = CityNotice()
        self._backup = False
        self._backup_error: str | None = None
        self._polled: set[str] = set()
        self._members: set[tuple[str, str]] = set()
        self._positions: tuple[Vehicle, ...] = ()
        self._failures = 0
        self._reason: str | None = None
        self._last: int | None = None
        self._received = self._usable = 0

    @property
    def failed(self) -> bool:
        """Distinguish provider failure from a valid snapshot without this trip."""
        return self._reason is not None and (not self._backup or self._backup_error is not None)

    def outage(self, line: str) -> bool:
        """Show provider errors only while this line requests positions and none remain fresh."""
        return self.failed and line.upper() in self._active_lines() and not self._fresh(line)

    @callback
    def subscribe(self, wanted: Wanted, changed: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Start the shared timer once, even when several platforms load together."""
        self._wants[wanted] = changed
        if self._unsub is None:
            self._unsub = async_track_time_interval(self.hass, self.poll, POLL_EVERY)
        if wanted() and self._pending_lines is None and monotonic() >= self._next:
            self.hass.async_create_task(self.poll())

        @callback
        def unsubscribe() -> None:
            """Drop cached positions and both timers when the last consumer unloads."""
            self._wants.pop(wanted, None)
            active = self._active_lines()
            self._polled.intersection_update(active)
            self._members = {pair for pair in self._members if pair[0] in active}
            if self._pending_lines is not None:
                self._pending_lines.intersection_update(active)
            self._positions = tuple(v for v in self._positions if v.line in active)
            if not self._wants and self._unsub:
                self._unsub()
                self._unsub = None
                self._cancel_expiry()

        return unsubscribe

    def _active_lines(self) -> set[str]:
        """Include a line while at least one map or distance sensor needs it."""
        return {line.upper() for wanted in self._wants if (line := wanted())}

    def _cancel_expiry(self) -> None:
        """A newer snapshot supersedes the wake-up for the old positions."""
        if self._expiry:
            self._expiry()
            self._expiry = None

    @callback
    def _publish(self, _now: datetime | None = None) -> None:
        """Expire markers even between polls, including while the provider asks us to wait."""
        self._cancel_expiry()
        now = dt_util.utcnow()
        self._positions = tuple(
            _current(v, now) for v in self._positions if 0 <= v.age(now).total_seconds() < MAX_AGE_SECONDS
        )
        if self._positions:
            remaining = MAX_AGE_SECONDS - max(_age(v, now) for v in self._positions)
            self._expiry = async_call_later(self.hass, remaining, self._publish)
        for changed in tuple(self._wants.values()):
            changed()

    async def poll(self, _now: datetime | None = None) -> None:
        """Ask only for active consumers. A failure never changes the scheduled coordinator."""
        if self._pending_lines is not None:
            return
        lines = self._active_lines()
        if not lines or (monotonic() < self._next and (not self._reason or monotonic() < self._backup_next)):
            self._publish()
            return
        # The executor reads the original set. Unsubscribe invalidates only this copy,
        # even if the same line comes back before the request finishes.
        pending = self._pending_lines = lines.copy()
        try:
            if monotonic() >= self._next:
                await self._request(lines, pending, backup=False)
            if self._reason and pending and monotonic() >= self._backup_next:
                await self._request(lines, pending, backup=True)
            if pending and self._reason and self._backup_error:
                await self.city_notice.check(self.hass)
        finally:
            self._pending_lines = None
        self._publish()

    async def _request(self, lines: set[str], pending: set[str], *, backup: bool) -> None:
        """Keep provider retry deadlines separate and replace the entire fleet in one step."""
        due = monotonic() + POLL_EVERY.total_seconds() - 0.5
        if backup:
            self._backup_next = due
        else:
            self._next = due
        try:
            if backup:
                snapshot = await fetch(self.hass, lines, backup=True, assignments=self._assignments)
            else:
                snapshot = await fetch(self.hass, lines)
        except FeedError as err:
            if backup:
                self._backup_error = str(err)
                self._backup_next = monotonic() + max(60, err.delay)
            else:
                self._failure(err)
            return
        pending.intersection_update(self._active_lines())
        if pending:
            self._accept(snapshot, pending, backup=backup)

    def _failure(self, err: FeedError) -> None:
        """Log one outage, not a warning per line or poll. Never log locations or credentials."""
        self._failures += 1
        self._reason = str(err)
        ceiling = 60 if isinstance(err, ExpiredSnapshot) else 600
        delay = max(err.delay, min(ceiling, 30 * 2 ** min(self._failures - 1, 5)))
        self._next = max(self._next, monotonic() + delay)
        if self._failures == 1:
            _LOGGER.warning("mkuran.pl GPS unavailable (%s). Retrying in at least %.0f s. Timetables continue", self._reason, delay)

    def _accept(self, snapshot: Snapshot, lines: set[str], *, backup: bool = False) -> None:
        """Record counts and the last provider timestamp for native HA diagnostics."""
        if backup and not self._backup:
            _LOGGER.info("Using zbiorkom.live for vehicle positions during the mkuran.pl outage")
        if not backup:
            if self._reason:
                _LOGGER.info("mkuran.pl GPS recovered after %d failed requests", self._failures)
            self._reason = None
            self._failures = 0
        self._backup = backup
        self._backup_error = None
        self.city_notice.clear()
        self._last = snapshot.timestamp
        self._received, self._usable = snapshot.received, snapshot.usable
        self._positions = tuple(v for v in snapshot.positions if v.line in lines)
        self._polled = lines
        self._members = {(v.line, v.number) for v in self._positions}
        _LOGGER.debug("GPS received %d positions, %d usable, %d on requested lines",
                      self._received, self._usable, len(self._positions))

    def has_polled(self, line: str) -> bool:
        """Only reconcile old map registrations after a successful snapshot."""
        return (
            not self._backup and not self.failed and self._last is not None
            and 0 <= dt_util.utcnow().timestamp() - self._last < MAX_AGE_SECONDS
            and line.upper() in self._polled
        )

    def registry_snapshot(self, line: str) -> tuple[int, set[str]]:
        """Keep snapshot membership independent of pin expiry and ambiguous live matches."""
        return self._last or 0, {number for route, number in self._members if route == line.upper()}

    def _fresh(self, line: str) -> list[Vehicle]:
        """Apply the line and age checks before testing either identifier for uniqueness."""
        now = dt_util.utcnow()
        target = line.upper()
        return [_current(v, now) for v in self._positions if v.line == target and 0 <= v.age(now).total_seconds() < MAX_AGE_SECONDS]

    def vehicles_of(self, line: str) -> list[Vehicle]:
        """Exclude duplicate vehicle numbers, stale positions and other lines."""
        unique: dict[str, Vehicle | None] = {}
        for vehicle in self._fresh(line):
            unique[vehicle.number] = None if vehicle.number in unique else vehicle
        return [v for v in unique.values() if v is not None]

    def find(self, line: str, trip_id: object) -> Vehicle | None:
        """Require one vehicle on the exact service instance. Never infer one by proximity."""
        vehicles = self._fresh(line)
        matches = [v for v in vehicles if v.trip_id and v.trip_id == trip_id]
        if len(matches) != 1:
            return None
        match = matches[0]
        return match if sum(v.number == match.number for v in vehicles) == 1 else None

    def diagnostics(self, line: str) -> dict[str, Any]:
        """Return aggregate health only. No raw trips, vehicle positions or network payloads."""
        return {
            "provider": "zbiorkom.live" if self._backup else "mkuran.pl", "last_feed_timestamp": self._last,
            "city_notice": self.city_notice.status, "city_checked_at": self.city_notice.checked_at,
            "backup_error": self._backup_error, "primary_error": self._reason,
            "assignment_error": self._assignments.error if self._reason else None,
            "matched_on_line": sum(bool(v.trip_id and self.find(line, v.trip_id)) for v in self.vehicles_of(line)),
            "received": self._received, "usable": self._usable,
            "fresh_on_line": len(self.vehicles_of(line)), "consecutive_failures": self._failures,
            "last_error": self._reason, "retry_in_seconds": max(0, round(self._next - monotonic())) if self._reason else 0,
        }


def gps_feed(hass: HomeAssistant) -> GPSFeed:
    """Reuse the feed on options reload so provider backoff survives configuration changes."""
    if KEY not in hass.data:
        hass.data[KEY] = GPSFeed(hass)
    feed: GPSFeed = hass.data[KEY]
    return feed
