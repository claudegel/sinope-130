"""Shared fixtures."""

import pytest


@pytest.fixture(autouse=True)
def _enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """Use a real recorder with an in-memory database."""


@pytest.fixture
def mock_bluetooth_adapters():
    """Not needed here, and broken with recent versions of habluetooth."""
