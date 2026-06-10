"""Support for loading data from NYSEG."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .coordinator import NysegConfigEntry, NysegDataCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(
    hass: HomeAssistant, config_entry: NysegConfigEntry
) -> bool:
    """Set up the NYSEG component."""
    try:
        coordinator = NysegDataCoordinator(hass, config_entry)
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        raise ConfigEntryNotReady from err

    config_entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)

    return True


async def async_unload_entry(
    hass: HomeAssistant, config_entry: NysegConfigEntry
) -> bool:
    """Unload a NYSEG config entry."""

    return await hass.config_entries.async_unload_platforms(config_entry, PLATFORMS)
