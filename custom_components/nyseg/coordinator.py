"""Coordinator for NYSEG"""

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .nyseg_scraper import NysegScraper

_LOGGER = logging.getLogger(__name__)

NysegConfigEntry = ConfigEntry


class NysegDataCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Get the latest data from NYSEG."""

    config_entry: NysegConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: NysegConfigEntry,
    ) -> None:
        """Initialize the data object."""
        self.config_entry = config_entry
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=DEFAULT_SCAN_INTERVAL),
        )

    def update_data(self) -> dict[str, Any]:
        """Get the latest data from NYSEG."""
        username = self.config_entry.options.get(
            CONF_USERNAME, self.config_entry.data.get(CONF_USERNAME)
        )
        password = self.config_entry.options.get(
            CONF_PASSWORD, self.config_entry.data.get(CONF_PASSWORD)
        )
        if not username or not password:
            raise ValueError("NYSEG credentials are not configured")
        return NysegScraper.fetch(username, password)

    async def _async_update_data(self) -> dict[str, Any]:
        """Update NYSEG data."""
        try:
            return await self.hass.async_add_executor_job(self.update_data)
        except Exception as err:
            raise UpdateFailed(err) from err
