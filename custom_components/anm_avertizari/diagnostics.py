"""Diagnostics: what was downloaded and what matched."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import AnmConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AnmConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    state = coordinator.data
    lat, lon = coordinator.location
    return {
        "county": coordinator.county,
        "locality": coordinator.locality,
        # Rounded: enough to tell which zone matched, not the exact house.
        "location": [round(lat, 2), round(lon, 2)] if lat is not None and lon is not None else None,
        "level_now": state.level_now,
        "level_next": state.level_next,
        "matches": [m.as_dict() for m in state.matches],
        "source": coordinator.diagnostics(),
    }
