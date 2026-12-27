"""Exercise installation and GPS on the minimum supported Home Assistant."""

from homeassistant.config_entries import ConfigEntryState

async def test_transitous_without_token(hass, enable_custom_integrations):
    from tests.compat.transitous_fixture import exercise_gps, install

    entry, entity_id = await install(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(entity_id).attributes["Upcoming, Headsign"] == "Test destination"
    await exercise_gps(hass, entry, entity_id)
    assert await hass.config_entries.async_unload(entry.entry_id)
