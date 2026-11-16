"""ANM Avertizări: Romanian weather warnings (ANM / meteoromania.ro) for Home Assistant."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .coordinator import AnmConfigEntry, AnmCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: AnmConfigEntry) -> bool:
    """Set up one place."""
    coordinator = AnmCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AnmConfigEntry) -> bool:
    """Unload a place."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: AnmConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
