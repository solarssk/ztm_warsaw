"""One opt-in GPS stream per Home Assistant instance, independent of the timetable."""

from __future__ import annotations

import logging
from copy import replace
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
from typing import Any

import aiohttp
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.util import dt as dt_util

from .board import BOARDS_KEY, Boards
from .client import transport
from .providers.transport import FeedError as FeedError
from .const import DOMAIN
from .entries import runtimes
from .providers.gps_backup import COMBINED_LIMIT, DUTIES, DUTY_LIMIT, POSITIONS, parse_backup
from .providers.gps_schedule import Schedule, parse_primary
from .gps_notice import CityNotice
from .providers.gps_wire import MAX_AGE_SECONDS, MAX_BYTES, InvalidFeed, Snapshot, StaleFeed
from .providers.vehicles import POLL_EVERY, WANTED_WITHIN, Vehicle, Wanted

_LOGGER = logging.getLogger(__name__)
URL = "https://mkuran.pl/gtfs/warsaw/vehicles.pb"
KEY = f"{DOMAIN}_gps"


class ExpiredSnapshot(FeedError):
    """A responding server can resume current positions on its next update."""


async def _download(hass: HomeAssistant, url: str = URL, limit: int = MAX_BYTES) -> bytes:
    """Use HA's TLS session and a fixed URL with no credentials, redirects or compression."""
    client = await transport(hass)
    return await client.download(url, limit)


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
class _DutyReports:
    """An assignment outage must neither stop map polling nor bypass Retry-After."""

    retry_at: float = 0.0
    error: str | None = None

    async def read(self, hass: HomeAssistant) -> bytes | None:
        """Never reuse an earlier assignment after an unsuccessful download."""
        if monotonic() < self.retry_at:
            return None
        self.error = None
        try:
            return await _download(hass, DUTIES, DUTY_LIMIT)
        except FeedError as err:
            self.error = str(err)
            self.retry_at = monotonic() + err.delay
        except TimeoutError:
            self.error = "timeout"
        except aiohttp.ClientError:
            self.error = "connection error"
        return None


