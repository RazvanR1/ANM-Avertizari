"""Fixtures for ANM Avertizări tests."""

from pathlib import Path

import pytest

pytest_plugins = ["pytest_homeassistant_custom_component"]

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture
def general_xml() -> str:
    return (FIXTURES / "avertizari.xml").read_text(encoding="utf-8")


@pytest.fixture
def nowcasting_xml() -> str:
    return (FIXTURES / "nowcasting.xml").read_text(encoding="utf-8")
