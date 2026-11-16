"""One binary sensor per phenomenon: on while a matching warning for it is active."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PHENOMENA
from .coordinator import AnmConfigEntry
from .entity import AnmEntity
from .parser import max_level

_ICONS = {
    "vant": "mdi:weather-windy",
    "ploi": "mdi:weather-pouring",
    "ninsoare": "mdi:weather-snowy-heavy",
    "polei": "mdi:snowflake-alert",
    "canicula": "mdi:thermometer-high",
    "ger": "mdi:snowflake-thermometer",
    "ceata": "mdi:weather-fog",
    "furtuna": "mdi:weather-lightning-rainy",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(AnmPhenomenonSensor(coordinator, key) for key in PHENOMENA)


class AnmPhenomenonSensor(AnmEntity, BinarySensorEntity):
    """On while a code for this phenomenon is active here."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_icon = _ICONS[key]

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.phenomena.get(self._key))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        matches = self.coordinator.data.phenomena.get(self._key, [])
        ends = [m.end for m in matches if m.end]
        return {
            "cod": max_level(*(m.level for m in matches)),
            "sfarsit": max(ends).isoformat() if ends else None,
            "nowcasting": any(m.source == "nowcasting" for m in matches),
            "titlu": matches[0].headline if matches else None,
        }
