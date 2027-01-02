"""Test the import of the V1 configuration from configuration.yaml."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.neviweb130.const import DOMAIN

from .conftest import STATS_TIMER_LEFT

ONE = {"username": "one@example.com", "password": "secret"}
TWO = {"username": "two@example.com", "password": "secret"}


async def setup_yaml(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Start the integration with a YAML configuration."""
    result = await async_setup_component(hass, DOMAIN, {DOMAIN: config})
    await hass.async_block_till_done()
    return result


async def test_single_account(hass: HomeAssistant) -> None:
    """The V1 single account format creates one entry with its settings."""
    assert await setup_yaml(hass, {**ONE, "network": "Home", "scan_interval": 360, "homekit_mode": True})

    (entry,) = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.unique_id == "one@example.com"
    assert entry.data["network"] == "Home"
    assert entry.data["prefix"] == "default"
    assert entry.data["scan_interval"] == 360
    assert entry.data["homekit_mode"] is True


@STATS_TIMER_LEFT
async def test_multiple_accounts(hass: HomeAssistant) -> None:
    """The V1 accounts format creates one entry per account."""
    assert await setup_yaml(hass, {"accounts": [{**ONE, "prefix": "house"}, {**TWO, "prefix": "cottage"}]})

    entries = hass.config_entries.async_entries(DOMAIN)
    assert {e.unique_id: e.data["prefix"] for e in entries} == {
        "one@example.com": "house",
        "two@example.com": "cottage",
    }
    assert all(e.state is ConfigEntryState.LOADED for e in entries)


@pytest.mark.parametrize(
    "accounts",
    [
        pytest.param([ONE, ONE], id="same account"),
        pytest.param([{**ONE, "prefix": "house"}, {**TWO, "prefix": "house"}], id="same prefix"),
    ],
)
async def test_duplicates_refused(hass: HomeAssistant, accounts: list[dict[str, str]]) -> None:
    """Nothing is imported when an account or a prefix is there twice."""
    assert not await setup_yaml(hass, {"accounts": accounts})
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_already_imported(hass: HomeAssistant) -> None:
    """The next start with the same YAML doesn't create another entry."""
    assert await setup_yaml(hass, ONE)
    (entry,) = hass.config_entries.async_entries(DOMAIN)

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "import"}, data=dict(entry.data))
    assert result["type"] == "abort"
    assert hass.config_entries.async_entries(DOMAIN) == [entry]
