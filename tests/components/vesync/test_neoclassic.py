"""Tests for the Levoit NeoClassic 650S humidifier."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from homeassistant.components.humidifier import (
    DOMAIN as HUMIDIFIER_DOMAIN,
    HumidifierAction,
    HumidifierEntityStateAttribute,
    HumidifierService,
    HumidifierServiceArgument,
)
from homeassistant.components.light import (
    DOMAIN as LIGHT_DOMAIN,
    ColorMode,
    LightEntityStateAttribute,
    LightService,
    LightServiceArgument,
)
from homeassistant.components.number import (
    DOMAIN as NUMBER_DOMAIN,
    NumberService,
    NumberServiceArgument,
)
from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
    SelectEntityCapabilityAttribute,
    SelectService,
    SelectServiceArgument,
)
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN, SwitchService
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from .common import mock_devices_response
from custom_components.vesync.const import UPDATE_INTERVAL

DEVICE = "NeoClassic 650S"
HUMIDIFIER = "humidifier.neoclassic_650s"
NIGHT_LIGHT = "light.neoclassic_650s_night_light"
AUTO_PREFERENCE = "select.neoclassic_650s_auto_mode_preference"
NIGHT_LIGHT_LEVEL = "select.neoclassic_650s_night_light_level"
DISPLAY = "switch.neoclassic_650s_display"
AUTO_STOP = "switch.neoclassic_650s_auto_off"
MIST_LEVEL = "number.neoclassic_650s_mist_level"
HUMIDITY = "sensor.neoclassic_650s_humidity"
TEMPERATURE = "sensor.neoclassic_650s_temperature"
CURRENT_MIST_LEVEL = "sensor.neoclassic_650s_current_mist_level"
TIMER_END = "sensor.neoclassic_650s_timer_end"
WATER_EMPTY = "binary_sensor.neoclassic_650s_low_water"
TANK_LIFTED = "binary_sensor.neoclassic_650s_water_tank_lifted"


async def _setup(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    details: dict[str, Any] | None = None,
) -> None:
    """Set up the integration with only the NeoClassic 650S."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    mock_devices_response(aioclient_mock, DEVICE, details)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.mock_calls.clear()


def _sent_commands(aioclient_mock: AiohttpClientMocker) -> list[tuple[str, dict]]:
    """Return the bypassV2 method and data of each request sent to the device."""
    return [
        (call[2]["payload"]["method"], call[2]["payload"]["data"])
        for call in aioclient_mock.mock_calls
        if str(call[1]).endswith("/cloud/v2/deviceManaged/bypassV2")
        and call[2]["payload"]["method"] != "getHumidifierStatus"
    ]


