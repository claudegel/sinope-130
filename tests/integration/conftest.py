"""Fixtures for the neviweb130 tests."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.neviweb130.const import DOMAIN

from .fake_neviweb import FakeNeviweb, FakeSession, light

COMPONENT = "custom_components.neviweb130"

# The hourly statistics timer is still running at the end of these tests.
STATS_TIMER_LEFT = pytest.mark.parametrize("expected_lingering_timers", [True])


@pytest.fixture(autouse=True)
async def _home_assistant(hass: HomeAssistant, enable_custom_integrations: None) -> None:
    """Load what the integration expects from Home Assistant."""
    assert await async_setup_component(hass, "persistent_notification", {})


@pytest.fixture(autouse=True)
def neviweb() -> Generator[FakeNeviweb]:
    """Replace Neviweb, and disable the update check and the log file."""
    fake = FakeNeviweb()
    fake.add_account("one@example.com", 1, [light(101, "Kitchen")])
    fake.add_account("two@example.com", 2, [light(202, "Garage")])

    with (
        patch(f"{COMPONENT}.session_manager.aiohttp.ClientSession", lambda **kwargs: FakeSession(fake)),
        patch(f"{COMPONENT}.update.Neviweb130UpdateEntity.async_check_for_updates"),
        patch(f"{COMPONENT}.setup_logger"),
        patch(f"{COMPONENT}.update_logger_config"),
    ):
        yield fake


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a config entry for the first account."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="one@example.com",
        data={"username": "one@example.com", "password": "secret", "prefix": "default"},
        options={"update_method": "neviweb130"},
    )
    entry.add_to_hass(hass)
    return entry