async def fetch(
    hass: HomeAssistant, lines: set[str], *, backup: bool = False, assignments: _DutyReports | None = None,
) -> Snapshot:
    """Classify failures for logs and keep protobuf work off the event loop."""
    try:
        if backup:
            positions = await _download(hass, POSITIONS, COMBINED_LIMIT)
            source = assignments or _DutyReports()
            previous_error = source.error
            duties = await source.read(hass)
            boards: Boards | None = hass.data.get(BOARDS_KEY)
            boardings = boards.night_boardings(lines) if boards else set()
            snapshot = await hass.async_add_executor_job(
                parse_backup, positions, duties, lines, dt_util.utcnow().timestamp(), _schedule(hass, lines), boardings,
            )
            if snapshot.assignment_error:
                source.error = snapshot.assignment_error
            if source.error and not previous_error:
                _LOGGER.warning(
                    "Zbiorkom vehicle assignments unavailable (%s). Positions can still appear on the map, "
                    "but vehicles may be missing from individual departures", source.error,
                )
        else:
            data = await _download(hass)
            snapshot = await hass.async_add_executor_job(
                parse_primary, data, lines, dt_util.utcnow().timestamp(), _schedule(hass, lines),
            )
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
        vehicle = replace(vehicle, trip_id=None, assignment_time=None, upcoming_trips=())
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
        self._assignments = _DutyReports()
        self.city_notice = CityNotice()
        self._gaps: dict[str, int] = {}
        self._returning: dict[str, int] = {}
        self._local: dict[str, Snapshot] = {}
        self._recovery: int | None = None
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
            for history in (self._gaps, self._returning, self._local):
                for route in history.keys() - active:
                    del history[route]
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
                self._backup_failure(err)
            else:
                self._failure(err)
            return
        pending.intersection_update(self._active_lines())
        if backup:
            self._gaps.clear()
            self._returning.clear()
            self._local.clear()
        elif pending:
            if self._wait_for_recovery(snapshot, pending):
                return
            snapshot = await self._fill_lines(snapshot, pending)
        if pending:
            self._accept(snapshot, pending, backup=backup)

    def _backup_failure(self, err: FeedError) -> None:
        """Warn once per backup outage and respect the provider's retry delay on every failure."""
        delay = max(60, err.delay)
        if self._backup_error is None:
            _LOGGER.warning(
                "Backup GPS from zbiorkom.live also failed (%s). Neither source returned new positions. "
                "Next backup attempt in at least %.0f s. Timetables continue",
                err, delay,
            )
        self._backup_error = str(err)
        self._backup_next = monotonic() + delay

    def _wait_for_recovery(self, snapshot: Snapshot, lines: set[str]) -> bool:
        """Keep a working backup through one isolated primary success."""
        if self._backup and not self._backup_error and any(self._fresh(line) for line in lines):
            if self._recovery is None or snapshot.timestamp <= self._recovery:
                self._recovery = snapshot.timestamp
                return True
        self._recovery = None
        return False

    def _expected(self, candidates: set[str]) -> set[str]:
        """Do not poll a second provider for lines outside their service hours."""
        now = dt_util.utcnow()
        return {
            route.line.upper()
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            for unit in runtimes(entry).values()
            if (route := unit["coordinator"]).line.upper() in candidates and route.is_usable(now)
            and any(d.dt and abs(d.dt - now) <= WANTED_WITHIN for d in route.known())
        }

    def _missing(self, primary: Snapshot, lines: set[str]) -> set[str]:
        """Require distinct snapshots for a local gap and for a stable return."""
        present = {v.line for v in primary.positions}
        missing = self._expected(lines - present) if lines - present else set()
        targets = {line for line in missing if self._gaps.get(line, primary.timestamp) < primary.timestamp}
        self._gaps = {line: self._gaps.get(line, primary.timestamp) for line in missing}
        recovering = present.intersection(self._local)
        self._returning = {line: primary.timestamp for line in recovering
                           if self._returning.get(line, primary.timestamp) >= primary.timestamp}
        return targets | set(self._returning) | missing.intersection(self._local)

    async def _fill_lines(self, primary: Snapshot, lines: set[str]) -> Snapshot:
        """Supplement only missing lines, without downgrading a healthy primary feed."""
        targets = self._missing(primary, lines)
        if targets and monotonic() >= self._backup_next:
            await self._probe(targets)
        lines.intersection_update(self._active_lines())
        now = dt_util.utcnow().timestamp()
        self._local = {line: page for line, page in self._local.items()
                       if line in targets and line in lines and 0 <= now - page.timestamp < MAX_AGE_SECONDS}
        main = tuple(v for v in primary.positions if v.line not in self._local)
        used = {v.number for v in main}
        extra = tuple(v for line, page in self._local.items() for v in page.positions
                      if v.line == line and v.number not in used)
        return replace(primary, positions=main + extra)

    async def _probe(self, targets: set[str]) -> None:
        """Share one backup request and respect backoff even during partial outages."""
        now = monotonic()
        try:
            page = await fetch(self.hass, targets, backup=True, assignments=self._assignments)
        except FeedError as err:
            self._backup_next = now + max(60, err.delay)
            _LOGGER.debug("Zbiorkom could not fill GPS gaps (%s). Keeping mkuran.pl positions and retrying in at least %.0f s", err, max(60, err.delay))
            return
        found = targets.intersection(v.line for v in page.positions)
        self._backup_next = now + (POLL_EVERY.total_seconds() - 0.5 if found else 60)
        self._local = dict.fromkeys(found, page)

    def _failure(self, err: FeedError) -> None:
        """Log one outage, not a warning per line or poll. Never log locations or credentials."""
        self._recovery = None
        self._failures += 1
        self._reason = str(err)
        ceiling = 60 if isinstance(err, ExpiredSnapshot) else 600
        delay = max(err.delay, min(ceiling, 30 * 2 ** min(self._failures - 1, 5)))
        self._next = max(self._next, monotonic() + delay)
        if self._failures == 1:
            _LOGGER.warning("mkuran.pl GPS unavailable (%s). Trying zbiorkom.live for positions. Retrying mkuran.pl in at least %.0f s. Timetables continue", self._reason, delay)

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
        self._polled = lines.intersection(snapshot.verified_lines) if backup else lines
        self._members = {(v.line, v.number) for v in self._positions}
        self._members.update((line, number) for line, number in snapshot.reported_members if line in lines)
        _LOGGER.debug("GPS received %d positions, %d usable, %d on requested lines",
                      self._received, self._usable, len(self._positions))

    def backup_active(self, line: str) -> bool:
        """Separate primary and backup inventories across provider switches."""
        return self._backup or line.upper() in self._local

    def has_polled(self, line: str) -> bool:
        """Only reconcile old map registrations after a successful snapshot."""
        return (
            line.upper() not in self._local and not self.failed and self._last is not None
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
        matches = [v for v in vehicles if trip_id and (v.trip_id == trip_id or trip_id in v.upcoming_trips)]
        if len(matches) != 1:
            return None
        match = matches[0]
        return match if sum(v.number == match.number for v in vehicles) == 1 else None

    def diagnostics(self, line: str) -> dict[str, Any]:
        """Return aggregate health only. No raw trips, vehicle positions or network payloads."""
        local = self._local.get(line.upper())
        return {
            "provider": "zbiorkom.live" if self.backup_active(line) else "mkuran.pl",
            "last_feed_timestamp": local.timestamp if local else self._last,
            "city_notice": self.city_notice.status, "city_checked_at": self.city_notice.checked_at,
            "backup_error": self._backup_error, "primary_error": self._reason,
            "assignment_error": self._assignments.error if self._reason else None,
            "matched_on_line": sum(
                any(self.find(line, key) for key in (v.trip_id, *v.upcoming_trips) if key)
                for v in self.vehicles_of(line)
            ),
            "received": local.received if local else self._received, "usable": local.usable if local else self._usable,
            "fresh_on_line": len(self.vehicles_of(line)), "consecutive_failures": self._failures,
            "last_error": self._reason, "retry_in_seconds": max(0, round(self._next - monotonic())) if self._reason else 0,
        }


def gps_feed(hass: HomeAssistant) -> GPSFeed:
    """Reuse the feed on options reload so provider backoff survives configuration changes."""
    if KEY not in hass.data:
        hass.data[KEY] = GPSFeed(hass)
    feed: GPSFeed = hass.data[KEY]
    return feed
