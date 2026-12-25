"""Diagnostics: what was downloaded and what matched."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import AnmConfigEntry

TO_REDACT = {"locality", "location"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AnmConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    state = coordinator.data
    return async_redact_data({
        "county": coordinator.county,
        "locality": coordinator.locality,
        "location": coordinator.location,
        "level_now": state.level_now,
        "level_next": state.level_next,
        "matches": [m.as_dict() for m in state.matches],
        "source": coordinator.diagnostics(),
    }, TO_REDACT)
