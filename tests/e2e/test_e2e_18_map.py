"""Stop grouping, ownership transfer and cleanup with the native HA registry."""

import pytest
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
