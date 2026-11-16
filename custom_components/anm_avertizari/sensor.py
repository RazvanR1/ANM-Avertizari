"""Level sensors: current code, next code, nowcasting code."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import LEVELS
from .coordinator import AnmConfigEntry, PlaceState
from .entity import AnmEntity
from .parser import Match

_ICONS = {
    "verde": "mdi:weather-partly-cloudy",
    "galben": "mdi:alert-circle-outline",
    "portocaliu": "mdi:alert",
    "rosu": "mdi:alert-octagon",
}


@dataclass(frozen=True, kw_only=True)
class AnmSensorDescription(SensorEntityDescription):
    level: Callable[[PlaceState], str]
    matches: Callable[[PlaceState], list[Match]]


SENSORS: tuple[AnmSensorDescription, ...] = (
    AnmSensorDescription(
        key="cod_activ",
        level=lambda s: s.level_now,
        matches=lambda s: s.active,
    ),
    AnmSensorDescription(
        key="cod_urmator",
        level=lambda s: s.level_next,
        matches=lambda s: s.upcoming,
    ),
    AnmSensorDescription(
        key="nowcasting",
        level=lambda s: s.level_nowcasting,
        matches=lambda s: s.nowcasting,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(AnmLevelSensor(coordinator, d) for d in SENSORS)


class AnmLevelSensor(AnmEntity, SensorEntity):
    """Highest code among the matching warnings."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = LEVELS
    entity_description: AnmSensorDescription

    def __init__(self, coordinator, description: AnmSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str:
        return self.entity_description.level(self.coordinator.data)

    @property
    def icon(self) -> str:
        return _ICONS.get(self.native_value, "mdi:alert")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        matches = self.entity_description.matches(self.coordinator.data)
        first = matches[0] if matches else None
        attrs: dict[str, Any] = {
            "titlu": first.headline if first else None,
            "text": first.text if first else None,
            "inceput": first.start.isoformat() if first and first.start else None,
            "sfarsit": first.end.isoformat() if first and first.end else None,
            "fenomene": sorted({p for m in matches for p in m.phenomena}),
            "numar": len(matches),
            "avertizari": [m.as_dict() for m in matches],
        }
        if self.entity_description.key == "nowcasting":
            attrs["localitati"] = sorted({loc for m in matches for loc in m.localities})
        return attrs
