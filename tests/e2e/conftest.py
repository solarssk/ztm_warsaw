"""Recreate saved 1.x entries without executing the retired HTTP clients."""

from unittest.mock import patch
import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ztm_warsaw.const import DOMAIN
from custom_components.ztm_warsaw.coordinator import store_key
from custom_components.ztm_warsaw.transitous import BoardPage, Departure

DEFAULT_KEY = "synthetic-old-key"
DEFAULT_TOKEN = "synthetic-city-token"


class Env:
    """A real HA registry and synthetic stop metadata."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Attach the test instance."""
        self.hass = hass

    async def settle(self) -> None:
        """Let everything that is already scheduled or running finish, background tasks included."""
        await self.hass.async_block_till_done(wait_background_tasks=True)

    async def add_entry(
        self,
        *,
        line: str = "151",
        stop_id: int | str = 7009,
        stop_nr: str = "01",
        departures: int = 1,
        api_key: str = DEFAULT_KEY,
        data: dict | None = None,
        options: dict | None = None,
        setup: bool = True,
    ) -> MockConfigEntry:
        """Add a config entry shaped exactly like the ones a 1.1.4 user already has."""
        entry = MockConfigEntry(
            domain=DOMAIN,
            title=f"Line {line} from {stop_id}/{stop_nr}",
            data=data
            if data is not None
            else {
                "api_key": api_key,
                "busstop_id": int(stop_id) if str(stop_id).isdigit() else stop_id,
                "busstop_nr": stop_nr,
                "line": line,
                "departures": departures,
            },
            options=options or {},
        )
        entry.add_to_hass(self.hass)
        info = {"nazwa_zespolu": "Test", "szer_geo": "52.23", "dlug_geo": "21.01"}
        await Store(self.hass, 1, store_key(entry.entry_id)).async_save({"answers": [{"stop_info": info}]})
        if setup:
            await self.hass.config_entries.async_setup(entry.entry_id)
            await self.settle()
        return entry

    # -- reading ----------------------------------------------------------------------
    @staticmethod
    def entity_id(line: str, stop_id: int | str = 7009, stop_nr: str = "01", *, diag: bool = False) -> str:
        """The entity ID the integration gives the sensor of this line at this pole (or its diagnostic sensor with ``diag=True``)."""
        return f"sensor.line_{line.lower()}_from_{stop_id}_{stop_nr}" + ("_last_update" if diag else "")

    def state(self, line: str = "151", stop_id: int | str = 7009, stop_nr: str = "01", *, diag: bool = False) -> State:
        """The state of that sensor; a harness error if Home Assistant has none, so a typo cannot read as 'no state'."""
        st = self.hass.states.get(self.entity_id(line, stop_id, stop_nr, diag=diag))
        if st is None:
            raise AssertionError(f"no state for {self.entity_id(line, stop_id, stop_nr, diag=diag)}")
        return st

    @property
    def entity_registry(self) -> er.EntityRegistry:
        """Home Assistant's entity registry."""
        return er.async_get(self.hass)

    @property
    def device_registry(self) -> dr.DeviceRegistry:
        """Home Assistant's device registry."""
        return dr.async_get(self.hass)


async def timetable(hass, stop, now):
    """Provide an absolute departure per test line."""
    from datetime import timedelta

    return BoardPage(tuple(Departure("s", line, line, "Test destination", now + timedelta(minutes=45), None, False)
                           for line in ("151", "525", "N01", "17", "000", "175", "1")), None)


@pytest.fixture
async def env(hass, enable_custom_integrations):
    """Use the production provider with an offline board."""
    with patch("custom_components.ztm_warsaw.timetable.schedule", side_effect=timetable):
        yield Env(hass)
