"""Polls meteoromania.ro and works out what applies to the configured place."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COUNTY,
    CONF_LOCALITY,
    CONF_LOCATION,
    DOMAIN,
    EVENT_NEW_WARNING,
    GENERAL_INTERVAL,
    LEVEL_GREEN,
    LEVELS,
    PHENOMENA,
    SCAN_INTERVAL,
    URL_GENERAL,
    URL_NOWCASTING,
)
from .parser import (
    GeneralWarning,
    Match,
    NowcastWarning,
    match_general,
    match_nowcasting,
    max_level,
    parse_general,
    parse_nowcasting,
)

_LOGGER = logging.getLogger(__name__)
TZ = ZoneInfo("Europe/Bucharest")
_HEADERS = {"User-Agent": "HomeAssistant-ANM-Avertizari (+https://github.com/RazvanR1)"}


@dataclass
class PlaceState:
    """Everything the entities need, computed once per update."""

    matches: list[Match] = field(default_factory=list)
    active: list[Match] = field(default_factory=list)
    upcoming: list[Match] = field(default_factory=list)
    nowcasting: list[Match] = field(default_factory=list)
    level_now: str = LEVEL_GREEN
    level_next: str = LEVEL_GREEN
    level_nowcasting: str = LEVEL_GREEN
    phenomena: dict[str, list[Match]] = field(default_factory=dict)
    general_updated: datetime | None = None
    nowcasting_updated: datetime | None = None


type AnmConfigEntry = ConfigEntry[AnmCoordinator]


class AnmCoordinator(DataUpdateCoordinator[PlaceState]):
    """One per configured place."""

    config_entry: AnmConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AnmConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=SCAN_INTERVAL,
        )
        self._session = async_get_clientsession(hass)
        self._general: list[GeneralWarning] = []
        self._nowcasting: list[NowcastWarning] = []
        self._general_at: datetime | None = None
        self._nowcasting_at: datetime | None = None
        self._seen: set[str] | None = None  # None until the first update, so old warnings stay quiet
        self.new_warning_listeners: list[Callable[[Match], None]] = []

    @property
    def county(self) -> str:
        return self.config_entry.data[CONF_COUNTY]

    @property
    def locality(self) -> str | None:
        opts = {**self.config_entry.data, **self.config_entry.options}
        return (opts.get(CONF_LOCALITY) or "").strip() or None

    @property
    def location(self) -> tuple[float | None, float | None]:
        opts = {**self.config_entry.data, **self.config_entry.options}
        loc = opts.get(CONF_LOCATION) or {}
        lat, lon = loc.get("latitude"), loc.get("longitude")
        if lat is None or lon is None:
            lat, lon = self.hass.config.latitude, self.hass.config.longitude
        return lat, lon

    async def _fetch(self, url: str) -> str:
        async with asyncio.timeout(30):
            resp = await self._session.get(url, headers=_HEADERS)
            resp.raise_for_status()
            return await resp.text()

    async def _async_update_data(self) -> PlaceState:
        now = dt_util.now()
        errors = []

        if self._general_at is None or now - self._general_at >= GENERAL_INTERVAL:
            try:
                self._general = parse_general(await self._fetch(URL_GENERAL), TZ)
                self._general_at = now
            except (aiohttp.ClientError, TimeoutError, ValueError, SyntaxError) as err:
                errors.append(f"general: {err}")
        try:
            self._nowcasting = parse_nowcasting(await self._fetch(URL_NOWCASTING), TZ)
            self._nowcasting_at = now
        except (aiohttp.ClientError, TimeoutError, ValueError, SyntaxError) as err:
            errors.append(f"nowcasting: {err}")

        if errors:
            if self._general_at is None and self._nowcasting_at is None:
                raise UpdateFailed("; ".join(errors))
            _LOGGER.warning("ANM: could not refresh %s; keeping the last data", ", ".join(errors))

        state = self._build_state(now)
        self._fire_new(state)
        return state

    def _build_state(self, now: datetime) -> PlaceState:
        lat, lon = self.location
        general = [m for w in self._general if (m := match_general(w, self.county, lat, lon))]
        nowcast = [m for w in self._nowcasting if (m := match_nowcasting(w, self.county, self.locality))]
        matches = [m for m in general + nowcast if m.end is None or m.end > now]
        active = [m for m in matches if m.is_active(now)]
        upcoming = sorted((m for m in matches if m.is_upcoming(now)), key=lambda m: m.start)
        by_level = lambda m: (-LEVELS.index(m.level), m.start or now)  # noqa: E731
        active.sort(key=by_level)
        phenomena = {
            key: [m for m in active if key in m.phenomena] for key in PHENOMENA
        }
        return PlaceState(
            matches=matches,
            active=active,
            upcoming=upcoming,
            nowcasting=[m for m in active if m.source == "nowcasting"],
            level_now=max_level(*(m.level for m in active)),
            level_next=max_level(*(m.level for m in upcoming)),
            level_nowcasting=max_level(*(m.level for m in active if m.source == "nowcasting")),
            phenomena=phenomena,
            general_updated=self._general_at,
            nowcasting_updated=self._nowcasting_at,
        )

    def _fire_new(self, state: PlaceState) -> None:
        ids = {m.uid for m in state.matches}
        if self._seen is None:
            self._seen = ids
            return
        for match in state.matches:
            if match.uid in self._seen:
                continue
            data = {
                "config_entry_id": self.config_entry.entry_id,
                "judet": self.county,
                "localitate": self.locality,
                **match.as_dict(),
            }
            self.hass.bus.async_fire(EVENT_NEW_WARNING, data)
            for listener in list(self.new_warning_listeners):
                listener(match)
        self._seen |= ids

    def diagnostics(self) -> dict:
        return {
            "general_count": len(self._general),
            "nowcasting_count": len(self._nowcasting),
            "general_updated": self._general_at.isoformat() if self._general_at else None,
            "nowcasting_updated": self._nowcasting_at.isoformat() if self._nowcasting_at else None,
            "general": [
                {
                    "uid": w.uid,
                    "type": w.type_name,
                    "level": w.level,
                    "interval": w.interval,
                    "sections": [
                        (s.kind, s.level, str(s.start), str(s.end), s.zones) for s in w.sections
                    ],
                    "areas": [(a.code, a.flag) for a in w.areas if a.flag],
                }
                for w in self._general
            ],
            "nowcasting": [
                {"uid": w.uid, "level": w.level, "start": str(w.start), "end": str(w.end),
                 "localities": w.localities}
                for w in self._nowcasting
            ],
        }
