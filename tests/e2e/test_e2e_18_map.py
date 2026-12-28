"""Stop grouping, ownership transfer and cleanup with the native HA registry."""

import pytest
from homeassistant.config_entries import ConfigEntryState
from custom_components.ztm_warsaw.utils import get_stop_badge

pytestmark = pytest.mark.e2e


def _pins(env):
    """The states of every geo_location pin of the integration."""
    return [s for s in env.hass.states.async_all("geo_location") if s.attributes.get("source") == "ztm_warsaw"]


def _poles(env):
    """The pins that are stop poles."""
    return [s for s in _pins(env) if "Stop, ID" in s.attributes]


async def test_e2e_48_a_pole_served_by_two_lines_is_one_pin_with_both_lines(env):
    await env.add_entry(line="525")
    await env.add_entry(line="151")
    (pole,) = _poles(env)
    assert pole.attributes["Lines"] == "151, 525", "the lines are in order, numbers first"
    assert pole.attributes["friendly_name"] == "Test 01 (151, 525)", "the map card writes the name under the pin"
    assert (pole.attributes["Stop, ID"], pole.attributes["Stop, Number"]) == ("7009", "01")
    assert pole.attributes["entity_picture"] == get_stop_badge("01")


async def test_e2e_48_the_pin_stays_while_another_line_serves_the_pole_and_goes_with_the_last(env):
    first = await env.add_entry(line="151")
    second = await env.add_entry(line="525")
    assert len(_poles(env)) == 1
    assert await env.hass.config_entries.async_unload(first.entry_id)
    await env.settle()
    (pole,) = _poles(env)
    assert pole.attributes["Lines"] == "525", "the pin moved to the line that is left and lost the line that is gone"
    assert await env.hass.config_entries.async_unload(second.entry_id)
    await env.settle()
    assert _poles(env) == []


async def test_e2e_48_reloading_the_line_that_hosts_the_pin_does_not_double_it(env):
    first = await env.add_entry(line="151")
    await env.add_entry(line="525")
    assert await env.hass.config_entries.async_reload(first.entry_id)
    await env.settle()
    (pole,) = _poles(env)
    assert pole.attributes["Lines"] == "151, 525"


async def test_e2e_48_a_line_sensor_has_no_position_of_its_own(env):
    await env.add_entry()
    assert "latitude" not in env.state().attributes


async def test_custom_stop_survives_host_removal_and_restart(env):
    """The registry record follows the physical stop, including user edits."""
    from custom_components.ztm_warsaw.geo_location import LAYERS_KEY

    first = await env.add_entry(line="525")
    second = await env.add_entry(line="151")
    manager = env.hass.config_entries
    registry = env.entity_registry
    (pin,) = _poles(env)
    record = registry.async_get(pin.entity_id)
    assert record is not None
    assert record.has_entity_name
    assert record.device_id is None
    custom = "geo_location.my_stop"
    registry.async_update_entity(pin.entity_id, new_entity_id=custom, name="Home stop", icon="mdi:star")
    await env.settle()
    await manager.async_remove(first.entry_id)
    await env.settle()
    (remaining,) = _poles(env)
    assert remaining.entity_id == custom
    assert remaining.attributes["Lines"] == "151"
    assert registry.async_get(custom).config_entry_id == second.entry_id
    assert await manager.async_unload(second.entry_id)
    env.hass.data.pop(LAYERS_KEY)
    assert await manager.async_setup(second.entry_id)
    await env.settle()
    (restored,) = _poles(env)
    assert restored.entity_id == custom
    assert restored.attributes["friendly_name"] == "Home stop"
    assert restored.attributes["icon"] == "mdi:star"
    assert registry.async_get(custom).id == record.id
    await manager.async_remove(second.entry_id)
    await env.settle()
    assert registry.async_get(custom) is None
    assert env.hass.states.get(custom) is None
    assert not _poles(env)


async def test_reversed_setup_order_reuses_the_original_marker(env):
    """Simulate a cold map setup with a different line becoming the first host."""
    from custom_components.ztm_warsaw.geo_location import LAYERS_KEY

    first = await env.add_entry(line="151")
    second = await env.add_entry(line="525")
    (pin,) = _poles(env)
    registry = env.entity_registry
    original = registry.async_get(pin.entity_id)
    manager = env.hass.config_entries
    for entry in (second, first):
        assert await manager.async_unload(entry.entry_id)
        await env.settle()
    env.hass.data.pop(LAYERS_KEY)
    for entry in (second, first):
        assert await manager.async_setup(entry.entry_id)
        await env.settle()
    (restored,) = _poles(env)
    assert restored.entity_id == pin.entity_id
    current = registry.async_get(restored.entity_id)
    assert current.id == original.id
    assert current.config_entry_id == second.entry_id
    assert restored.attributes["Lines"] == "151, 525"


@pytest.mark.parametrize("remove_line", [False, True])
async def test_unloaded_line_inherits_shared_marker(env, remove_line):
    """Preserve edits when the last remaining line cannot host a live pin yet."""
    from custom_components.ztm_warsaw.migration import async_migrate_to_lines

    manager = env.hass.config_entries
    registry = env.entity_registry
    host = await env.add_entry(line="151", setup=False)
    other = await env.add_entry(line="525", setup=False)
    await async_migrate_to_lines(env.hass)
    assert await manager.async_setup(host.entry_id)
    await env.settle()
    if other.state is ConfigEntryState.NOT_LOADED:
        assert await manager.async_setup(other.entry_id)
        await env.settle()
    (pin,) = _poles(env)
    custom = "geo_location.my_transfer"
    record = registry.async_update_entity(pin.entity_id, new_entity_id=custom, name="Transfer", icon="mdi:star")
    await env.settle()
    assert await manager.async_unload(other.entry_id)
    await env.settle()
    assert registry.async_get(custom).config_entry_id == host.entry_id
    if remove_line:
        await manager.async_remove(host.entry_id)
    else:
        (stop,) = host.subentries.values()
        manager.async_remove_subentry(host, stop.subentry_id)
    await env.settle()
    inherited = registry.async_get(custom)
    assert inherited is not None
    assert inherited.config_entry_id == other.entry_id
    assert inherited.config_subentry_id is None
    assert await manager.async_setup(other.entry_id)
    await env.settle()
    (restored,) = _poles(env)
    assert restored.entity_id == custom
    assert registry.async_get(custom).id == record.id
    assert restored.attributes["friendly_name"] == "Transfer"
    assert restored.attributes["icon"] == "mdi:star"
    await manager.async_remove(other.entry_id)
    await env.settle()
    assert registry.async_get(custom) is None


async def test_unmapped_line_does_not_inherit_removed_marker(env):
    """The same old pole number alone cannot confirm a physical match."""
    from homeassistant.helpers.storage import Store
    from custom_components.ztm_warsaw.coordinator import store_key

    host = await env.add_entry(line="151")
    (pin,) = _poles(env)
    other = await env.add_entry(line="525", setup=False)
    await Store(env.hass, 1, store_key(other.entry_id)).async_remove()
    await env.hass.config_entries.async_remove(host.entry_id)
    await env.settle()
    assert env.entity_registry.async_get(pin.entity_id) is None
