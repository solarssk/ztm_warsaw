"""Identify the integration to transport providers."""

from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN, REPOSITORY_URL


async def user_agent(hass: HomeAssistant) -> str:
    """Says which software asks (name, version, repository), never who."""
    version = (await async_get_integration(hass, DOMAIN)).version
    return f"{DOMAIN}/{version} (Home Assistant custom integration; +{REPOSITORY_URL})"