async def test_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Every 650S feature is exposed with the state the device reports."""
    await _setup(hass, config_entry, aioclient_mock)

    humidifier = hass.states.get(HUMIDIFIER)
    assert humidifier.state == STATE_ON
    assert humidifier.attributes[HumidifierEntityStateAttribute.MODE] == "auto"
    assert humidifier.attributes["available_modes"] == [
        "auto",
        "normal",
        "sleep",
    ]
    assert humidifier.attributes[HumidifierEntityStateAttribute.HUMIDITY] == 55
    assert humidifier.attributes[HumidifierEntityStateAttribute.CURRENT_HUMIDITY] == 42
    assert humidifier.attributes["min_humidity"] == 20
    assert humidifier.attributes["max_humidity"] == 90
    assert (
        humidifier.attributes[HumidifierEntityStateAttribute.ACTION]
        == HumidifierAction.HUMIDIFYING
    )

    light = hass.states.get(NIGHT_LIGHT)
    assert light.state == STATE_ON
    assert (
        light.attributes[LightEntityStateAttribute.COLOR_MODE] == ColorMode.COLOR_TEMP
    )
    assert light.attributes[LightEntityStateAttribute.BRIGHTNESS] == 255
    assert light.attributes[LightEntityStateAttribute.COLOR_TEMP_KELVIN] == 3400
    assert light.attributes["min_color_temp_kelvin"] == 1700
    assert light.attributes["max_color_temp_kelvin"] == 5500

    preference = hass.states.get(AUTO_PREFERENCE)
    assert preference.state == "turbo"
    assert preference.attributes[SelectEntityCapabilityAttribute.OPTIONS] == [
        "smart",
        "turbo",
        "moderate",
        "gentle",
    ]
    # The white night light replaces the off/dim/bright select
    assert hass.states.get(NIGHT_LIGHT_LEVEL) is None

    assert hass.states.get(DISPLAY).state == STATE_ON
    assert hass.states.get(AUTO_STOP).state == STATE_ON
    assert hass.states.get(MIST_LEVEL).state == "3"
    # The set level is 3, the unit is misting at 2
    assert hass.states.get(CURRENT_MIST_LEVEL).state == "2"
    assert hass.states.get(TIMER_END).state == STATE_UNKNOWN
    assert hass.states.get(HUMIDITY).state == "42"
    assert hass.states.get(TEMPERATURE).state == "80.0"
    assert hass.states.get(WATER_EMPTY).state == STATE_OFF
    assert hass.states.get(TANK_LIFTED).state == STATE_OFF


@pytest.mark.parametrize(
    ("service_data", "expected"),
    [
        (
            {
                LightServiceArgument.COLOR_TEMP_KELVIN: 2700,
                LightServiceArgument.BRIGHTNESS: 128,
            },
            {"nightLightSwitch": 1, "brightness": 50, "colorTemperature": 2700},
        ),
        (
            {LightServiceArgument.COLOR_TEMP_KELVIN: 9000},
            {"nightLightSwitch": 1, "brightness": 100, "colorTemperature": 5500},
        ),
        (
            {LightServiceArgument.BRIGHTNESS: 64},
            {"brightness": 25, "nightLightSwitch": 1},
        ),
        ({}, {"nightLightSwitch": 1, "brightness": 100}),
    ],
)
async def test_night_light_turn_on(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    service_data: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    """Turning the night light on sends one setLightStatus call."""
    await _setup(hass, config_entry, aioclient_mock)

    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_ON,
        {TargetKey.ENTITY_ID: NIGHT_LIGHT, **service_data},
        blocking=True,
    )

    assert _sent_commands(aioclient_mock) == [("setLightStatus", expected)]
    assert hass.states.get(NIGHT_LIGHT).state == STATE_ON


async def test_night_light_off_survives_stale_status(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A poll that still reports the old state does not turn the light back on."""
    await _setup(hass, config_entry, aioclient_mock)

    await hass.services.async_call(
        LIGHT_DOMAIN,
        LightService.TURN_OFF,
        {TargetKey.ENTITY_ID: NIGHT_LIGHT},
        blocking=True,
    )
    assert _sent_commands(aioclient_mock) == [
        ("setLightStatus", {"nightLightSwitch": 0, "brightness": 100})
    ]
    assert hass.states.get(NIGHT_LIGHT).state == STATE_OFF

    # The mocked cloud status still says the light is on
    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(NIGHT_LIGHT).state == STATE_OFF


