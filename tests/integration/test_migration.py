"""Test the migration of the V1 entities."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.neviweb130.const import DOMAIN


@pytest.mark.parametrize("unique_id", ["101", "1_101"])
async def test_device_entity(hass: HomeAssistant, entry: MockConfigEntry, unique_id: str) -> None:
    """A V1 entity keeps its entity_id, and its area moves to the device."""
    registry = er.async_get(hass)
    area = ar.async_get(hass).async_create("Kitchen")
    legacy = registry.async_get_or_create("light", DOMAIN, unique_id, suggested_object_id="my_light")
    registry.async_update_entity(legacy.entity_id, area_id=area.id)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    (light,) = (e for e in er.async_entries_for_config_entry(registry, entry.entry_id) if e.domain == "light")
    assert light.entity_id == "light.my_light"
    assert light.unique_id == f"{entry.entry_id}_101"
    assert hass.states.get("light.my_light").state == "on"

    assert light.device_id is not None
    device = dr.async_get(hass).async_get(light.device_id)
    assert device is not None
    assert device.identifiers == {(DOMAIN, "101")}
    assert device.area_id == area.id


async def test_duplicate_removed(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """The V1 entity replaces the one that an earlier V2 start created."""
    registry = er.async_get(hass)
    registry.async_get_or_create("light", DOMAIN, "101", suggested_object_id="my_light")
    duplicate = registry.async_get_or_create(
        "light", DOMAIN, f"{entry.entry_id}_101", suggested_object_id="my_light", config_entry=entry
    )
    assert duplicate.entity_id == "light.my_light_2"

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get_entity_id("light", DOMAIN, f"{entry.entry_id}_101") == "light.my_light"
    assert registry.async_get("light.my_light_2") is None


@pytest.mark.parametrize("unique_id", ["202", "2_202"])
async def test_other_account_untouched(hass: HomeAssistant, entry: MockConfigEntry, unique_id: str) -> None:
    """An entity of another account is left alone."""
    registry = er.async_get(hass)
    other = registry.async_get_or_create("light", DOMAIN, unique_id)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get(other.entity_id) == other


@pytest.mark.parametrize(
    ("domain", "unique_id"),
    [("sensor", "neviweb130_daily_requests"), ("update", "neviweb130_update")],
)
async def test_global_entity(hass: HomeAssistant, entry: MockConfigEntry, domain: str, unique_id: str) -> None:
    """The V1 entities that belong to no device keep their entity_id."""
    registry = er.async_get(hass)
    legacy = registry.async_get_or_create(domain, DOMAIN, unique_id, suggested_object_id="my_entity")

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    migrated = registry.async_get(legacy.entity_id)
    assert migrated is not None
    assert migrated.config_entry_id == entry.entry_id
    assert migrated.unique_id != unique_id
    assert hass.states.get(legacy.entity_id).state != "unavailable"
