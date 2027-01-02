"""Test loading and unloading a config entry."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import STATS_TIMER_LEFT
from .fake_neviweb import FakeNeviweb

LIGHT = "light.neviweb130_light_kitchen"


async def test_load_unload_reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """The entry loads, unloads and reloads, and its entities follow."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(LIGHT).state == "on"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(LIGHT).state == "unavailable"

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(LIGHT).state == "on"


@STATS_TIMER_LEFT
async def test_neviweb_unavailable(hass: HomeAssistant, entry: MockConfigEntry, neviweb: FakeNeviweb) -> None:
    """Home Assistant retries later when Neviweb refuses the connection."""
    neviweb.login_status = 429
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


@STATS_TIMER_LEFT
async def test_bad_password(hass: HomeAssistant, entry: MockConfigEntry, neviweb: FakeNeviweb) -> None:
    """The entry fails when the password is wrong."""
    neviweb.login_error = "USRBADLOGIN"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