async def test_auto_preference(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Choosing a preference switches the humidifier to auto with it."""
    await _setup(hass, config_entry, aioclient_mock, {"workMode": "manual"})
    assert hass.states.get(HUMIDIFIER).attributes["mode"] == "normal"

    await hass.services.async_call(
        SELECT_DOMAIN,
        SelectService.SELECT_OPTION,
        {TargetKey.ENTITY_ID: AUTO_PREFERENCE, SelectServiceArgument.OPTION: "gentle"},
        blocking=True,
    )

    assert _sent_commands(aioclient_mock) == [
        ("setHumidityMode", {"workMode": "autoPro", "autoPreference": 7})
    ]
    assert hass.states.get(AUTO_PREFERENCE).state == "gentle"

    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(AUTO_PREFERENCE).state == "gentle"
    assert hass.states.get(HUMIDIFIER).attributes["mode"] == "auto"


async def test_humidifier_controls(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Power, mode, target humidity and mist level use the 650S calls."""
    await _setup(hass, config_entry, aioclient_mock)

    await hass.services.async_call(
        HUMIDIFIER_DOMAIN,
        HumidifierService.SET_MODE,
        {TargetKey.ENTITY_ID: HUMIDIFIER, HumidifierServiceArgument.MODE: "sleep"},
        blocking=True,
    )
    await hass.services.async_call(
        HUMIDIFIER_DOMAIN,
        HumidifierService.SET_HUMIDITY,
        {TargetKey.ENTITY_ID: HUMIDIFIER, HumidifierServiceArgument.HUMIDITY: 65},
        blocking=True,
    )
    await hass.services.async_call(
        NUMBER_DOMAIN,
        NumberService.SET_VALUE,
        {TargetKey.ENTITY_ID: MIST_LEVEL, NumberServiceArgument.VALUE: 5},
        blocking=True,
    )
    await hass.services.async_call(
        HUMIDIFIER_DOMAIN,
        HumidifierService.TURN_OFF,
        {TargetKey.ENTITY_ID: HUMIDIFIER},
        blocking=True,
    )

    assert _sent_commands(aioclient_mock) == [
        ("setHumidityMode", {"workMode": "sleep"}),
        ("setTargetHumidity", {"targetHumidity": 65}),
        ("setVirtualLevel", {"levelIdx": 0, "virtualLevel": 5, "levelType": "mist"}),
        ("setSwitch", {"powerSwitch": 0, "switchIdx": 0}),
    ]

    # The cloud still reports the old values; the new ones stay
    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    humidifier = hass.states.get(HUMIDIFIER)
    assert humidifier.state == STATE_OFF
    assert humidifier.attributes[HumidifierEntityStateAttribute.MODE] == "sleep"
    assert humidifier.attributes[HumidifierEntityStateAttribute.HUMIDITY] == 65
    assert (
        humidifier.attributes[HumidifierEntityStateAttribute.ACTION]
        == HumidifierAction.OFF
    )
    assert hass.states.get(MIST_LEVEL).state == "5"


async def test_display_and_auto_stop(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The display and auto stop switches use the 650S calls."""
    await _setup(hass, config_entry, aioclient_mock)

    await hass.services.async_call(
        SWITCH_DOMAIN,
        SwitchService.TURN_OFF,
        {TargetKey.ENTITY_ID: DISPLAY},
        blocking=True,
    )
    await hass.services.async_call(
        SWITCH_DOMAIN,
        SwitchService.TURN_OFF,
        {TargetKey.ENTITY_ID: AUTO_STOP},
        blocking=True,
    )

    assert _sent_commands(aioclient_mock) == [
        ("setDisplay", {"screenSwitch": 0}),
        ("setAutoStopSwitch", {"autoStopSwitch": 0}),
    ]
    assert hass.states.get(DISPLAY).state == STATE_OFF
    assert hass.states.get(AUTO_STOP).state == STATE_OFF


async def test_display_needs_power(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The display cannot change while the unit is off, so nothing is sent."""
    await _setup(hass, config_entry, aioclient_mock, {"powerSwitch": 0})

    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SwitchService.TURN_OFF,
            {TargetKey.ENTITY_ID: DISPLAY},
            blocking=True,
        )

    assert err.value.translation_key == "display_requires_power"
    assert _sent_commands(aioclient_mock) == []


@pytest.mark.parametrize(
    ("details", "expected"),
    [
        pytest.param({"powerSwitch": 0}, HumidifierAction.OFF, id="off"),
        pytest.param({"waterLacksState": 1}, HumidifierAction.IDLE, id="no_water"),
        pytest.param({"waterTankLifted": 1}, HumidifierAction.IDLE, id="tank_lifted"),
        pytest.param({"autoStopState": 1}, HumidifierAction.IDLE, id="target_reached"),
        pytest.param(
            {"powerSwitch": 0, "waterLacksState": 1},
            HumidifierAction.OFF,
            id="off_without_water",
        ),
    ],
)
async def test_humidifier_action(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    details: dict[str, Any],
    expected: HumidifierAction,
) -> None:
    """The humidifier reports idle while on but not misting."""
    await _setup(hass, config_entry, aioclient_mock, details)

    humidifier = hass.states.get(HUMIDIFIER)
    assert humidifier.attributes[HumidifierEntityStateAttribute.ACTION] == expected


@pytest.mark.freeze_time("2026-12-10 12:00:00+00:00")
async def test_timer_end(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The timer end follows the remaining time the device reports."""
    await _setup(hass, config_entry, aioclient_mock, {"timerRemain": 3600})
    assert hass.states.get(TIMER_END).state == "2026-12-10T13:00:00+00:00"

    async def refresh(timer_remain: int) -> str:
        """Poll the device once the update interval has passed."""
        aioclient_mock.clear_requests()
        mock_devices_response(aioclient_mock, DEVICE, {"timerRemain": timer_remain})
        freezer.tick(timedelta(seconds=UPDATE_INTERVAL + 1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        return hass.states.get(TIMER_END).state

    # Counting down with the clock keeps the end time
    assert await refresh(3600 - UPDATE_INTERVAL - 1) == "2026-12-10T13:00:00+00:00"
    # A cloud status that lags a poll behind stays within the variance
    assert await refresh(3600 - UPDATE_INTERVAL - 1) == "2026-12-10T13:00:00+00:00"
    # Extended in the app: the end time moves
    assert await refresh(7200) == "2026-12-10T14:03:03+00:00"
    # Cancelled in the app
    assert await refresh(0) == STATE_UNKNOWN
