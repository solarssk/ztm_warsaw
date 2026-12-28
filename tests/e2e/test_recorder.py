"""Count real Recorder rows for the synthetic departure sensor on both supported test cores."""

from homeassistant.components.recorder.history import get_last_state_changes
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.ztm_warsaw.entries import runtimes
from tests.compat.transitous_fixture import install


async def test_identical_board_updates_leave_recorder_history_unchanged(recorder_mock, hass, enable_custom_integrations):
    entry, ident = await install(hass)
    (unit,) = runtimes(entry).values()
    coordinator = unit["coordinator"]

    async def history():
        """Flush the in-memory database and keep the query larger than all updates in the test."""
        await async_wait_recording_done(hass)
        rows = await recorder_mock.async_add_executor_job(get_last_state_changes, hass, 32, ident)
        return [(s.state, s.last_updated) for s in rows[ident]]

    original = await history()
    assert original
    assert hass.states.get(ident).state in {state for state, _ in original}
    assert coordinator.data.departures
    for _ in range(10):
        coordinator.async_set_updated_data(coordinator.data)
        await hass.async_block_till_done()
    assert await history() == original

    coordinator.data.departures.clear()
    coordinator.async_set_updated_data(coordinator.data)
    changed = await history()
    assert len(changed) == len(original) + 1
    assert hass.states.get(ident).state == "unknown"
    assert await hass.config_entries.async_unload(entry.entry_id)
