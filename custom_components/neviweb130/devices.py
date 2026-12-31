"""Persistent storage manager for Neviweb130 device energy statistics."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN, USAGE_SENSORS

_LOGGER = logging.getLogger(__name__)

DEVICE_STATS_STORE_VERSION = 2
DEVICE_STATS_STORE_KEY = f"{DOMAIN}_device_stats"


def default_device_stats() -> dict[str, Any]:
    """Return the last known usages of a device, and the hour they were computed for (marker).

    The values are None (unknown) until the first update: 0 would mean that nothing was used.
    """
    return dict.fromkeys(("marker", *USAGE_SENSORS))


class NeviwebDeviceStatsStore:
    """Keep the last known usages, to show them at startup before the first update."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, dict[str, Any]]] = Store(hass, DEVICE_STATS_STORE_VERSION, DEVICE_STATS_STORE_KEY)
        self._data: dict[str, dict[str, Any]] = {}

    @property
    def devices(self) -> dict[str, dict[str, Any]]:
        """Return all stored device stats."""
        return self._data

    async def async_load(self) -> dict[str, dict[str, Any]]:
        """Load the usages from the HA Store."""
        self._data = await self._store.async_load() or {}
        _LOGGER.debug("Loaded %d devices energy stats from HA Store", len(self._data))
        return self._data

    def get_device(self, device_id: str | int, create: bool = False) -> dict[str, Any]:
        """Get stats dict for a device without polluting the store unless create=True."""
        dev_key = str(device_id)
        if dev_key in self._data:
            return self._data[dev_key]
        default = default_device_stats()
        if create:
            self._data[dev_key] = default
        return default

    @callback
    def schedule_save(self) -> None:
        """Schedule a batched save to HA Store (5 seconds delay)."""
        self._store.async_delay_save(lambda: self._data, 5.0)

    async def async_save_now(self) -> None:
        """Force immediate write to HA Store (e.g., on HA shutdown/unload)."""
        await self._store.async_save(self._data)

    async def async_remove_device(self, device_id: str | int) -> None:
        """Remove a device from the store."""
        dev_key = str(device_id)
        if dev_key in self._data:
            del self._data[dev_key]
            self.schedule_save()
