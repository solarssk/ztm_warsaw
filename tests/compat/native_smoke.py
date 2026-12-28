"""Check the integration in native Core without the stale pytest plugin."""

import asyncio
import json
import tempfile
import shutil
from pathlib import Path
from homeassistant import bootstrap, loader
from homeassistant.const import __version__
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from tests.compat.transitous_fixture import exercise_gps, install
from unittest.mock import patch


def _validate_marketplace() -> None:
    """Isolate private Marketplace API checks from the config entry lifecycle."""
    from homeassistant.components.marketplace.repositories.integration import (
        _check_loadable_manifest,
        _validated_domain,
    )
    from homeassistant.components.marketplace.utils.validate import (
        REPOSITORY_MANIFEST_VALUES,
    )

    folder = Path("custom_components/ztm_warsaw")
    _check_loadable_manifest(folder, "ztm_warsaw")
    assert (
        _validated_domain(json.loads((folder / "manifest.json").read_text())["domain"])
        == "ztm_warsaw"
    )
    for key, value in json.loads(Path("hacs.json").read_text()).items():
        if key in REPOSITORY_MANIFEST_VALUES:
            REPOSITORY_MANIFEST_VALUES[key](value)


def stable_version() -> str:
    """Get the exact required stable version independently of the preview workflow."""
    pins = Path(".github/locks/ha-current.in").read_text().splitlines()
    expected, = [line.removeprefix("homeassistant==") for line in pins if line.startswith("homeassistant==")]
    return expected


async def main(expected: str) -> None:
    """Check the installed Core pin before exercising setup, GPS, reload and unload."""
    print(f"Installed Home Assistant {__version__}, expected {expected}", flush=True)
    assert __version__ == expected
    _validate_marketplace()
    with tempfile.TemporaryDirectory(prefix="ztm-native-") as config:
        shutil.copytree(
            "custom_components",
            Path(config) / "custom_components",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        hass = HomeAssistant(config)
        hass.config.skip_pip = True
        hass.config.skip_pip_packages = []
        loader.async_setup(hass)
        # No loopback listeners are needed. Deny all real requests.
        try:
            with patch("aiohttp.ClientSession._request", side_effect=AssertionError("Unexpected HTTP request")) as network:
                assert await bootstrap.async_from_config_dict(
                    {
                        "homeassistant": {
                            "latitude": 52.23,
                            "longitude": 21.01,
                            "elevation": 100,
                            "time_zone": "Europe/Warsaw",
                            "country": "PL",
                        }
                    },
                    hass,
                )
                entry, entity_id = await install(hass)
                assert entry.state is ConfigEntryState.LOADED, entry.state
                state = hass.states.get(entity_id)
                assert state is not None
                assert state.state != "unavailable", state
                assert "Stop, ID" in state.attributes
                assert state.attributes["Upcoming, Headsign"] == "Test destination"
                await exercise_gps(hass, entry, entity_id)
                assert await hass.config_entries.async_unload(entry.entry_id)
                await hass.async_block_till_done()
                assert entry.state is ConfigEntryState.NOT_LOADED
                network.assert_not_called()
                print(
                    f"Core {__version__} native smoke passed: config flow, loaded entry, timetable sensor, GPS options, distance, map, reload, unload."
                )
        finally:
            await hass.async_stop(force=True)



if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(stable_version()), timeout=60))
