"""Resolve configured departure sensors to unambiguous Transitous boards on demand."""

from __future__ import annotations

import asyncio
import re
from math import ceil
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from time import monotonic
from typing import Any, Mapping

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback

from .providers import catalog, predictions, trip_proof
from .providers.transport import retry_seconds as _retry_seconds
from . import transitous as api
from .providers.vehicles import distance_m


_LOGGER = logging.getLogger(__name__)


# Per cache, independent of the number of lines or dashboards sharing a stop.
BOARDS_KEY = "ztm_warsaw_boards"
MAX_STOPS = 128
LIVE_TTL = 60
SCHEDULE_TTL = 3600
LOCATION_TTL = 86400
WKD_PREFIX = "pl-Warszawska-Kolej-Dojazdowa_"


def in_region(lat: float, lon: float) -> bool:
    """Apply the same Warsaw search window to restored and newly selected places."""
    return 51.85 <= lat <= 52.65 and 20.35 <= lon <= 21.65


def boarding_name(row: dict[str, Any]) -> str:
    """Read both embedded Warsaw sign numbers and the separate MOTIS stopCode."""
    value = row.get("name")
    name = value.strip() if isinstance(value, str) else ""
    code = row.get("stopCode")
    if not name or not str(row.get("stopId")).startswith("pl-Warszawa_") or not code:
        return name
    if not isinstance(code, str) or not re.fullmatch(r"[A-Z]?\d{1,2}", code, re.ASCII):
        return ""
    return name if name.endswith(" " + code) else f"{name} {code}"


@dataclass(frozen=True)
class Stop:
    """Only public stop metadata from a registered departure sensor can drive a lookup."""

    lat: float
    lon: float
    name: str
    pole: str
    station: bool
    wkd: bool = False

    @property
    def prefix(self) -> str:
        """Keep WKD boarding points apart from railway parents and numbered city signs."""
        if self.wkd:
            return WKD_PREFIX
        return "pl-Polish-Trains_" if self.station and not self.pole[0].isalpha() else "pl-Warszawa_"

    @classmethod
    def from_sensor(cls, attrs: Mapping[str, Any]) -> Stop:
        """Reject missing metadata and invalid coordinates before contacting Transitous."""
        try:
            lat, lon = float(attrs["Stop, Latitude"]), float(attrs["Stop, Longitude"])
            name, pole = str(attrs["Stop, Name"]), str(attrs["Stop, Number"])
            line = str(attrs["Line, Number"])
            if not (in_region(lat, lon) and name and re.fullmatch(r"[A-Z]?\d{1,2}", pole)):
                raise ValueError
            if pole == "00" and attrs.get("wkd", line == "WKD") is True:
                return cls(lat, lon, name, pole, False, wkd=True)
            station = attrs.get("station")
            if not isinstance(station, bool):
                station = pole[0].isalpha() or pole == "00" or (line.startswith("S") and line[1:].isdigit())
            return cls(lat, lon, name, pole.zfill(2), station)
        except (ValueError, KeyError, TypeError):
            raise api.TransitousError("Saved stop details are incomplete or invalid. Find this stop again in Transitous") from None

    def for_platform(self, page: api.BoardPage) -> api.BoardPage:
        """Keep both directions of the selected metro sign at interchange stations."""
        if self.station and self.pole[0].isalpha():
            return api.BoardPage(tuple(d for d in page.departures if d.platform_code == self.pole), page.next_cursor)
        return page

    def resolve(self, candidates: list[dict[str, Any]]) -> str:
        """Match a named pole within 35 m, or a single railway parent across its platforms."""
        rail = self.station and not self.pole[0].isalpha()
        expected = self.name if rail or self.wkd else f"{self.name} {self.pole}"
        limit = 150 if rail else 35
        field = "parentId" if self.station else "stopId"
        ids = set()
        for item in candidates:
            ident = item.get(field)
            if not isinstance(ident, str) or not ident.startswith(self.prefix):
                continue
            try:
                metres = distance_m(self.lat, self.lon, float(item["lat"]), float(item["lon"]))
                if metres <= limit and boarding_name(item).casefold() == expected.casefold():
                    ids.add(ident)
            except (TypeError, ValueError, KeyError):
                continue
        if len(ids) != 1:
            raise api.TransitousError("No unique boarding place matched the saved stop. Find this stop again in Transitous")
        return ids.pop()


