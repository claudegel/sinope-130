"""Persistent storage manager for Neviweb130 device energy statistics."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import aiofiles
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

DEVICE_STATS_STORE_VERSION = 2
DEVICE_STATS_STORE_KEY = f"{DOMAIN}_device_stats"

# Units saved by the former versions, and the options of the select today
FORMER_FLOW_UNITS = {"L": "liter", "m³": "cubic_meter"}


def default_device_stats(
    total_kwh_count: float | None = None,
    marker: str | None = None,
) -> dict[str, Any]:
    """Return normalized V2 energy stats structure for a single device.

    The values are None (unknown) until the first update: 0 would mean that nothing was used.
    """
    return {
        "marker": marker,
        "total_kwh_count": None if total_kwh_count is None else round(float(total_kwh_count), 3),
        "monthly_kwh_count": None,
        "daily_kwh_count": None,
        "hourly_kwh_count": None,
        "month_kwh": None,
        "today_kwh": None,
        "hour_kwh": None,
        "flow_unit": "liter",
    }


class NeviwebDeviceStatsStore:
    """Manage persistent energy statistics in HA Store with V1 migration."""

    def __init__(self, hass: HomeAssistant, conf_dir: str | None = None) -> None:
        self.hass = hass
        self._conf_dir = conf_dir or hass.config.path(".storage")
        self._store: Store[dict[str, dict[str, Any]]] = Store(hass, DEVICE_STATS_STORE_VERSION, DEVICE_STATS_STORE_KEY)
        self._data: dict[str, dict[str, Any]] = {}

    @property
    def devices(self) -> dict[str, dict[str, Any]]:
        """Return all stored device stats."""
        return self._data

    def set_device_flow_unit(self, device_id: str | int, unit: str) -> None:
        """Persist the user's preferred flow unit ('liter' or 'cubic_meter') for a valve."""
        stats = self.get_device(device_id, create=True)
        stats["flow_unit"] = unit
        self.schedule_save()

    async def async_load(self) -> dict[str, dict[str, Any]]:
        """Load stats from HA Store, migrating legacy neviweb130.json if present."""
        stored = await self._store.async_load()
        if stored and isinstance(stored, dict):
            self._data = stored
            for stats in stored.values():
                unit = stats.get("flow_unit") or "liter"
                stats["flow_unit"] = FORMER_FLOW_UNITS.get(unit, unit)
                if stats.get("marker") is None:  # never updated: its zeros are former default values
                    stats.update({k: None for k, v in stats.items() if k.endswith(("_kwh", "_kwh_count")) and v == 0})
            _LOGGER.debug("Loaded %d devices energy stats from HA Store", len(self._data))
            return self._data

        legacy_file = os.path.join(self._conf_dir, "neviweb130.json")
        if os.path.exists(legacy_file):
            await self._async_migrate_legacy(legacy_file)

        return self._data

    async def _async_migrate_legacy(self, legacy_file: str) -> None:
        """Migrate V1 NDJSON lines [device_id, total_kwh, marker] into V2 HA Store."""
        migrated: dict[str, dict[str, Any]] = {}
        try:
            async with aiofiles.open(legacy_file, "r", encoding="utf-8") as f:
                async for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    raw = json.loads(line)
                    if isinstance(raw, list) and len(raw) >= 3:
                        dev_key = str(raw[0])
                        try:
                            total = float(raw[1]) if raw[1] is not None else 0.0
                        except (TypeError, ValueError):
                            total = 0.0

                        # Ignorer les entrées vides de la V1 (appareils sans statistiques comme VA4200WZ)
                        if total == 0.0 and raw[2] is None:
                            continue

                        migrated[dev_key] = default_device_stats(
                            total_kwh_count=total,
                            marker=None,
                        )

            if migrated:
                self._data = migrated
                await self.async_save_now()
                _LOGGER.info(
                    "Migrated %d devices from %s to HA Store (%s)",
                    len(migrated),
                    legacy_file,
                    DEVICE_STATS_STORE_KEY,
                )

            backup_file = f"{legacy_file}.v1.bak"
            await self.hass.async_add_executor_job(os.replace, legacy_file, backup_file)

        except Exception:
            _LOGGER.exception("Failed to migrate legacy stats file %s", legacy_file)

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
