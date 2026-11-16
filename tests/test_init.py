"""Setup, entities, events and the config flow."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.anm_avertizari.const import (
    CONF_COUNTY,
    CONF_LOCALITY,
    CONF_LOCATION,
    DOMAIN,
    EVENT_NEW_WARNING,
    URL_GENERAL,
    URL_NOWCASTING,
)

NOW = "2026-11-16 12:00:00+00:00"  # 14:00 in Bucharest


def entry_for(county: str, locality: str = "", lat=45.3, lon=22.0) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=county,
        unique_id=f"{county}_{locality}",
        data={
            CONF_COUNTY: county,
            CONF_LOCALITY: locality,
            CONF_LOCATION: {"latitude": lat, "longitude": lon},
        },
    )


@pytest.fixture
def mock_anm(aioclient_mock, general_xml, nowcasting_xml):
    aioclient_mock.get(URL_GENERAL, text=general_xml)
    aioclient_mock.get(URL_NOWCASTING, text=nowcasting_xml)
    return aioclient_mock


@pytest.mark.freeze_time(NOW)
async def test_caras_severin_active_and_next(hass: HomeAssistant, mock_anm) -> None:
    entry = entry_for("CS")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.anm_caras_severin_active_code")
    assert state.state == "galben"
    assert state.attributes["titlu"] == "Atenționare cod galben: intensificări ale vântului"
    assert state.attributes["sfarsit"] == "2026-11-16T20:00:00+02:00"
    assert hass.states.get("binary_sensor.anm_caras_severin_wind").state == "on"
    assert hass.states.get("binary_sensor.anm_caras_severin_snow").state == "off"
    # The mountain warning for tomorrow is not for a point in the lowland.
    assert hass.states.get("sensor.anm_caras_severin_next_code").state == "verde"
    assert hass.states.get("sensor.anm_caras_severin_nowcasting").state == "verde"


@pytest.mark.freeze_time(NOW)
async def test_sibiu_nowcasting_for_the_locality(hass: HomeAssistant, mock_anm) -> None:
    entry = entry_for("SB", "Avrig", lat=45.56, lon=24.25)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    now = hass.states.get("sensor.anm_sibiu_avrig_nowcasting")
    assert now.state == "galben"
    assert "Avrig" in now.attributes["localitati"]
    assert hass.states.get("sensor.anm_sibiu_avrig_active_code").state == "galben"
    nxt = hass.states.get("sensor.anm_sibiu_avrig_next_code")
    assert nxt.state == "galben"
    assert nxt.attributes["inceput"] == "2026-11-17T06:00:00+02:00"


async def test_new_warning_fires_event(
    hass: HomeAssistant, aioclient_mock, general_xml, nowcasting_xml, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(NOW)
    aioclient_mock.get(URL_GENERAL, text=general_xml)
    aioclient_mock.get(URL_NOWCASTING, text="<avertizariNowcasting/>")
    entry = entry_for("SB")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    events = []
    hass.bus.async_listen(EVENT_NEW_WARNING, events.append)
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL_GENERAL, text=general_xml)
    aioclient_mock.get(URL_NOWCASTING, text=nowcasting_xml)
    freezer.tick(timedelta(minutes=3))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["sursa"] == "nowcasting"
    assert events[0].data["judet"] == "SB"
    event_state = hass.states.get("event.anm_sibiu_new_warning")
    assert event_state.attributes["event_type"] == "nowcasting"
    # The general file is not downloaded again within 10 minutes.
    assert [str(call[1]) for call in aioclient_mock.mock_calls] == [URL_NOWCASTING]


async def test_setup_fails_when_anm_is_down(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(URL_GENERAL, status=500)
    aioclient_mock.get(URL_NOWCASTING, status=500)
    entry = entry_for("SM")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.SETUP_RETRY


async def test_config_flow(hass: HomeAssistant, mock_anm) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    user_input = {
        CONF_COUNTY: "SM",
        CONF_LOCALITY: " Carei ",
        CONF_LOCATION: {"latitude": 47.68, "longitude": 22.47},
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Satu Mare (Carei)"
    assert result["data"][CONF_LOCALITY] == "Carei"
    await hass.async_block_till_done()

    again = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    again = await hass.config_entries.flow.async_configure(again["flow_id"], user_input)
    assert again["type"] is FlowResultType.ABORT

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    opts = await hass.config_entries.options.async_init(entry.entry_id)
    opts = await hass.config_entries.options.async_configure(
        opts["flow_id"],
        {CONF_LOCALITY: "", CONF_LOCATION: {"latitude": 47.79, "longitude": 22.89}},
    )
    assert opts["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_LOCALITY] == ""
