"""Refresh a Transitous timetable and retry temporary failures."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady

from .timetable import TransitousSource
from .transitous import TransitousError
from .const import DOMAIN
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .models import WARSAW, ZTMDepartureData, ZTMDepartureDataReading

_LOGGER = logging.getLogger(__name__)

SETUP_DEADLINE = 30  # seconds the first refresh of an entry may take before setup is retried

def silent_issue_id(ref: str) -> str:
    """Identify an obsolete 1.x Repairs notice for removal."""
    return f"silent_{ref}"


def store_key(entry_id: str) -> str:
    """Identify the 1.x store used to recover stop coordinates."""
    return f"ztm_warsaw.{entry_id}"


_EPOCH = datetime.min.replace(tzinfo=timezone.utc)
MAX_PLAN_AGE = timedelta(hours=2)
RETRY_AFTER = 300  # seconds to wait before asking again after a failed request
MAX_RETRY_AFTER = 3600  # the wait doubles with every failure in a row, up to the hourly refresh


class ZTMStopCoordinator(DataUpdateCoordinator[ZTMDepartureData | None]):
    """Holds the timetable of one line at one pole and refreshes it; the sensors and the calendar read it from here."""

    def __init__(self, hass: HomeAssistant, stop_id: str, stop_nr: str, line: str, client: TransitousSource, entry_id: str):
        """Set up hourly refresh for one stop."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"line_{line}_from_{stop_id}_{stop_nr}",
            update_method=self._async_update_data,
        )
        self.stop_id = stop_id
        self.stop_nr = stop_nr
        self.line = line
        self.client = client
        self.walking_minutes = 0  # set for a stop with a walking time: the sensor skips the departures sooner than that
        self.device_per_stop = False  # set for the stops of a line entry: each is a device of its own
        self.data = None
        self.last_update_success_time: datetime | None = None
        self._api_error = False
        self._retry_unsub: CALLBACK_TYPE | None = None
        self._plan_unsub: CALLBACK_TYPE | None = None
        self._ref = entry_id
        self._failures = 0  # consecutive retry attempts
        self._refreshing = asyncio.Lock()
        self._started = False
        self._ztm_shutdown_done = False
        self._refreshes = 0  # how many refreshes have finished
        self.update_interval = timedelta(hours=1)

    async def async_config_entry_first_refresh(self) -> None:
        """First refresh of the entry: a failure or a missing answer within the deadline makes Home Assistant retry the
        setup (ConfigEntryNotReady) instead of leaving an entity that waits for the next hourly refresh."""
        try:
            async with asyncio.timeout(SETUP_DEADLINE):
                await super().async_config_entry_first_refresh()
        except TimeoutError as err:
            raise ConfigEntryNotReady(
                f"Transitous timetable timed out for line {self.line}, stop {self.stop_id}/{self.stop_nr} after {SETUP_DEADLINE} s. Home Assistant will retry",
                translation_domain=DOMAIN, translation_key="timetable_timeout",
            ) from err
        except ConfigEntryNotReady as err:
            # Early 2026 Core wraps UpdateFailed without copying its translation metadata.
            cause = err.__cause__
            if isinstance(cause, UpdateFailed) and err.translation_domain == DOMAIN and err.translation_key == "timetable_unavailable":
                # Core regenerates the generic translated message, losing the provider failure in the log.
                raise ConfigEntryNotReady(
                    str(cause), translation_domain=DOMAIN, translation_key=err.translation_key,
                ) from cause
            if err.translation_key is None and isinstance(cause, UpdateFailed) and cause.translation_domain == DOMAIN:
                err.translation_domain = DOMAIN
                err.translation_key = cause.translation_key
            raise
        self._started = True

    def start_without_timetable(self) -> None:
        """Retry this stop without blocking other stops on the line."""
        self._started = True
        self._retry_soon()

    @property
    def api_error(self) -> bool:
        """Whether the latest request failed."""
        return self._api_error

    def _retry_soon(self) -> None:
        """Retry with bounded exponential backoff."""
        if self._retry_unsub is None and not self._ztm_shutdown_done:
            self._retry_unsub = async_call_later(self.hass, min(RETRY_AFTER * 2**self._failures, MAX_RETRY_AFTER), self._retry_now)
            self._failures += 1  # an outage of hours is asked less and less often, not every five minutes

    @callback
    def _retry_now(self, _now: datetime) -> None:
        """The wait after a failed refresh is over: refresh once more (a failure schedules the next try)."""
        self._retry_unsub = None
        self.hass.async_create_task(self.async_refresh())

    def is_fresh(self, now: datetime) -> bool:
        """Whether the latest refresh delivered a timetable."""
        return self.data is not None and self.last_update_success

    def known(self) -> list[ZTMDepartureDataReading]:
        """Return departures with a known timestamp in order."""
        known = [d for d in self.data.departures if d.dt] if self.data else []
        return sorted(known, key=lambda d: d.dt or _EPOCH)  # every one has a moment: the filter above

    def upcoming(self, now: datetime) -> list[ZTMDepartureDataReading]:
        """Return departures that have not yet left."""
        return [d for d in self.known() if d.dt and d.dt >= now]

    def is_usable(self, now: datetime) -> bool:
        """Allow one missed hourly refresh only within the original calendar window."""
        if self.is_fresh(now):
            return True
        stamp = getattr(self, "last_update_success_time", None)
        if not self._api_error or stamp is None or not self.data or not self.data.service_date:
            return False
        days = (now.astimezone(WARSAW).date() - self.data.service_date).days
        return (
            days in (0, 1) and timedelta() <= now - stamp < MAX_PLAN_AGE
            and any(row.dt and row.dt >= now + timedelta(minutes=self.walking_minutes) for row in self.data.departures)
        )

    def _cancel_plan_expiry(self) -> None:
        """A new schedule replaces the deadline, including on entry unload."""
        if self._plan_unsub:
            self._plan_unsub()
            self._plan_unsub = None

    @callback
    def _expire_plan(self, _now: datetime) -> None:
        """Repeated failures need not trigger Home Assistant listeners, so wake them once."""
        self._plan_unsub = None
        self.async_update_listeners()

    def _limit_plan(self) -> None:
        """Never renew the grace period on retries."""
        stamp = getattr(self, "last_update_success_time", None)
        if stamp is None or self._plan_unsub:
            return
        remaining = (stamp + MAX_PLAN_AGE - dt_util.utcnow()).total_seconds()
        if remaining > 0:
            self._plan_unsub = async_call_later(self.hass, remaining, self._expire_plan)

    async def _async_update_data(self) -> ZTMDepartureData:
        """Share a successful refresh with concurrent callers."""
        seen = self._refreshes
        async with self._refreshing:
            if self._refreshes != seen and self.data is not None and not self._api_error:
                return self.data
            answer = await self._fetch()
            self._refreshes += 1  # only a finished refresh counts for a waiter
            return answer

    async def _fetch(self) -> ZTMDepartureData:
        """Keep provider failures distinct from empty timetables even after a successful refresh."""
        try:
            data = await self.client.get()
        except TransitousError as err:
            self._api_error = True
            if self._started:
                self._retry_soon()
                self._limit_plan()
            raise UpdateFailed(
                f"Transitous timetable unavailable for line {self.line}, stop {self.stop_id}/{self.stop_nr}: {err}. Home Assistant will retry automatically",
                translation_domain=DOMAIN,
                translation_key="timetable_unavailable",
            ) from err
        self._cancel_plan_expiry()
        self.last_update_success_time = dt_util.utcnow()
        self._api_error = False
        self._failures = 0
        ir.async_delete_issue(self.hass, DOMAIN, silent_issue_id(self._ref))
        return data

    async def async_shutdown(self) -> None:
        """Clean up when coordinator is being shut down."""
        if self._ztm_shutdown_done:
            return
        self._ztm_shutdown_done = True
        self._cancel_plan_expiry()
        self.data = None
        if self._retry_unsub:
            self._retry_unsub()
            self._retry_unsub = None
        await super().async_shutdown()