def _retry_deadline(value: str | None) -> float:
    """Bound board and stop forecast pauses even for an implausibly distant HTTP date."""
    return monotonic() + min(_retry_seconds(value), 600)


@dataclass
class _Gate:
    """Count waiters as well as the owner, including the handoff between them."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    users: int = 0


class Boards:
    """Share short-lived pages across lines and dashboards, without a periodic task."""

    def __init__(self, loop: asyncio.AbstractEventLoop | None = None) -> None:
        """Keep data in memory for this HA instance only."""
        self._loop = loop
        self._poles: dict[Stop, tuple[float, str]] = {}
        self._predictions_after = 0.0
        self._forecast_retry: dict[Stop, tuple[float]] = {}
        self._live_retry: dict[Stop, tuple[float]] = {}
        self._schedule_retry: dict[Stop, tuple[float]] = {}
        self._journeys: dict[str, tuple[float, trip_proof.Journey]] = {}
        self._journey_retry: dict[str, tuple[float]] = {}
        self._journey_after = 0.0
        self._locations: dict[Stop, tuple[float, str]] = {}
        self._pages: dict[Stop, tuple[float, api.BoardPage | None, str]] = {}
        self._locks: dict[Stop, _Gate] = {}
        self._expiry: asyncio.TimerHandle | None = None
        self._schedules: dict[Stop, tuple[float, tuple[datetime, datetime], api.BoardPage]] = {}
        self.catalog: tuple[catalog.Place, ...] = ()
        self.catalog_updated = 0.0
        self.catalog_retry = 0.0
        self.lookup_lock = asyncio.Lock()
        self._blocked_until = 0.0
        self._live_blocked_until = 0.0

    @contextmanager
    def _gate(self, stop: Stop) -> Iterator[asyncio.Lock]:
        """Reserve a lock before awaiting it and release the reservation even on cancellation."""
        gate = self._locks.setdefault(stop, _Gate())
        gate.users += 1
        try:
            yield gate.lock
        finally:
            gate.users -= 1
            if not gate.users:
                del self._locks[stop]
                self._expire()

    def _trim[Key, *Fields](
        self, cache: dict[Key, tuple[float, *Fields]], ttl: int, now: float, keep_until: float = 0,
    ) -> float:
        """Drop expired idle entries and evict the oldest excess entries before scheduling cleanup."""
        deadline = float("inf")
        keys = list(cache)
        if len(keys) > MAX_STOPS:
            keys.sort(key=lambda key: cache[key][0])
        for key in keys:
            if key in self._locks:
                continue
            expires = max(cache[key][0] + ttl, keep_until)
            if expires <= now or len(cache) > MAX_STOPS:
                del cache[key]
            else:
                deadline = min(deadline, expires)
        return deadline

    @callback
    def shutdown(self, _event: Event) -> None:
        """Prevent an in-flight fetch from rearming cleanup during HA shutdown."""
        self._loop = None
        self._cancel_expiry()

    def _cancel_expiry(self) -> None:
        """Keep at most one callback attached to the event loop."""
        if self._expiry is not None:
            self._expiry.cancel()
            self._expiry = None

    def _expire(self) -> None:
        """Keep one wakeup for the next expiry, even if the last dashboard has closed."""
        self._cancel_expiry()
        now = monotonic()
        deadline = min(
            self._trim(self._pages, LIVE_TTL, now),
            self._trim(self._schedules, SCHEDULE_TTL, now, self._live_blocked_until),
            self._trim(self._poles, LOCATION_TTL, now),
            self._trim(self._journey_retry, 0, now),
            self._trim(self._journeys, SCHEDULE_TTL, now),
            self._trim(self._locations, LOCATION_TTL, now),
            self._trim(self._live_retry, 0, now),
            self._trim(self._schedule_retry, 0, now),
            self._trim(self._forecast_retry, 0, now),
        )
        if self._loop is not None and deadline < float("inf"):
            self._expiry = self._loop.call_later(deadline - now, self._expire)

    def _check_limit(self) -> None:
        """Reject new requests while any Transitous endpoint is cooling down."""
        remaining = max(self._blocked_until, self._live_blocked_until) - monotonic()
        if remaining > 0:
            raise api.TransitousError(f"Requests cooling down for {ceil(remaining)} s after HTTP 429 (rate limit)")

    @contextmanager
    def request(self, *, live: bool = False) -> Iterator[None]:
        """Share only HTTP 429 across setup and boards without invalidating cached data."""
        self._check_limit()
        try:
            yield
        except api.RateLimited as err:
            until = _retry_deadline(err.retry_after)
            if live:
                self._live_blocked_until = max(self._live_blocked_until, until)
            else:
                self._blocked_until = max(self._blocked_until, until)
            raise

    async def search_catalog(self, hass: HomeAssistant, query: str) -> list[catalog.Place]:
        """Under lookup_lock, refresh after a day or on a miss at most every 15 minutes."""
        now = monotonic()
        hits = catalog.find(self.catalog, query)
        if now < self.catalog_retry or (hits and now - self.catalog_updated < LOCATION_TTL):
            return hits
        try:
            with self.request():
                rows = await api.async_city_stops(hass)
                entries = await asyncio.to_thread(catalog.build, rows)
                if not any(item.group for item in entries):
                    raise api.TransitousError("Missing Warsaw stop catalog")
                self.catalog = entries
        except api.TransitousError:
            if not self.catalog:
                raise
            self.catalog_retry = now + 900
            return hits
        self.catalog_updated = now
        self.catalog_retry = now + 900
        return catalog.find(self.catalog, query)

    async def get(self, hass: HomeAssistant, stop: Stop) -> tuple[api.BoardPage, float]:
        """Share current estimates between visible cards and active night GPS consumers."""
        return await self._load(hass, stop, None)

    async def timetable(self, hass: HomeAssistant, stop: Stop, start: datetime, end: datetime) -> api.BoardPage:
        """Share a scheduled window across sensors and calendars at this pole."""
        page, _ = await self._load(hass, stop, (start, end))
        return page

    def _cached(self, stop: Stop, now: float, window: tuple[datetime, datetime] | None) -> tuple[api.BoardPage, float] | None:
        """Keep live estimates for a minute and reuse the exact timetable during a live rate limit."""
        if window is None:
            cached = self._pages.get(stop)
            if cached and cached[1] is not None and now - cached[0] < LIVE_TTL:
                return cached[1], now - cached[0]
        else:
            saved = self._schedules.get(stop)
            if saved and saved[1] == window and (now - saved[0] < SCHEDULE_TTL or now < self._live_blocked_until):
                return saved[2], now - saved[0]
        return None

    def diagnostics(self, stop: Stop) -> dict[str, str | int]:
        """Report recent activity for the whole pole without refreshing or prolonging its cache."""
        now = monotonic()
        pause = max(self._blocked_until, self._live_blocked_until, self._live_retry.get(stop, (0.0,))[0])
        forecasts = max(self._predictions_after, self._forecast_retry.get(stop, (0.0,))[0])
        result: dict[str, str | int] = {
            "transitous": "no_recent_request",
            "zbiorkom": "not_requested",
            "transitous_retry_seconds": max(0, ceil(pause - now)),
            "zbiorkom_retry_seconds": max(0, ceil(forecasts - now)),
        }
        cached = self._pages.get(stop)
        if cached and now - cached[0] < LIVE_TTL:
            stamp, page, outcome = cached
            result["age_seconds"] = int(now - stamp)
            if page is None:
                result["transitous"] = "unavailable"
            else:
                result.update(
                    transitous="received", zbiorkom=outcome, departures=len(page.departures),
                    estimates=sum(
                        d.estimated is not None or d.detail_estimated is not None for d in page.departures
                    ),
                    supplemented=sum(d.from_zbiorkom for d in page.departures),
                )
        return result

    def night_boardings(self, lines: set[str]) -> set[tuple[str, str, str, str, datetime]]:
        """Copy only recent, independently confirmed departures without a new lookup."""
        now = monotonic()
        return {
            (d.line, d.trip_id, d.headsign, d.boarding_duty, d.scheduled)
            for stamp, page, _ in self._pages.values()
            if page is not None and now - stamp < LIVE_TTL
            for d in page.departures if d.line in lines and d.boarding_duty
        }

    def boarding_id(self, stop: Stop) -> str | None:
        """Expose the current physical grouping key without making it an entity ID."""
        cached = self._locations.get(stop)
        return cached[1] if cached else None

    async def _resolve(self, hass: HomeAssistant, stop: Stop, now: float) -> str:
        """Provider IDs can change with each timetable build. Revalidate daily."""
        saved = self._locations.get(stop)
        if saved and now - saved[0] < LOCATION_TTL:
            return saved[1]
        ident = stop.resolve(await api.async_nearby(hass, stop.lat, stop.lon))
        self._locations[stop] = (now, ident)
        return ident

    async def _load(self, hass: HomeAssistant, stop: Stop, window: tuple[datetime, datetime] | None) -> tuple[api.BoardPage, float]:
        """Coalesce simultaneous requests and return the page with its actual age in seconds."""
        with self._gate(stop) as lock:
            async with lock:
                now = monotonic()
                if cached := self._cached(stop, now, window):
                    return cached
                retries = self._live_retry if window is None else self._schedule_retry
                remaining = retries.get(stop, (0.0,))[0] - now
                if remaining > 0:
                    raise api.TransitousError(f"Stop requests cooling down for {ceil(remaining)} s after HTTP 503")
                with self.request(live=window is None):
                    try:
                        return await self._fetch(hass, stop, now, window)
                    except api.ServiceUnavailable as err:
                        retries[stop] = (_retry_deadline(err.retry_after),)
                        raise

    async def _forecast_pole(self, hass: HomeAssistant, stop: Stop) -> str | None:
        """Reuse only a verified pole so a missed lookup can recover on the next board refresh."""
        now = monotonic()
        cached = self._poles.get(stop)
        if cached and now - cached[0] < LOCATION_TTL:
            return cached[1]
        code = await predictions.locate(partial(api._request, hass), stop.name, stop.pole, stop.lat, stop.lon)
        if code:
            self._poles[stop] = now, code
        return code

    async def journey(self, hass: HomeAssistant, key: str) -> trip_proof.Journey | None:
        """Share optional route evidence. One slow lookup cannot hold up the whole board."""
        now = monotonic()
        cached = self._journeys.get(key)
        if cached and now - cached[0] < SCHEDULE_TTL:
            return cached[1]
        if now < max(self._journey_retry.get(key, (0.0,))[0], self._journey_after):
            return None
        self._journey_after = now + 5
        try:
            async with asyncio.timeout(1.5):
                with self.request(live=True):
                    data = await api._request(hass, "https://api.transitous.org/api/v6/trip", {
                        "tripId": key, "joinInterlinedLegs": "false",
                    })
                trips = await asyncio.to_thread(trip_proof.journeys, data)
        except api.ServiceUnavailable as err:
            self._journey_after = _retry_deadline(err.retry_after)
            return None
        except (TimeoutError, api.TransitousError):
            trips = {}
        if key not in trips:
            # Leave the shared request slot to other candidates on the next polls.
            self._journey_retry[key] = (now + 120,)
            self._expire()
            return None
        self._journeys.update({ident: (now, leg) for ident, leg in trips.items()})
        self._expire()
        return trips[key]

    async def _supplement(self, hass: HomeAssistant, stop: Stop, page: api.BoardPage) -> tuple[api.BoardPage, str]:
        """Return the usable board and a bounded diagnostic outcome for optional street forecasts."""
        if stop.station or stop.wkd or not predictions.needed(page):
            return page, "not_needed"
        if monotonic() < max(self._predictions_after, self._forecast_retry.get(stop, (0.0,))[0]):
            return page, "cooldown"
        merged = None
        try:
            async with asyncio.timeout(3):
                code = await self._forecast_pole(hass, stop)
                if not code:
                    return page, "unconfirmed_pole"
                if monotonic() < self._predictions_after:
                    return page, "cooldown"
                merged, rows = await predictions.enrich(partial(api._request, hass), code, page)
                merged = await predictions.verify_loops(merged, rows, partial(self.journey, hass))
        except api.RateLimited as err:
            _LOGGER.debug("Zbiorkom forecast rate limit reached (HTTP 429). Keeping Transitous departures")
            self._predictions_after = max(self._predictions_after, _retry_deadline(err.retry_after))
            return page, "rate_limited"
        except api.ServiceUnavailable as err:
            _LOGGER.debug("Zbiorkom forecasts unavailable (HTTP 503). Keeping Transitous departures")
            self._forecast_retry[stop] = (_retry_deadline(err.retry_after),)
            return page, "unavailable"
        except api.StopNotFound:
            _LOGGER.debug("Zbiorkom stop not found (HTTP 404). The next forecast request will check the stop again")
            self._poles.pop(stop, None)
            return page, "unconfirmed_pole"
        except TimeoutError:
            if merged is None:
                _LOGGER.debug("Zbiorkom forecast timed out after 3 s. Keeping Transitous departures")
                return page, "timeout"
            _LOGGER.debug("Route verification timed out. Keeping exact forecast matches")
        except api.TransitousError as err:
            _LOGGER.debug("Zbiorkom forecast failed (%s). Keeping Transitous departures", err)
            return page, "unavailable"
        return merged, "applied" if any(d.from_zbiorkom for d in merged.departures) else "no_match"

    async def _fetch(
        self, hass: HomeAssistant, stop: Stop, now: float, window: tuple[datetime, datetime] | None,
    ) -> tuple[api.BoardPage, float]:
        """Recheck the shared cooldown after a potentially slow location lookup."""
        try:
            ident = await self._resolve(hass, stop, now)
            self._check_limit()
            if window is None:
                page = stop.for_platform(await api.async_board(hass, ident, station=stop.station))
                page, outcome = await self._supplement(hass, stop, page)
                self._pages[stop] = (monotonic(), page, outcome)
            else:
                page = stop.for_platform(await api.async_schedule(hass, ident, stop.station, *window))
                self._schedules[stop] = (monotonic(), window, page)
        except api.TransitousError as err:
            if window is None:
                self._pages[stop] = (monotonic(), None, "not_requested")
            if not isinstance(err, (api.RateLimited, api.ServiceUnavailable)):
                self._locations.pop(stop, None)
            raise
        return page, 0.0


def shared_boards(hass: HomeAssistant) -> Boards:
    """Use one location cache, request lock and rate limit per Home Assistant instance."""
    boards: Boards | None = hass.data.get(BOARDS_KEY)
    if boards is None:
        boards = Boards(hass.loop)
        hass.data[BOARDS_KEY] = boards
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, boards.shutdown)
    return boards
