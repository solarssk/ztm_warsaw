"""One opt-in GPS stream per Home Assistant instance, independent of the timetable."""

from __future__ import annotations

import asyncio
import logging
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


async def _download(hass: HomeAssistant) -> bytes:
    """Use HA's TLS session and a fixed URL with no credentials, redirects or compression."""
    headers = {"User-Agent": await user_agent(hass), "Accept-Encoding": "identity", "Cache-Control": "no-cache"}
    session = async_get_clientsession(hass)
    async with asyncio.timeout(12), session.get(
        URL, headers=headers, allow_redirects=False, auto_decompress=False,
    ) as response:
        if response.status != 200:
            delay = _retry_seconds(response.headers.get("Retry-After")) if response.status in (429, 503) else 0
            raise FeedError(f"HTTP {response.status}", delay)
        if response.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise FeedError("unexpected encoding")
        body = bytearray()
        async for part in response.content.iter_chunked(32768):
            if len(body) + len(part) > MAX_BYTES:
                raise FeedError("response too large")
            body.extend(part)
        return bytes(body)


async def fetch(hass: HomeAssistant, lines: set[str]) -> Snapshot:
    """Classify failures for logs and keep protobuf work off the event loop."""
    try:
        data = await _download(hass)
        return await hass.async_add_executor_job(parse, data, lines, dt_util.utcnow().timestamp())
    except TimeoutError:
        raise FeedError("timeout") from None
    except aiohttp.ClientError:
        raise FeedError("connection error") from None
    except StaleFeed as err:
        raise ExpiredSnapshot(str(err)) from None
    except InvalidFeed:
        raise FeedError("invalid snapshot") from None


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
        return self._reason is not None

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
        self._positions = tuple(v for v in self._positions if 0 <= v.age(now).total_seconds() < MAX_AGE_SECONDS)
        if self._positions:
            remaining = MAX_AGE_SECONDS - max(v.age(now).total_seconds() for v in self._positions)
            self._expiry = async_call_later(self.hass, remaining, self._publish)
        for changed in tuple(self._wants.values()):
            changed()

    async def poll(self, _now: datetime | None = None) -> None:
        """Ask only for active consumers. A failure never changes the scheduled coordinator."""
        if self._pending_lines is not None:
            return
        lines = self._active_lines()
        if not lines or monotonic() < self._next:
            self._publish()
            return
        # The executor reads the original set. Unsubscribe invalidates only this copy,
        # even if the same line comes back before the request finishes.
        pending = self._pending_lines = lines.copy()
        self._next = monotonic() + POLL_EVERY.total_seconds() - 0.5
        try:
            snapshot = await fetch(self.hass, lines)
        except FeedError as err:
            self._failure(err)
        else:
            pending.intersection_update(self._active_lines())
            if pending:
                self._accept(snapshot, pending)
        finally:
            self._pending_lines = None
        self._publish()

    def _failure(self, err: FeedError) -> None:
        """Log one outage, not a warning per line or poll. Never log locations or credentials."""
        self._failures += 1
        self._reason = str(err)
        ceiling = 60 if isinstance(err, ExpiredSnapshot) else 600
        delay = max(err.delay, min(ceiling, 30 * 2 ** min(self._failures - 1, 5)))
        self._next = max(self._next, monotonic() + delay)
        if self._failures == 1:
            _LOGGER.warning("mkuran.pl GPS unavailable (%s). Retrying in at least %.0f s. Timetables continue", self._reason, delay)

    def _accept(self, snapshot: Snapshot, lines: set[str]) -> None:
        """Record counts and the last provider timestamp for native HA diagnostics."""
        if self.failed:
            _LOGGER.info("mkuran.pl GPS recovered after %d failed requests", self._failures)
        self._reason = None
        self._failures = 0
        self._last = snapshot.timestamp
        self._received, self._usable = snapshot.received, snapshot.usable
        self._positions = tuple(v for v in snapshot.positions if v.line in lines)
        self._polled = lines
        self._members = {(v.line, v.number) for v in self._positions}
        _LOGGER.debug("mkuran.pl GPS received %d positions, %d usable, %d on requested lines",
                      self._received, self._usable, len(self._positions))

    def has_polled(self, line: str) -> bool:
        """Only reconcile old map registrations after a successful snapshot."""
        return (
            not self.failed and self._last is not None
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
        return [v for v in self._positions if v.line == target and 0 <= v.age(now).total_seconds() < MAX_AGE_SECONDS]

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
            "provider": "mkuran.pl", "last_feed_timestamp": self._last,
            "received": self._received, "usable": self._usable,
            "fresh_on_line": len(self.vehicles_of(line)), "consecutive_failures": self._failures,
            "last_error": self._reason, "retry_in_seconds": max(0, round(self._next - monotonic())) if self.failed else 0,
        }


def gps_feed(hass: HomeAssistant) -> GPSFeed:
    """Reuse the feed on options reload so provider backoff survives configuration changes."""
    if KEY not in hass.data:
        hass.data[KEY] = GPSFeed(hass)
    feed: GPSFeed = hass.data[KEY]
    return feed
