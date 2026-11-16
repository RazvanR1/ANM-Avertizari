"""Event entity: fires once for every new warning that applies here."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SOURCE_GENERAL, SOURCE_NOWCASTING
from .coordinator import AnmConfigEntry
from .entity import AnmEntity
from .parser import Match


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([AnmNewWarningEvent(entry.runtime_data)])


class AnmNewWarningEvent(AnmEntity, EventEntity):
    """Event types: general (1-3 day warnings) and nowcasting (next hours)."""

    _attr_event_types = [SOURCE_GENERAL, SOURCE_NOWCASTING]
    _attr_icon = "mdi:bell-alert"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "avertizare_noua")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.coordinator.new_warning_listeners.append(self._on_new)
        self.async_on_remove(lambda: self.coordinator.new_warning_listeners.remove(self._on_new))

    @callback
    def _on_new(self, match: Match) -> None:
        self._trigger_event(match.source, match.as_dict())
        self.async_write_ha_state()
