"""Config flow: pick the county, optionally a locality and the exact location."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_COUNTY, CONF_LOCALITY, CONF_LOCATION, COUNTIES, DOMAIN

_COUNTY_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[
            selector.SelectOptionDict(value=code, label=name)
            for code, name in sorted(COUNTIES.items(), key=lambda kv: kv[1])
        ],
        mode=selector.SelectSelectorMode.DROPDOWN,
        sort=False,
    )
)


def _place_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Optional(
            CONF_LOCALITY, description={"suggested_value": defaults.get(CONF_LOCALITY)}
        ): selector.TextSelector(),
        vol.Required(CONF_LOCATION, default=defaults[CONF_LOCATION]): selector.LocationSelector(
            selector.LocationSelectorConfig(radius=False)
        ),
    }


def _clean(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    out[CONF_LOCALITY] = (out.get(CONF_LOCALITY) or "").strip()
    loc = out.get(CONF_LOCATION) or {}
    out[CONF_LOCATION] = {"latitude": loc.get("latitude"), "longitude": loc.get("longitude")}
    return out


class AnmConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry per place (county + locality)."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            data = _clean(user_input)
            await self.async_set_unique_id(
                f"{data[CONF_COUNTY]}_{data[CONF_LOCALITY].lower()}".rstrip("_")
            )
            self._abort_if_unique_id_configured()
            title = COUNTIES[data[CONF_COUNTY]]
            if data[CONF_LOCALITY]:
                title = f"{title} ({data[CONF_LOCALITY]})"
            return self.async_create_entry(title=title, data=data)

        defaults = {
            CONF_LOCATION: {
                "latitude": self.hass.config.latitude,
                "longitude": self.hass.config.longitude,
            }
        }
        schema = vol.Schema(
            {vol.Required(CONF_COUNTY): _COUNTY_SELECTOR, **_place_schema(defaults)}
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AnmOptionsFlow()


class AnmOptionsFlow(OptionsFlow):
    """Change the locality filter or the location used for mountain zones."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=_clean(user_input))
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(_place_schema(current))
        )
