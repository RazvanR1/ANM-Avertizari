"""Base entity for ANM Avertizări."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import COUNTIES, DOMAIN
from .coordinator import AnmCoordinator


class AnmEntity(CoordinatorEntity[AnmCoordinator]):
    """Common bits: one device per configured place."""

    _attr_has_entity_name = True
    _attr_attribution = "Date: Administrația Națională de Meteorologie (meteoromania.ro)"

    def __init__(self, coordinator: AnmCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        place = COUNTIES.get(coordinator.county, coordinator.county)
        if coordinator.locality:
            place = f"{place} ({coordinator.locality})"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"ANM {place}",
            manufacturer="Administrația Națională de Meteorologie",
            model="Avertizări meteo",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.meteoromania.ro/avertizari/",
        )
