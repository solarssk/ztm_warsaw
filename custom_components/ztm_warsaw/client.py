"""Identify the integration to transport providers."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_integration

from .const import DOMAIN, REPOSITORY_URL
from .providers.transport import Transport


async def user_agent(hass: HomeAssistant) -> str:
    """Says which software asks (name, version, repository), never who."""
    version = (await async_get_integration(hass, DOMAIN)).version
    return f"{DOMAIN}/{version} (Home Assistant custom integration; +{REPOSITORY_URL})"


async def transport(hass: HomeAssistant) -> Transport:
    """Lend HA's pooled HTTP session to a provider without transferring ownership."""
    return Transport(async_get_clientsession(hass), await user_agent(hass))
