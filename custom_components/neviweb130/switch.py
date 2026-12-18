"""
Support for Neviweb switch connected via GT130 Zigbee.
Multi-Controller connected to GT130
model 2180 = Multi controller for sedna valve MC3100ZB

Load controller connected to GT130 or Wi-Fi
Support for Neviweb switch connected via GT130 Zigbee.
model 2506 = load controller device, RM3250ZB, 50A, Zigbee
model 346 = load controller device, RM3250WF, 40A, Wi-Fi
model 2151 = Calypso load controller for water heater, RM3500ZB 20,8A, Zigbee
model 2152 = Calypso load controller for water heater, RM3500WF 20,8A, Wi-Fi
model 339 = Calypso load controller for water heater, RM3510WF 20,8A, Wi-Fi
model 2610 = wall outlet, SP2610ZB
model 2600 = portable plug, SP2600ZB

Multi controller connected to Sedna valve
model 2181 = Multi controller for sedna valve MC3100ZB-VA connected sedna valve

Load controller connected to Sedna valve
model 25062 = load controller device, RM3250ZB-VA, 50A, Zigbee

Outlet and plug connected to Sedna valve
model 26102 = wall outlet, SP2610ZB-VA
model 26002 = portable plug, SP2600ZB-VA

For more details about this platform, please refer to the documentation at
https://www.sinopetech.com/en/support/#api
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from threading import Lock
from typing import Any, Callable, Mapping, cast, override

import homeassistant.util.dt as dt_util
from aiohttp import ClientError
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.sensor import SensorStateClass
from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, EntityCategory
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ALL_MODEL,
    ATTR_ACTIVE,
    ATTR_AWAY_ACTION,
    ATTR_BATT_INFO,
    ATTR_BATT_PERCENT_NORMAL,
    ATTR_BATT_STATUS_NORMAL,
    ATTR_BATTERY_STATUS,
    ATTR_BATTERY_VOLTAGE,
    ATTR_COLD_LOAD_PICKUP_REMAIN_TIME,
    ATTR_COLD_LOAD_PICKUP_STATUS,
    ATTR_COLD_LOAD_PICKUP_TEMP,
    ATTR_CONTROLLED_DEVICE,
    ATTR_DELAY,
    ATTR_DR_PROTEC_STATUS,
    ATTR_DR_WATER_TEMP_TIME,
    ATTR_DRACTIVE,
    ATTR_DRSTATUS,
    ATTR_ERROR_CODE_SET1,
    ATTR_EXT_TEMP,
    ATTR_INPUT2_STATUS,
    ATTR_INPUT_1_OFF_DELAY,
    ATTR_INPUT_1_ON_DELAY,
    ATTR_INPUT_2_OFF_DELAY,
    ATTR_INPUT_2_ON_DELAY,
    ATTR_INPUT_NUMBER,
    ATTR_INPUT_STATUS,
    ATTR_KEYPAD,
    ATTR_LEAK_CLOSURE_CONFIG,
    ATTR_LEG_PROTEC_STATUS,
    ATTR_LOW_TEMP_STATUS,
    ATTR_MIN_WATER_TEMP,
    ATTR_NAME_1,
    ATTR_NAME_2,
    ATTR_ONOFF,
    ATTR_ONOFF2,
    ATTR_ONOFF_NUM,
    ATTR_OPTOUT,
    ATTR_OUTPUT_NAME_1,
    ATTR_OUTPUT_NAME_2,
    ATTR_REL_HUMIDITY,
    ATTR_ROOM_TEMPERATURE,
    ATTR_RSSI,
    ATTR_STATUS,
    ATTR_SYSTEM_MODE,
    ATTR_TANK_SIZE,
    ATTR_TEMP_ALERT,
    ATTR_TIMER,
    ATTR_TIMER2,
    ATTR_VALUE,
    ATTR_WATER_LEAK_ALARM_STATUS,
    ATTR_WATER_LEAK_DISCONNECTED_STATUS,
    ATTR_WATER_LEAK_STATUS,
    ATTR_WATER_TANK_ON,
    ATTR_WATER_TEMP_MIN,
    ATTR_WATER_TEMP_PROTEC,
    ATTR_WATER_TEMP_TIME,
    ATTR_WATER_TEMPERATURE,
    ATTR_WATT_TIME_ON,
    ATTR_WATTAGE,
    ATTR_WATTAGE_INSTANT,
    ATTR_WIFI,
    ATTR_WIFI_KEYPAD,
    ATTR_WIFI_WATT_NOW,
    ATTR_WIFI_WATTAGE,
    DOMAIN,
    MODE_AUTO,
    MODE_MANUAL,
    MODE_OFF,
    MODEL_ATTRIBUTES,
    RISKY_ATTRIBUTES,
    SERVICE_SET_ACTIVATION,
    SERVICE_SET_CONTROL_ONOFF,
    SERVICE_SET_CONTROLLED_DEVICE,
    SERVICE_SET_INPUT_OUTPUT_NAMES,
    SERVICE_SET_LOAD_DR_OPTIONS,
    SERVICE_SET_LOW_TEMP_PROTECTION,
    SERVICE_SET_ON_OFF_INPUT_DELAY,
    SERVICE_SET_REMAINING_TIME,
    SERVICE_SET_SWITCH_KEYPAD_LOCK,
    SERVICE_SET_SWITCH_POWER_TIMER,
    SERVICE_SET_SWITCH_TEMP_ALERT,
    SERVICE_SET_SWITCH_TIMER,
    SERVICE_SET_SWITCH_TIMER_2,
    SERVICE_SET_TANK_SIZE,
    SIGNAL_EVENTS_CHANGED,
    STATE_KEYPAD_STATUS,
    STATE_WATER_LEAK,
    VERSION,
)
from .coordinator import Neviweb130Client, Neviweb130Coordinator
from .devices import save_devices
from .exceptions import SilentAttributeIgnoreError
from .helpers import (
    NamingHelper,
    async_apply_device_update,
    async_delayed_refresh,
    async_notify_critical,
    async_notify_once_or_update,
    async_safe_get_device_attributes,
    create_risky_issue,
    ignore_early_update,
    safe_number,
    translate_error,
)
from .schema import (
    HA_TO_NEVIWEB_CONTROLLED,
    HA_TO_NEVIWEB_DELAY,
    HA_TO_NEVIWEB_SIZE,
    HA_TO_NEVIWEB_TEMPERATURE,
    HA_TO_NEVIWEB_TIMER,
    SET_ACTIVATION_SCHEMA,
    SET_CONTROL_ONOFF_SCHEMA,
    SET_CONTROLLED_DEVICE_SCHEMA,
    SET_INPUT_OUTPUT_NAMES_SCHEMA,
    SET_LOAD_DR_OPTIONS_SCHEMA,
    SET_LOW_TEMP_PROTECTION_SCHEMA,
    SET_ON_OFF_INPUT_DELAY_SCHEMA,
    SET_REMAINING_TIME_SCHEMA,
    SET_SWITCH_KEYPAD_LOCK_SCHEMA,
    SET_SWITCH_POWER_TIMER_SCHEMA,
    SET_SWITCH_TEMP_ALERT_SCHEMA,
    SET_SWITCH_TIMER_2_SCHEMA,
    SET_SWITCH_TIMER_SCHEMA,
    SET_TANK_SIZE_SCHEMA,
)

_LOGGER = logging.getLogger(__name__)

SNOOZE_TIME = 1200
OFF_TIMER = 65535

UPDATE_ATTRIBUTES = [ATTR_ONOFF]

SWITCH_TYPE = {
    "power": ["mdi:switch", SwitchDeviceClass.SWITCH],
    "outlet": ["mdi:power-plug", SwitchDeviceClass.OUTLET],
    "control": ["mdi:alarm", SwitchDeviceClass.SWITCH],
}


@dataclass(frozen=True)
class Neviweb130SwitchEntityDescription(SwitchEntityDescription):
    """Describes an attribute sensor entity."""

    value_fn: Callable[[Any], Any] = lambda x: x
    signal: str = ""
    icon: str | None = None
    device_class: SwitchDeviceClass | None = None
    name: str | None = None


SWITCH_TYPES: tuple[Neviweb130SwitchEntityDescription, ...] = (
    #  thermostat attributes
    Neviweb130SwitchEntityDescription(
        key="aux_heat_config",
        name="aux_heat_config",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="aux_heat_config",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:thermostat",
    ),
    Neviweb130SwitchEntityDescription(
        key="gfci_alert",
        name="gfci_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="gfci_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:alarm",
    ),
    #  switch attributes
    Neviweb130SwitchEntityDescription(
        key="onOff2",
        name="Switch 2",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="onOff2",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:alarm",
    ),
    Neviweb130SwitchEntityDescription(
        key="alert_temp",
        name="alert_temp",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="alert_temp",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:snowflake",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    #  sensor attributes
    Neviweb130SwitchEntityDescription(
        key="batt_alert",
        name="batt_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="batt_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:battery-alert",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    Neviweb130SwitchEntityDescription(
        key="leak_alert",
        name="leak_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="leak_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:water",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    Neviweb130SwitchEntityDescription(
        key="fuel_alert",
        name="fuel_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="fuel_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:alert",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    Neviweb130SwitchEntityDescription(
        key="refuel_alert",
        name="refuel_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="refuel_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:alert",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    Neviweb130SwitchEntityDescription(
        key="temp_alert",
        name="temp_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="temp_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:snowflake",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    Neviweb130SwitchEntityDescription(
        key="action_close",
        name="action_close",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="close_valve",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:close-octagon-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    #  Valve attributes
    Neviweb130SwitchEntityDescription(
        key="valve_alert",
        name="valve_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="valve_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:battery-alert",
        entity_category=EntityCategory.CONFIG,
    ),
    Neviweb130SwitchEntityDescription(
        key="temperature_alert",
        name="temperature_alert",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="temperature_alert",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:snowflake",
        entity_category=EntityCategory.CONFIG,
    ),
    Neviweb130SwitchEntityDescription(
        key="safe_mode",
        name="safe_mode",
        device_class=SwitchDeviceClass.SWITCH,
        translation_key="safe_mode",
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:alert",
        entity_category=EntityCategory.CONFIG,
    ),
    #  Common attributes
    #    Neviweb130SwitchEntityDescription(
    #        key="activation",
    #        name="activation",
    #        device_class=SwitchDeviceClass.SWITCH,
    #        translation_key="activation",
    #        signal=SIGNAL_EVENTS_CHANGED,
    #        icon="mdi:alarm",
    #        entity_category=EntityCategory.DIAGNOSTIC,
    #    ),
)


def get_attributes_for_model(model):
    return MODEL_ATTRIBUTES.get(model, {}).get("switch", [])


SUPPORTED_WIFI_MODES = [
    MODE_AUTO,
    MODE_MANUAL,
    MODE_OFF,
]

IMPLEMENTED_WIFI_WATER_HEATER_LOAD_MODEL = [2152, 339]
IMPLEMENTED_WATER_HEATER_LOAD_MODEL = [2151]
IMPLEMENTED_ZB_DEVICE_CONTROL = [2180]
IMPLEMENTED_SED_DEVICE_CONTROL = [2181]
IMPLEMENTED_WALL_DEVICES = [2600, 2610]
IMPLEMENTED_SED_WALL_DEVICES = [26002, 26102]
IMPLEMENTED_LOAD_DEVICES = [2506]
IMPLEMENTED_SED_LOAD_DEVICES = [25062]
IMPLEMENTED_WIFI_LOAD_DEVICES = [346]
IMPLEMENTED_DEVICE_MODEL = (
    IMPLEMENTED_LOAD_DEVICES
    + IMPLEMENTED_SED_LOAD_DEVICES
    + IMPLEMENTED_WALL_DEVICES
    + IMPLEMENTED_SED_WALL_DEVICES
    + IMPLEMENTED_ZB_DEVICE_CONTROL
    + IMPLEMENTED_SED_DEVICE_CONTROL
    + IMPLEMENTED_WATER_HEATER_LOAD_MODEL
    + IMPLEMENTED_WIFI_WATER_HEATER_LOAD_MODEL
    + IMPLEMENTED_WIFI_LOAD_DEVICES
)


def determine_device_type(model):
    if model in IMPLEMENTED_WALL_DEVICES or model in IMPLEMENTED_SED_WALL_DEVICES:
        return "outlet"
    elif model in (
        IMPLEMENTED_LOAD_DEVICES,
        IMPLEMENTED_SED_LOAD_DEVICES,
        IMPLEMENTED_WIFI_LOAD_DEVICES,
        IMPLEMENTED_WATER_HEATER_LOAD_MODEL,
        IMPLEMENTED_WIFI_WATER_HEATER_LOAD_MODEL,
    ):
        return "power"
    return "control"


def get_switch_class(model):
    if model in IMPLEMENTED_WALL_DEVICES or model in IMPLEMENTED_SED_WALL_DEVICES:
        return Neviweb130Switch
    elif model in IMPLEMENTED_LOAD_DEVICES or model in IMPLEMENTED_SED_LOAD_DEVICES:
        return Neviweb130PowerSwitch
    elif model in IMPLEMENTED_WIFI_LOAD_DEVICES:
        return Neviweb130WifiPowerSwitch
    elif model in IMPLEMENTED_WATER_HEATER_LOAD_MODEL:
        return Neviweb130TankPowerSwitch
    elif model in IMPLEMENTED_WIFI_WATER_HEATER_LOAD_MODEL:
        return Neviweb130WifiTankPowerSwitch
    elif model in IMPLEMENTED_ZB_DEVICE_CONTROL or model in IMPLEMENTED_SED_DEVICE_CONTROL:
        return Neviweb130ControllerSwitch
    return None


def get_firmware(device_info):
    return "{major}.{middle}.{minor}".format(**device_info["signature"]["softVersion"])


def create_physical_switch(data, entry, coordinator, device_registry):
    entities: list[SwitchEntity] = []

    config_prefix = data["prefix"]
    platform = __name__.split(".")[-1]  # "switch"
    naming = NamingHelper(domain=DOMAIN, prefix=config_prefix)

    for index, gateway_data in enumerate(
        [
            data["neviweb130_client"].gateway_data,
            data["neviweb130_client"].gateway_data2,
            data["neviweb130_client"].gateway_data3,
        ],
        start=1,
    ):
        if not gateway_data or gateway_data == "_":
            continue

        for device_info in gateway_data:
            model = device_info["signature"]["model"]
            device_name = naming.device_name(platform, index, device_info)
            device_type = determine_device_type(model)
            device_family = device_info["family"]

            device_id = str(device_info["id"])

            device_registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, device_id)},
                name=device_name,
                manufacturer="claudegel",
                model=str(model),
                sw_version=get_firmware(device_info),
            )

            device_class = get_switch_class(model)
            if device_class:
                device = device_class(
                    data,
                    device_info,
                    device_name,
                    device_info["sku"],
                    get_firmware(device_info),
                    device_type,
                    device_family,
                    coordinator,
                    entry,
                )

                _LOGGER.debug("Device registered = %s, name: %s", device_info["id"], device_name)

                if device is not None:
                    entities.append(device)
                    coordinator.register_device(device)

    return entities


def create_attribute_switch(hass, entry, data, coordinator, device_registry):
    entities: list[SwitchEntity] = []

    _LOGGER.debug("Keys in coordinator.data : %s", list(coordinator.data.keys()))

    config_prefix = data["prefix"]
    naming = NamingHelper(domain=DOMAIN, prefix=config_prefix)

    for index, gateway_data in enumerate(
        [
            data["neviweb130_client"].gateway_data,
            data["neviweb130_client"].gateway_data2,
            data["neviweb130_client"].gateway_data3,
        ],
        start=1,
    ):
        if not gateway_data or gateway_data == "_":
            continue

        for device_info in gateway_data:
            model = device_info["signature"]["model"]
            if model not in ALL_MODEL:
                continue

            device_id = str(device_info["id"])
            if device_id not in coordinator.data:
                _LOGGER.debug("Device %s coordinator.data not yet initialized", device_id)

            device_platform = naming.get_device_platform(int(model))
            device_name = naming.device_name(device_platform, index, device_info)
            device_entry = device_registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, str(device_info["id"]))},
                name=device_name,
                manufacturer="claudegel",
                model=str(model),
                sw_version=get_firmware(device_info),
            )

            attributes_name = get_attributes_for_model(model)
            for attribute in attributes_name:
                for desc in SWITCH_TYPES:
                    if desc.key == attribute:
                        entities.append(
                            Neviweb130DeviceAttributeSwitch(
                                client=data["neviweb130_client"],
                                device=device_info,
                                device_name=device_name,
                                device_type="",
                                attribute=attribute,
                                device_id=device_id,
                                attr_info={
                                    "identifiers": device_entry.identifiers,
                                    "name": device_entry.name,
                                    "manufacturer": device_entry.manufacturer,
                                    "model": device_entry.model,
                                },
                                coordinator=coordinator,
                                entity_description=desc,
                                entry=entry,
                            )
                        )

    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    discovery_info=None,
) -> None:
    """Set up the Neviweb130 switch."""
    data = hass.data[DOMAIN][entry.entry_id]

    data["conf_dir"] = hass.data[DOMAIN]["conf_dir"]
    data["device_dict"] = hass.data[DOMAIN]["device_dict"]

    if "neviweb130_client" not in data:
        _LOGGER.error("Neviweb130 client initialization failed.")
        return

    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    entities: list[SwitchEntity] = []
    device_registry = dr.async_get(hass)

    # Add switch
    entities += create_physical_switch(data, entry, coordinator, device_registry)

    # Add attribute switch for each device type
    entities += create_attribute_switch(hass, entry, data, coordinator, device_registry)

    async_add_entities(entities)

    entity_map: dict[str, SwitchEntity] | None = None
    _entity_map_lock = Lock()

    async def get_switch(service: ServiceCall) -> SwitchEntity:
        entity_id = service.data.get(ATTR_ENTITY_ID)
        if entity_id is None:
            raise ServiceValidationError(f"Missing required parameter: {ATTR_ENTITY_ID}")

        nonlocal entity_map
        if entity_map is None:
            with _entity_map_lock:
                if entity_map is None:
                    entity_map = {entity.entity_id: entity for entity in entities if entity.entity_id is not None}
                    if len(entity_map) != len(entities):
                        entity_map = None
                        raise ServiceValidationError("Entities not finished loading, try again shortly")

        switch = entity_map.get(entity_id)
        if switch is None:
            raise ServiceValidationError(f"Entity {entity_id} must be a {DOMAIN} switch")
        return switch

    async def set_switch_keypad_lock_service(service: ServiceCall) -> None:
        """Lock/unlock keypad device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "lock": service.data[ATTR_KEYPAD]}
        await typed_switch.async_set_keypad_lock(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_switch_timer_service(service: ServiceCall) -> None:
        """Set timer for switch device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "time": service.data[ATTR_TIMER]}
        await typed_switch.async_set_timer(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_switch_timer2_service(service: ServiceCall) -> None:
        """Set timer for switch device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "time": service.data[ATTR_TIMER2]}
        await typed_switch.async_set_timer2(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_switch_power_timer_service(service: ServiceCall) -> None:
        """Set timer for switch device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "time": service.data[ATTR_TIMER]}
        await typed_switch.async_set_timer(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_switch_temp_alert_service(service: ServiceCall) -> None:
        """Set temperature alert for switch device MC3100ZB."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "alert": service.data[ATTR_TEMP_ALERT]}
        await typed_switch.async_set_temp_alert(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_load_dr_options_service(service: ServiceCall) -> None:
        """Set dr mode options for load controller."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {
            "id": typed_switch.id,
            "dractive": service.data[ATTR_DRACTIVE],
            "droptout": service.data[ATTR_OPTOUT],
            "onoff": service.data[ATTR_ONOFF],
        }
        await typed_switch.async_set_load_dr_options(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_control_onoff_service(service: ServiceCall) -> None:
        """Set status of both onoff controller."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {
            "id": typed_switch.id,
            "onoff_num": service.data[ATTR_ONOFF_NUM],
            "status": service.data[ATTR_STATUS],
        }
        await typed_switch.async_set_control_onoff(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_tank_size_service(service: ServiceCall) -> None:
        """Set water tank size for RM3500ZB."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "val": service.data[ATTR_VALUE][0]}
        await typed_switch.async_set_tank_size(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_controlled_device_service(service: ServiceCall) -> None:
        """Set controlled device type for RM3250ZB."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "val": service.data[ATTR_VALUE][0]}
        await typed_switch.async_set_controlled_device(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_low_temp_protection_service(service: ServiceCall) -> None:
        """Set water tank temperature protection for RM3500ZB."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "val": service.data[ATTR_WATER_TEMP_MIN]}
        await typed_switch.async_set_low_temp_protection(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_input_output_names_service(service: ServiceCall) -> None:
        """Set names for input 1 and 2, output 1 and 2 for MC3100ZB device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {
            "id": typed_switch.id,
            "input1": service.data[ATTR_NAME_1],
            "input2": service.data[ATTR_NAME_2],
            "output1": service.data[ATTR_OUTPUT_NAME_1],
            "output2": service.data[ATTR_OUTPUT_NAME_2],
        }
        await typed_switch.async_set_input_output_names(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_activation_service(service: ServiceCall) -> None:
        """Activate or deactivate Neviweb polling for missing device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {"id": typed_switch.id, "active": service.data[ATTR_ACTIVE]}
        await typed_switch.async_set_activation(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_remaining_time_service(service: ServiceCall) -> None:
        """Set coldLoadPickupRemainingTime value."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {
            "id": typed_switch.id,
            "time": service.data[ATTR_COLD_LOAD_PICKUP_REMAIN_TIME],
        }
        await typed_switch.async_set_remaining_time(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_on_off_input_delay_service(service: ServiceCall) -> None:
        """Set input 1 or 2 on/off delay for MC3100ZB device."""
        switch = await get_switch(service)
        typed_switch = cast(Neviweb130Switch, switch)
        value = {
            "id": typed_switch.id,
            "input_number": service.data[ATTR_INPUT_NUMBER],
            "onoff": service.data[ATTR_ONOFF],
            "delay": service.data[ATTR_DELAY][0],
        }
        await typed_switch.async_set_on_off_input_delay(value)
        typed_switch.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SWITCH_KEYPAD_LOCK,
        set_switch_keypad_lock_service,
        schema=SET_SWITCH_KEYPAD_LOCK_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SWITCH_TIMER,
        set_switch_timer_service,
        schema=SET_SWITCH_TIMER_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SWITCH_TIMER_2,
        set_switch_timer2_service,
        schema=SET_SWITCH_TIMER_2_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SWITCH_POWER_TIMER,
        set_switch_power_timer_service,
        schema=SET_SWITCH_POWER_TIMER_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SWITCH_TEMP_ALERT,
        set_switch_temp_alert_service,
        schema=SET_SWITCH_TEMP_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_LOAD_DR_OPTIONS,
        set_load_dr_options_service,
        schema=SET_LOAD_DR_OPTIONS_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_CONTROL_ONOFF,
        set_control_onoff_service,
        schema=SET_CONTROL_ONOFF_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_TANK_SIZE,
        set_tank_size_service,
        schema=SET_TANK_SIZE_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_CONTROLLED_DEVICE,
        set_controlled_device_service,
        schema=SET_CONTROLLED_DEVICE_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_LOW_TEMP_PROTECTION,
        set_low_temp_protection_service,
        schema=SET_LOW_TEMP_PROTECTION_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_INPUT_OUTPUT_NAMES,
        set_input_output_names_service,
        schema=SET_INPUT_OUTPUT_NAMES_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ACTIVATION,
        set_activation_service,
        schema=SET_ACTIVATION_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_REMAINING_TIME,
        set_remaining_time_service,
        schema=SET_REMAINING_TIME_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ON_OFF_INPUT_DELAY,
        set_on_off_input_delay_service,
        schema=SET_ON_OFF_INPUT_DELAY_SCHEMA,
    )


def voltage_to_percentage(voltage, num):
    """Convert voltage level from volt to percentage."""
    if voltage is None:
        return None
    if num == 2:
        return int((min(voltage, 2.7) - 2.3) / (2.7 - 2.3) * 100)
    else:
        return int((min(voltage, 6.0) - 3.0) / (6.0 - 3.0) * 100)


def alert_to_text(alert, value):
    """Convert numeric alert activation to text."""
    if alert == 1:
        match value:
            case "bat":
                return "Active"
            case "temp":
                return "Active"
    else:
        match value:
            case "bat":
                return "Off"
            case "temp":
                return "Off"
    return None


def neviweb_to_ha_size(value):
    keys = [k for k, v in HA_TO_NEVIWEB_SIZE.items() if v == value]
    if keys:
        return keys[0]
    return None


def neviweb_to_ha_controlled(value):
    keys = [k for k, v in HA_TO_NEVIWEB_CONTROLLED.items() if v == value]
    if keys:
        return keys[0]
    return None


def neviweb_to_ha_delay(value):
    keys = [k for k, v in HA_TO_NEVIWEB_DELAY.items() if v == value]
    if keys:
        return keys[0]
    return None


def neviweb_to_ha_temp(value):
    keys = [k for k, v in HA_TO_NEVIWEB_TEMPERATURE.items() if v == value]
    if keys:
        return keys[0]
    return None


def neviweb_to_ha_timer(value: int) -> str:
    """Transform numerical value from neviweb timer to string"""
    last = "unknown"
    for k, v in sorted(HA_TO_NEVIWEB_TIMER.items(), key=lambda x: x[1]):
        last = k
        if value <= v:
            return k
    return last


def trigger_close(action, alarm):
    """No action", "Close and send", "Close only", "Send only"."""
    if action:
        if alarm:
            return "Close and send"
        else:
            return "Close only"
    else:
        if alarm:
            return "Send only"
        else:
            return "No action"


def L_2_sqm(value):
    """Convert liters valuer to cubic meter for water flow stat."""
    if value is not None:
        return value / 1000
    else:
        return None


def model_to_HA(value):
    if value == 9887:
        return "FS4221"
    elif value == 4546:
        return "FS4220"
    else:
        return "No flow meter"


def lock_to_ha(lock):
    """Convert keypad lock state to better description."""
    match lock:
        case "locked":
            return "Locked"
        case "lock":
            return "Locked"
        case "unlocked":
            return "Unlocked"
        case "unlock":
            return "Unlocked"
        case "partiallyLocked":
            return "Tamper protection"
        case "partialLock":
            return "Tamper protection"
    return None


def format_remaining_time(time_val: int) -> str | int:
    """Convert countdown value for RM3500ZB. Returns 'off' if OFF_TIMER value is detected."""
    return "off" if time_val == OFF_TIMER else time_val


def retrieve_data(id, device_dict, data) -> int | None:
    """Retrieve device stat data from device_dict."""
    device_data = device_dict.get(id)
    if device_data:
        _LOGGER.debug("Retrieve consumption data for id=%s data=%s", id, device_data)
        return device_data[data]  # 1 ou 2
    else:
        # Set defaults if device not found
        _LOGGER.debug("Retrieve data for %s not found", id)
        return 0 if data == 1 else None


async def save_data(id, device_dict, data, mark, conf_dir):
    """Save stat data for one device in the device_dict."""
    entry = device_dict.get(id)
    if entry is None or not isinstance(entry, list) or len(entry) < 3:
        _LOGGER.warning(f"Invalid entry for {id}: {entry}")
        return
    _LOGGER.debug(f"Device {id} data before update: {entry}")
    entry[1] = data
    entry[2] = mark
    await save_devices(conf_dir, device_dict)
    _LOGGER.debug(f"Device {id} data updated: {entry}")


async def async_add_data(conf_dir, device_dict, id, data, mark):
    """Add new device stat data in the device_dict."""
    if id in device_dict:
        _LOGGER.debug("Device already exist in device_dict %s", id)
        await save_data(id, device_dict, data, mark, conf_dir)
        return
    device_dict[id] = [id, data, mark]
    await save_devices(conf_dir, device_dict)  # Persist changes
    _LOGGER.debug("Data added for %s", id)


class Neviweb130Switch(CoordinatorEntity, SwitchEntity):
    """Implementation of a Neviweb switch, SP2600ZB and SP2610ZB."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(coordinator)
        _LOGGER.debug("Setting up %s: %s", name, device_info)
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_unit_class = "energy"
        self._attr_statistic_mean_type = StatisticMeanType.ARITHMETIC

        self._conf_dir = data["conf_dir"]
        self._device_dict = data["device_dict"]
        self._device = device_info
        self._name = name
        self._sku = sku
        self._firmware = firmware
        self._family = str(family)
        self._client = data["neviweb130_client"]
        self._notify = data["notify"]
        self._prefix = data["prefix"]
        self._stat_interval = data["stat_interval"]
        self._entry = entry
        self._id = str(device_info["id"])
        self._device_model = str(device_info["signature"]["model"])
        self._device_model_cfg = str(device_info["signature"]["modelCfg"])
        self._device_type = device_type
        self._hard_rev = str(device_info["signature"]["hardRev"])
        self._identifier = device_info["identifier"]
        self._is_wall = device_info["signature"]["model"] in IMPLEMENTED_WALL_DEVICES
        self._is_sedna_wall = device_info["signature"]["model"] in IMPLEMENTED_SED_WALL_DEVICES
        self._is_load = device_info["signature"]["model"] in IMPLEMENTED_LOAD_DEVICES
        self._is_wifi_load = device_info["signature"]["model"] in IMPLEMENTED_WIFI_LOAD_DEVICES
        self._is_sedna_load = device_info["signature"]["model"] in IMPLEMENTED_SED_LOAD_DEVICES
        self._is_tank_load = device_info["signature"]["model"] in IMPLEMENTED_WATER_HEATER_LOAD_MODEL
        self._is_wifi_tank_load = device_info["signature"]["model"] in IMPLEMENTED_WIFI_WATER_HEATER_LOAD_MODEL
        self._is_zb_control = device_info["signature"]["model"] in IMPLEMENTED_ZB_DEVICE_CONTROL
        self._is_sedna_control = device_info["signature"]["model"] in IMPLEMENTED_SED_DEVICE_CONTROL
        self._is_wifi = (
            device_info["signature"]["model"] in IMPLEMENTED_WIFI_LOAD_DEVICES
            or device_info["signature"]["model"] in IMPLEMENTED_WIFI_WATER_HEATER_LOAD_MODEL
        )
        self._active: bool = True
        self._battery_voltage = 0
        self._cold_load_remaining_time: int | None = None
        self._controlled_device: str | None = None
        self._cur_temp = None
        self._current_power_w = 0
        self._daily_kwh_count: float = 0.0
        self._drstatus_active = "off"
        self._drstatus_onoff = "off"
        self._drstatus_optout = "off"
        self._energy_stat_time = time.time() - 1500
        self._have_stat: bool = True
        self._hour_kwh: float = 0.0
        self._hourly_kwh_count: float = 0.0
        self._input_1_off_delay: str | None = None
        self._input_1_on_delay: str | None = None
        self._input_2_off_delay: str | None = None
        self._input_2_on_delay: str | None = None
        self._input_name_1 = "Not set"
        self._input_name_2 = "Not set"
        self._keypad = None
        self._last_change: float | None = None
        raw_mark = retrieve_data(self._id, self._device_dict, 2)
        self._mark: str | float | int | None = raw_mark
        self._marker: str | float | None = None
        self._mode: str | None = None
        self._month_kwh: float = 0.0
        self._monthly_kwh_count: float = 0.0
        self._onoff = None
        self._onoff2 = None
        self._output_name_1 = "Not set"
        self._output_name_2 = "Not set"
        self._power_timer: str | None = None
        self._room_temp = None
        self._rssi = None
        self._snooze: float = 0.0
        self._tank_size = None
        self._temp_alert: int | None = None
        self._timer: str | None = None
        self._timer2: str | None = None
        self._today_kwh: float = 0.0
        self._total_kwh_count: float = float(retrieve_data(self._id, self._device_dict, 1) or 0.0)
        self._wattage = 0
        self._water_leak_status = None
        self._water_temp = None
        self._water_temp_min: str | None = None

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._id)},
            name=self._name,
            manufacturer="claudegel",
            model=self._device_model,
            sw_version=self._firmware,
            hw_version=self._hard_rev,
            serial_number=self._identifier,
            configuration_url="https://www.sinopetech.com/support",
        )

    async def async_update(self) -> None:
        if self._active:
            if self._is_wall:
                LOAD_ATTRIBUTES = [ATTR_WATTAGE_INSTANT]
            else:
                LOAD_ATTRIBUTES = []
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            if self.safe_mode:
                _LOGGER.debug("Safe mode activated for %s", self._id)
                device_data = await async_safe_get_device_attributes(
                    self.hass,
                    self._client,
                    self._id,
                    attributes,
                    _LOGGER,
                    device_sku=self._sku,
                    device_model=self._device_model,
                    firmware=self._firmware,
                )
            else:
                device_data = await self._client.async_get_device_attributes(self._id, attributes)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    if self._is_wall:
                        self._current_power_w = device_data[ATTR_WATTAGE_INSTANT]
                    self._onoff = device_data[ATTR_ONOFF]

                else:
                    _LOGGER.warning(
                        "Error reading device %s: (%s)",
                        self._name,
                        device_data,
                    )
            else:
                await self.async_log_error(device_data["error"]["code"])
            if self._is_wall:
                await self.async_do_stat(start)
        else:
            if time.time() - self._snooze > SNOOZE_TIME:
                self._active = True
                if self._notify == "notification" or self._notify == "both":
                    msg = await translate_error(self.hass, "update_restarted", name=self._name, sku=self._sku)
                    await async_notify_once_or_update(
                        self.hass,
                        msg,
                        title=f"Neviweb130 integration {VERSION}",
                        notification_id="neviweb130_update_restarted",
                    )

    @property
    @override
    def unique_id(self) -> str:
        """Return unique ID based on Neviweb device ID."""
        return f"{self._entry.entry_id}_{self._id}"

    @property
    def id(self) -> str:
        """Alias pour DataUpdateCoordinator."""
        return self._id

    @property
    @override
    def name(self):
        """Return the name of the switch."""
        return self._name

    @property
    @override
    def icon(self):
        """Return the icon to use in the frontend."""
        device_info = SWITCH_TYPE.get(self._device_type)
        if device_info is None:
            return None

        return device_info[0]

    @property
    @override
    def device_class(self):
        """Return the device class of this entity."""
        device_info = SWITCH_TYPE.get(self._device_type)
        if device_info is None:
            return None

        return device_info[1]

    @property
    def is_on(self):
        """Return current operation i.e. ON, OFF."""
        return self._onoff != MODE_OFF

    async def async_turn_on(self, **kwargs):
        """Turn the device on."""
        success = await self._client.async_set_onoff(self._id, "on")

        if success:
            # Local update
            self._onoff = "on"
            self._last_change = time.time()

            await async_delayed_refresh(self, wifi=self._is_wifi)

    async def async_turn_off(self, **kwargs):
        """Turn the device off."""
        success = await self._client.async_set_onoff(self._id, "off")

        if success:
            # Local update
            self._onoff = MODE_OFF
            self._last_change = time.time()

            await async_delayed_refresh(self, wifi=self._is_wifi)

    @property
    def switch_keypad(self):
        """Locked, unlocked and partiallyLocked for RM32xxZB and RM32xxWF devices."""
        return self._keypad

    @property
    def current_temperature(self):
        """Return the current controller temperature."""
        if self._is_zb_control or self._is_sedna_control or self._is_tank_load:
            return self._room_temp
        else:
            return self._cur_temp

    @property
    def rssi(self):
        if self._rssi is not None:
            return self._rssi
        return None

    @property
    def have_stat(self) -> bool:
        """Return True if device have energy statistic from Neviweb."""
        return self._have_stat

    @property
    def total_kwh_count(self):
        if self._total_kwh_count is not None:
            return self._total_kwh_count
        return None

    @property
    def monthly_kwh_count(self):
        if self._monthly_kwh_count is not None:
            return self._monthly_kwh_count
        return None

    @property
    def daily_kwh_count(self):
        if self._daily_kwh_count is not None:
            return self._daily_kwh_count
        return None

    @property
    def hourly_kwh_count(self):
        if self._hourly_kwh_count is not None:
            return self._hourly_kwh_count
        return None

    @property
    def system_mode(self):
        if self._mode is not None:
            return self._mode
        return None

    @property
    def is_WRM_like(self) -> bool:
        """Return True if device is a Wi-Fi RM device."""
        return self._is_wifi_load or self._is_wifi_tank_load

    @property
    def timer(self):
        """Timer values from 0 = off to 10800 sec for MC3100ZB."""
        if self._timer is not None:
            return self._timer
        return None

    @property
    def timer2(self):
        """Timer2 values from 0 = off to 10800 sec for MC3100ZB."""
        if self._timer2 is not None:
            return self._timer2
        return None

    @property
    def water_leak_status(self):
        if self._water_leak_status is not None:
            return self._water_leak_status
        return None

    @property
    def water_temperature(self):
        return self._water_temp

    @property
    def wattage(self):
        return self._wattage

    @property
    def wattage_instant(self):
        return self._current_power_w

    @property
    def activation(self) -> bool:
        return bool(self._active)

    @property
    def power_timer(self):
        """Timer values from 0 = off to 86400 sec for RM3250ZB and RM3250WF."""
        if self._timer is not None:
            return self._power_timer
        return None

    @property
    def heater_temp_min(self):
        """Temperature value for RM3500xx for minimum temperature protection."""
        return self._water_temp_min

    @property
    def water_remaining_time(self):
        """Countdown for water heating restart in seconds."""
        return self._cold_load_remaining_time

    @property
    def tank_size(self):
        """Set water tank size."""
        return self._tank_size

    @property
    def onOff2(self):
        if self._onoff2 is not None:
            return self._onoff2
        return None

    @property
    def alert_temp(self):
        if self._temp_alert == 5:
            return self._temp_alert
        return None

    @property
    def controlled_device(self):
        """Return name of controlled device."""
        if self._controlled_device is not None:
            return self._controlled_device
        return None

    @property
    def safe_mode(self) -> bool:
        """Return whether safe mode is active for this device."""
        return self._id in self._client.safe_mode

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update({"onOff": self._onoff})
        if self._is_wall:
            data.update(
                {
                    "wattage_instant": self._current_power_w,
                    "total_kwh_count": self._total_kwh_count,
                    "monthly_kwh_count": self._monthly_kwh_count,
                    "daily_kwh_count": self._daily_kwh_count,
                    "hourly_kwh_count": self._hourly_kwh_count,
                    "hourly_kwh": self._hour_kwh,
                    "daily_kwh": self._today_kwh,
                    "monthly_kwh": self._month_kwh,
                    "last_energy_stat_update": self._mark,
                }
            )
        data.update(
            {
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": self._active,
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )
        return data

    @property
    def battery_level(self):
        """Return the current battery level in percentage."""
        return voltage_to_percentage(self._battery_voltage, 2 if self._is_zb_control or self._is_sedna_control else 4)

    @property
    def battery_voltage(self):
        """Return the current battery voltage of the controller."""
        return self._battery_voltage

    @property
    def is_standby(self):
        """Return true if device is in standby."""
        return self._current_power_w == 0

    async def async_set_control_onoff(self, value):
        """Set onOff or onOff2 to on or off"""
        await self._client.async_set_control_onoff(value["id"], value["onoff_num"], value["status"])
        if value["onoff_num"] == 1:
            self._onoff = value["status"]
        else:
            self._onoff2 = value["status"]

    async def async_set_keypad_lock(self, value):
        """Lock or unlock device's keypad."""

        lock = value["lock"]

        # Déterminer si l’appareil est Wi-Fi
        wifi = self._is_wifi_load or self._is_wifi_tank_load

        # Call client
        success = await self._client.async_set_keypad_lock(
            value["id"],
            lock,
            wifi,
        )

        if not success:
            _LOGGER.warning(
                "Keypad lock command ignored for %s (lock=%s)",
                self._name,
                lock,
            )
            return False

        # Mise à jour locale seulement si succès
        self._keypad = lock
        return True

    async def async_set_timer(self, value):
        """Set device timer, 0 = off, 1 to 10800 sec = timer length.
        For RM3250WF, RM3250ZB max is 86400 sec."""
        await self._client.async_set_timer(value["id"], value["time"])
        if self._is_sedna_control or self._is_zb_control:
            self._timer = value["time"]
        else:
            self._power_timer = value["time"]

    async def async_set_timer2(self, value):
        """Set device timer 2 for Multi controller, 0 = off, 1 to 255 = timer length."""
        await self._client.async_set_timer2(value["id"], value["time"])
        self._timer2 = value["time"]

    async def async_set_temp_alert(self, value):
        """Set temperature alert on/off for MC3100ZB."""
        await async_apply_device_update(
            self,
            self._client.async_set_switch_temp_alert(value["id"], value["alert"]),
            service_name="set_switch_temp_alert",
            attr_name="_temp_alert",
            new_value=value["alert"],
            critical=False,
        )

    async def async_set_load_dr_options(self, value):
        """Set load controller Éco Sinopé attributes."""
        await self._client.async_set_load_dr_options(value["id"], value["onoff"], value["droptout"], value["dractive"])
        self._drstatus_active = value["dractive"]
        self._drstatus_optout = value["droptout"]
        self._drstatus_onoff = value["onoff"]

    async def async_set_tank_size(self, value):
        """Set water tank size for RM3500ZB Calypso controller."""
        await self._client.async_set_tank_size(value["id"], value["val"])
        self._tank_size = value["val"]

    async def async_set_controlled_device(self, value):
        """Set device name controlled by RM3250ZB load controller."""
        await self._client.async_set_controlled_device(value["id"], value["val"])
        self._controlled_device = value["val"]

    async def async_set_low_temp_protection(self, value):
        """Set water temperature protection for Calypso."""
        await self._client.async_set_low_temp_protection(value["id"], value["val"])
        self._water_temp_min = value["val"]

    async def async_set_activation(self, value):
        """Activate or deactivate neviweb polling for a missing device."""
        self._active = value["active"]

    async def async_set_remaining_time(self, value):
        """Set coldLoadPickupRemainingTime value."""
        await self._client.async_set_remaining_time(value["id"], value["time"])
        self._cold_load_remaining_time = value["time"]

    async def async_set_on_off_input_delay(self, value):
        """Set input 1 or 2 on/off delay in seconds."""
        val = value["delay"]
        delay = [v for k, v in HA_TO_NEVIWEB_DELAY.items() if k == val][0]
        await self._client.async_set_on_off_input_delay(value["id"], delay, value["onoff"], value["input_number"])
        if value["input_number"] == 1:
            match value["onoff"]:
                case "on":
                    self._input_1_on_delay = value["delay"]
                case _:
                    self._input_1_off_delay = value["delay"]
        else:
            match value["onoff"]:
                case "on":
                    self._input_2_on_delay = value["delay"]
                case _:
                    self._input_2_off_delay = value["delay"]

    async def async_set_input_output_names(self, value):
        """Set names for input 1 and 2, output 1 and 2 for MC3100ZB device."""
        if len(value["input1"]) > 0:
            in_1 = value["input1"]
        else:
            in_1 = ""
        if len(value["input2"]) > 0:
            in_2 = value["input2"]
        else:
            in_2 = ""
        if len(value["output1"]) > 0:
            out_1 = value["output1"]
        else:
            out_1 = ""
        if len(value["output2"]) > 0:
            out_2 = value["output2"]
        else:
            out_2 = ""
        await self._client.async_set_input_output_names(value["id"], in_1, in_2, out_1, out_2)
        self._input_name_1 = in_1
        self._input_name_2 = in_2
        self._output_name_1 = out_1
        self._output_name_2 = out_2

    async def async_do_stat(self, start):
        """Get device energy statistic."""
        if start - self._energy_stat_time > self._stat_interval and self._energy_stat_time != 0:
            today = dt_util.utcnow().date()
            current_month = today.month
            device_monthly_stats = await self._client.async_get_device_monthly_stats(self._id, False)
            # _LOGGER.debug("%s device_monthly_stats = %s", self._name, device_monthly_stats)
            if device_monthly_stats is not None and len(device_monthly_stats) > 1:
                n = len(device_monthly_stats)
                monthly_kwh_count = 0.0
                k = 0
                while k < n:
                    monthly_kwh_count += safe_number(device_monthly_stats[k]["period"]) / 1000
                    k += 1
                self._monthly_kwh_count = round(monthly_kwh_count, 3)
                self._month_kwh = round(safe_number(device_monthly_stats[n - 1]["period"]) / 1000, 3)
                dt_month = dt_util.parse_datetime(device_monthly_stats[n - 1]["date"])
                if dt_month is not None:
                    dt_month = dt_util.as_local(dt_month)
                    _LOGGER.debug("stat month = %s", dt_month.month)
            else:
                self._month_kwh = 0.0
                msg = await translate_error(self.hass, "energy_stat", param="monthly", id=self._name)
                _LOGGER.warning(msg)
            device_daily_stats = await self._client.async_get_device_daily_stats(self._id, False)
            # _LOGGER.debug("%s device_daily_stats = %s", self._name, device_daily_stats)
            if device_daily_stats is not None and len(device_daily_stats) > 1:
                n = len(device_daily_stats)
                daily_kwh_count = 0.0
                k = 0
                while k < n:
                    dt = dt_util.parse_datetime(device_daily_stats[k]["date"])
                    if dt and dt_util.as_utc(dt).month == current_month:
                        daily_kwh_count += safe_number(device_daily_stats[k]["period"]) / 1000
                    k += 1
                self._daily_kwh_count = round(daily_kwh_count, 3)
                self._today_kwh = round(safe_number(device_daily_stats[n - 1]["period"]) / 1000, 3)
                dt_day = dt_util.parse_datetime(device_daily_stats[n - 1]["date"])
                if dt_day is not None:
                    dt_day = dt_util.as_local(dt_day)
                    _LOGGER.debug("stat day = %s", dt_day.day)
                else:
                    _LOGGER.debug("stat day = unknown (invalid date from Neviweb)")
            else:
                self._today_kwh = 0.0
                msg = await translate_error(self.hass, "energy_stat", param="daily", id=self._name)
                _LOGGER.warning(msg)
            device_hourly_stats = await self._client.async_get_device_hourly_stats(self._id, False)
            # _LOGGER.debug("%s device_hourly_stats = %s", self._name, device_hourly_stats)
            if device_hourly_stats is not None and len(device_hourly_stats) > 1:
                n = len(device_hourly_stats)
                hourly_kwh_count = 0.0
                k = 0
                while k < n:
                    dt = dt_util.parse_datetime(device_hourly_stats[k]["date"])
                    if dt and dt_util.as_utc(dt).date() == today:
                        hourly_kwh_count += safe_number(device_hourly_stats[k]["period"]) / 1000
                    k += 1
                self._hourly_kwh_count = round(hourly_kwh_count, 3)
                self._hour_kwh = round(safe_number(device_hourly_stats[n - 1]["period"]) / 1000, 3)
                self._marker = device_hourly_stats[n - 1]["date"]
                dt_hour = dt_util.parse_datetime(device_hourly_stats[n - 1]["date"])
                if dt_hour is not None:
                    dt_hour = dt_util.as_local(dt_hour)
                    _LOGGER.debug("stat hour = %s", dt_hour.hour)
                else:
                    _LOGGER.debug("stat hour = unknown (invalid date from Neviweb)")
            else:
                self._hour_kwh = 0.0
                msg = await translate_error(self.hass, "energy_stat", param="hourly", id=self._name)
                _LOGGER.warning(msg)
            if self._total_kwh_count == 0.0:
                self._total_kwh_count = round(
                    self._monthly_kwh_count + self._daily_kwh_count + self._hourly_kwh_count,
                    3,
                )
                await async_add_data(
                    self._conf_dir,
                    self._device_dict,
                    self._id,
                    self._total_kwh_count,
                    self._marker,
                )
                self._mark = self._marker
            else:
                if self._marker != self._mark:
                    self._total_kwh_count += round(self._hour_kwh, 3)
                    await save_data(self._id, self._device_dict, self._total_kwh_count, self._marker, self._conf_dir)
                    self._mark = self._marker
            _LOGGER.debug("Device dict updated: %s", self._device_dict)
            self.async_write_ha_state()
            self._energy_stat_time = time.time()
        if self._energy_stat_time == 0:
            self._energy_stat_time = start

    async def async_log_error(self, error_data):
        """Send error message to LOG."""
        if error_data == "USRSESSEXP":
            _LOGGER.warning("Session expired... Reconnecting...")
            if self._notify == "notification" or self._notify == "both":
                msg = await translate_error(self.hass, "usr_session")
                await async_notify_once_or_update(
                    self.hass,
                    msg,
                    title=f"Neviweb130 integration {VERSION}",
                    notification_id="neviweb130_reconnect",
                )
            await self._client.async_reconnect()
        elif error_data == "ACCDAYREQMAX":
            _LOGGER.warning("Maximum daily request reached... Reduce polling frequency")
        elif error_data == "TimeoutError":
            _LOGGER.warning("Timeout error detected... Retry later")
        elif error_data == "MAINTENANCE":
            _LOGGER.warning("Access blocked for maintenance... Retry later")
            msg = await translate_error(self.hass, "maintenance")
            await async_notify_once_or_update(
                self.hass,
                msg,
                title=f"Neviweb130 integration {VERSION}",
                notification_id="neviweb130_access_error",
            )
            await self._client.async_reconnect()
        elif error_data == "ACCSESSEXC":
            msg = await translate_error(self.hass, "access_limit")
            await async_notify_critical(
                self.hass,
                msg,
                title=f"Neviweb130 integration {VERSION}",
                notification_id="neviweb130_session_error",
            )
            await self._client.async_reconnect()
        elif error_data == "DVCATTRNSPTD":
            _LOGGER.warning(
                "Device attribute not supported for %s (id: %s): %s...(SKU: %s)",
                self._name,
                self._id,
                error_data,
                self._sku,
            )

            if self._id not in self._client.safe_mode:
                await self._client.async_set_safe_mode(
                    self._id,
                    True,
                )

                msg = await translate_error(
                    self.hass,
                    "safe_mode_active",
                    name=self._name,
                    id=self._id,
                )
                _LOGGER.warning(msg)

        elif error_data == "DVCACTNSPTD":
            _LOGGER.warning(
                "Device action not supported for %s (id: %s)... (SKU: %s), (Model: %s). Report to maintainer",
                self._name,
                self._id,
                self._sku,
                self._device_model,
            )
        elif error_data == "DVCCOMMTO":
            _LOGGER.warning(
                "Device Communication Timeout for %s (id: %s)... The device "
                + "did not respond to the server within the prescribed delay. "
                + "(SKU: %s)",
                self._name,
                self._id,
                self._sku,
            )
        elif error_data == "SVCERR":
            _LOGGER.warning(
                "Service error, device not available retry later %s (id: %s): %s... (SKU: %s)",
                self._name,
                self._id,
                error_data,
                self._sku,
            )
            msg = await translate_error(self.hass, "update_stopped", name=self._name, id=self._id, sku=self._sku)
            if self._notify == "logging" or self._notify == "both":
                _LOGGER.warning(msg)
            if self._notify == "notification" or self._notify == "both":
                await async_notify_once_or_update(
                    self.hass,
                    msg,
                    title=f"Neviweb130 integration {VERSION}",
                    notification_id="neviweb130_update_stopped",
                )
            self._active = False
            self._snooze = time.time()
        elif error_data == "DVCBUSY":
            _LOGGER.warning(
                "Device busy can't reach (neviweb update ?), retry later %s (id: %s): %s...(SKU: %s)",
                self._name,
                self._id,
                error_data,
                self._sku,
            )
        elif error_data == "DVCUNVLB":
            if self._notify == "logging" or self._notify == "both":
                _LOGGER.warning(
                    "Device %s (id: %s) is disconnected from Neviweb: %s... (SKU: %s)",
                    self._name,
                    self._id,
                    error_data,
                    self._sku,
                )
                _LOGGER.warning(
                    "This device %s is de-activated and won't be updated for 20 minutes",
                    self._name,
                )
                _LOGGER.warning(
                    "You can re-activate device %s with "
                    + "service.neviweb130_set_activation or wait 20 minutes "
                    + "for update to restart or just restart HA",
                    self._name,
                )
            if self._notify == "notification" or self._notify == "both":
                msg = await translate_error(self.hass, "update_stopped", name=self._name, id=self._id, sku=self._sku)
                await async_notify_once_or_update(
                    self.hass,
                    msg,
                    title=f"Neviweb130 integration {VERSION}",
                    notification_id="neviweb130_device_error",
                )
            self._active = False
            self._snooze = time.time()
        else:
            msg = await translate_error(
                self.hass,
                "unknown_error",
                name=self._name,
                id=self._id,
                sku=self._sku,
                model=self._device_model,
                data=error_data,
            )
            _LOGGER.warning(msg)


class Neviweb130PowerSwitch(Neviweb130Switch):
    """Implementation of a Neviweb power controller switch, RM3250ZB connected to GT130 or Sedna."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._error_code = None

    @override
    async def async_update(self) -> None:
        if self._active:
            if self._is_load and self._family == "2506":
                LOAD_ATTRIBUTES = [
                    ATTR_WATTAGE,
                    ATTR_WATTAGE_INSTANT,
                    ATTR_TIMER,
                    ATTR_KEYPAD,
                    ATTR_DRSTATUS,
                    ATTR_RSSI,
                    ATTR_CONTROLLED_DEVICE,
                    ATTR_ERROR_CODE_SET1,
                ]
            else:
                LOAD_ATTRIBUTES = []
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            if self.safe_mode:
                _LOGGER.debug("Safe mode activated for %s", self._id)
                device_data = await async_safe_get_device_attributes(
                    self.hass,
                    self._client,
                    self._id,
                    attributes,
                    _LOGGER,
                    device_sku=self._sku,
                    device_model=self._device_model,
                    firmware=self._firmware,
                )
            else:
                device_data = await self._client.async_get_device_attributes(self._id, attributes)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    self._onoff = device_data[ATTR_ONOFF]
                    if not self._is_sedna_load:
                        self._current_power_w = device_data[ATTR_WATTAGE_INSTANT]
                        self._wattage = device_data[ATTR_WATTAGE]
                        self._keypad = lock_to_ha(
                            STATE_KEYPAD_STATUS if device_data[ATTR_KEYPAD] == STATE_KEYPAD_STATUS else "locked"
                        )
                        self._power_timer = neviweb_to_ha_timer(device_data[ATTR_TIMER])
                        if ATTR_DRSTATUS in device_data:
                            self._drstatus_active = device_data[ATTR_DRSTATUS][ATTR_DRACTIVE]
                            self._drstatus_optout = device_data[ATTR_DRSTATUS][ATTR_OPTOUT]
                            self._drstatus_onoff = device_data[ATTR_DRSTATUS][ATTR_ONOFF]
                        if (
                            ATTR_ERROR_CODE_SET1 in device_data
                            and device_data[ATTR_ERROR_CODE_SET1]
                            and device_data[ATTR_ERROR_CODE_SET1].get("raw", 0) != 0
                        ):
                            self._error_code = device_data[ATTR_ERROR_CODE_SET1]["raw"]
                            msg = await translate_error(
                                self.hass,
                                "error_code",
                                code=device_data[ATTR_ERROR_CODE_SET1]["raw"],
                                message="",
                                name=self._name,
                                id=self._id,
                                sku=self._sku,
                            )
                            await async_notify_critical(
                                self.hass,
                                msg,
                                title=f"Neviweb130 integration {VERSION}",
                                notification_id="neviweb130_error_code",
                            )
                        if ATTR_RSSI in device_data:
                            self._rssi = device_data[ATTR_RSSI]
                        self._controlled_device = neviweb_to_ha_controlled(device_data[ATTR_CONTROLLED_DEVICE])

                else:
                    _LOGGER.warning(
                        "Error in reading device %s: (%s)",
                        self._name,
                        device_data,
                    )
            else:
                await self.async_log_error(device_data["error"]["code"])
            await self.async_do_stat(start)
        else:
            if time.time() - self._snooze > SNOOZE_TIME:
                self._active = True
                if self._notify == "notification" or self._notify == "both":
                    msg = await translate_error(self.hass, "update_restarted", name=self._name, sku=self._sku)
                    await async_notify_once_or_update(
                        self.hass,
                        msg,
                        title=f"Neviweb130 integration {VERSION}",
                        notification_id="neviweb130_update_restarted",
                    )

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update({"onOff": self._onoff})
        if not self._is_sedna_load:
            data.update(
                {
                    "controlled_device": self._controlled_device,
                    "wattage": self._wattage,
                    "wattage_instant": self._current_power_w,
                    "total_kwh_count": self._total_kwh_count,
                    "monthly_kwh_count": self._monthly_kwh_count,
                    "daily_kwh_count": self._daily_kwh_count,
                    "hourly_kwh_count": self._hourly_kwh_count,
                    "hourly_kwh": self._hour_kwh,
                    "daily_kwh": self._today_kwh,
                    "monthly_kwh": self._month_kwh,
                    "last_energy_stat_update": self._mark,
                    "keypad": self._keypad,
                    "power_timer": self._power_timer,
                    "eco_status": self._drstatus_active,
                    "eco_optOut": self._drstatus_optout,
                    "eco_onoff": self._drstatus_onoff,
                    "error_code": self._error_code,
                    "rssi": self._rssi,
                }
            )
        data.update(
            {
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": self._active,
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )

        return data


class Neviweb130WifiPowerSwitch(Neviweb130Switch):
    """Implementation of a Neviweb power controller switch, RM3250WF 40A."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._error_code = None
        self._wifirssi = None

    @override
    async def async_update(self) -> None:
        if self._active:
            LOAD_ATTRIBUTES = [
                ATTR_CONTROLLED_DEVICE,
                ATTR_DRSTATUS,
                ATTR_ERROR_CODE_SET1,
                ATTR_SYSTEM_MODE,
                ATTR_TIMER,
                ATTR_WIFI,
                ATTR_WIFI_KEYPAD,
                ATTR_WIFI_WATT_NOW,
                ATTR_WIFI_WATTAGE,
            ]
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            if self.safe_mode:
                _LOGGER.debug("Safe mode activated for %s", self._id)
                device_data = await async_safe_get_device_attributes(
                    self.hass,
                    self._client,
                    self._id,
                    attributes,
                    _LOGGER,
                    device_sku=self._sku,
                    device_model=self._device_model,
                    firmware=self._firmware,
                )
            else:
                device_data = await self._client.async_get_device_attributes(self._id, attributes)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)
            if "error" not in device_data:
                if "errorCode" not in device_data:
                    onoff = device_data[ATTR_ONOFF]
                    if not ignore_early_update(self._name, self._last_change, ATTR_ONOFF, onoff):
                        self._onoff = onoff
                    self._mode = device_data[ATTR_SYSTEM_MODE]
                    wattage = device_data.get(ATTR_WIFI_WATT_NOW)
                    self._current_power_w = wattage.get("value")
                    self._wattage = device_data[ATTR_WIFI_WATTAGE]
                    self._keypad = lock_to_ha(
                        STATE_KEYPAD_STATUS if device_data[ATTR_WIFI_KEYPAD] == STATE_KEYPAD_STATUS else "locked"
                    )
                    if ATTR_DRSTATUS in device_data:
                        self._drstatus_active = device_data[ATTR_DRSTATUS][ATTR_DRACTIVE]
                        self._drstatus_optout = device_data[ATTR_DRSTATUS][ATTR_OPTOUT]
                        self._drstatus_onoff = device_data[ATTR_DRSTATUS][ATTR_ONOFF]
                    if (
                        ATTR_ERROR_CODE_SET1 in device_data
                        and device_data[ATTR_ERROR_CODE_SET1]
                        and device_data[ATTR_ERROR_CODE_SET1].get("raw", 0) != 0
                    ):
                        self._error_code = device_data[ATTR_ERROR_CODE_SET1]["raw"]
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=str(device_data[ATTR_ERROR_CODE_SET1]["raw"]),
                            message="",
                            name=self._name,
                            id=self._id,
                            sku=self._sku,
                        )
                        await async_notify_critical(
                            self.hass,
                            msg,
                            title=f"Neviweb130 integration {VERSION}",
                            notification_id="neviweb130_error_code",
                        )
                    else:
                        self._error_code = 0
                    self._wifirssi = device_data.get(ATTR_WIFI, self._wifirssi)
                    self._controlled_device = neviweb_to_ha_controlled(device_data[ATTR_CONTROLLED_DEVICE])
                    self._power_timer = neviweb_to_ha_timer(device_data[ATTR_TIMER])

                else:
                    _LOGGER.warning(
                        "Error in reading device %s: (%s)",
                        self._name,
                        device_data,
                    )
            else:
                await self.async_log_error(device_data["error"]["code"])
            await self.async_do_stat(start)
        else:
            if time.time() - self._snooze > SNOOZE_TIME:
                self._active = True
                if self._notify == "notification" or self._notify == "both":
                    msg = await translate_error(self.hass, "update_restarted", name=self._name, sku=self._sku)
                    await async_notify_once_or_update(
                        self.hass,
                        msg,
                        title=f"Neviweb130 integration {VERSION}",
                        notification_id="neviweb130_update_restarted",
                    )

    @property
    def wifirssi(self):
        if self._wifirssi is not None:
            return self._wifirssi
        return None

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "onOff": self._onoff,
                "mode": self._mode,
                "controlled_device": self._controlled_device,
                "wattage": self._wattage,
                "wattage_instant": self._current_power_w,
                "total_kwh_count": self._total_kwh_count,
                "monthly_kwh_count": self._monthly_kwh_count,
                "daily_kwh_count": self._daily_kwh_count,
                "hourly_kwh_count": self._hourly_kwh_count,
                "hourly_kwh": self._hour_kwh,
                "daily_kwh": self._today_kwh,
                "monthly_kwh": self._month_kwh,
                "last_energy_stat_update": self._mark,
                "keypad": self._keypad,
                "power_timer": self._power_timer,
                "eco_status": self._drstatus_active,
                "eco_optOut": self._drstatus_optout,
                "eco_onoff": self._drstatus_onoff,
                "error_code": self._error_code,
                "rssi": self._wifirssi,
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": self._active,
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )
        return data


class Neviweb130TankPowerSwitch(Neviweb130Switch):
    """Implementation of a Neviweb water heater power controller switch, RM3500ZB."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._cold_load_status = None
        self._consumption = None
        self._consumption_time = None
        self._drstatus_optout_reason = "off"
        self._error_code = None
        self._temperature = None
        self._water_leak_status = None
        self._water_temp_protec = None
        self._water_temp_time = None
        self._watt_time_on = None

    @override
    async def async_update(self) -> None:
        if self._active:
            LOAD_ATTRIBUTES = [
                ATTR_WATER_LEAK_STATUS,
                ATTR_ROOM_TEMPERATURE,
                ATTR_ERROR_CODE_SET1,
                ATTR_WATTAGE,
                ATTR_WATTAGE_INSTANT,
                ATTR_COLD_LOAD_PICKUP_STATUS,
                ATTR_TANK_SIZE,
                ATTR_WATER_TEMP_MIN,
                ATTR_WATT_TIME_ON,
                ATTR_DR_WATER_TEMP_TIME,
                ATTR_RSSI,
                ATTR_DRSTATUS,
                ATTR_DR_PROTEC_STATUS,
                ATTR_COLD_LOAD_PICKUP_REMAIN_TIME,
                ATTR_WATER_TEMP_PROTEC,
            ]
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            if self.safe_mode:
                _LOGGER.debug("Safe mode activated for %s", self._id)
                device_data = await async_safe_get_device_attributes(
                    self.hass,
                    self._client,
                    self._id,
                    attributes,
                    _LOGGER,
                    device_sku=self._sku,
                    device_model=self._device_model,
                    firmware=self._firmware,
                )
            else:
                device_data = await self._client.async_get_device_attributes(self._id, attributes)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    self._onoff = device_data[ATTR_ONOFF]
                    water_leak_status = device_data.get(ATTR_WATER_LEAK_STATUS)
                    if water_leak_status == "probe":
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=water_leak_status,
                            message="Leak sensor disconnected",
                            name=self._name,
                            id=self._id,
                            sku=self._sku,
                        )
                        await async_notify_critical(
                            self.hass,
                            msg,
                            title=f"Neviweb130 integration {VERSION}",
                            notification_id="neviweb130_error_code",
                        )
                        self._water_leak_status = water_leak_status
                    elif water_leak_status is not None:
                        self._water_leak_status = STATE_WATER_LEAK if water_leak_status == STATE_WATER_LEAK else "ok"
                    self._water_temp = device_data[ATTR_ROOM_TEMPERATURE]
                    if (
                        ATTR_ERROR_CODE_SET1 in device_data
                        and device_data[ATTR_ERROR_CODE_SET1]
                        and device_data[ATTR_ERROR_CODE_SET1].get("raw", 0) != 0
                    ):
                        self._error_code = device_data[ATTR_ERROR_CODE_SET1]["raw"]
                        message = None
                        match self._error_code:
                            case 32:
                                message = "Temperature sensor disconnected"
                            case 64:
                                message = "Leak sensor disconnected"
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=str(device_data[ATTR_ERROR_CODE_SET1]["raw"]),
                            message=message,
                            name=self._name,
                            id=self._id,
                            sku=self._sku,
                        )
                        await async_notify_critical(
                            self.hass,
                            msg,
                            title=f"Neviweb130 integration {VERSION}",
                            notification_id="neviweb130_error_code",
                        )
                    else:
                        self._error_code = 0
                    self._wattage = device_data[ATTR_WATTAGE]
                    self._current_power_w = device_data[ATTR_WATTAGE_INSTANT]
                    self._cold_load_status = device_data[ATTR_COLD_LOAD_PICKUP_STATUS]
                    self._cold_load_remaining_time = device_data[ATTR_COLD_LOAD_PICKUP_REMAIN_TIME]
                    self._rssi = device_data[ATTR_RSSI]
                    self._tank_size = neviweb_to_ha_size(device_data[ATTR_TANK_SIZE])
                    if ATTR_DRSTATUS in device_data:
                        self._drstatus_active = device_data[ATTR_DRSTATUS][ATTR_DRACTIVE]
                        self._drstatus_optout = device_data[ATTR_DRSTATUS][ATTR_OPTOUT]
                        self._drstatus_onoff = device_data[ATTR_DRSTATUS][ATTR_ONOFF]
                        self._drstatus_optout_reason = device_data[ATTR_DRSTATUS]["optOutReason"]
                    self._water_temp_min = neviweb_to_ha_temp(device_data[ATTR_WATER_TEMP_MIN])
                    self._water_temp_protec = device_data[ATTR_WATER_TEMP_PROTEC]
                    self._watt_time_on = device_data[ATTR_WATT_TIME_ON]
                    self._water_temp_time = device_data[ATTR_DR_WATER_TEMP_TIME]
                    dr_protec = device_data.get(ATTR_DR_PROTEC_STATUS, {})
                    self._temperature = dr_protec.get("temperature", self._temperature)
                    self._consumption = dr_protec.get("consumption", self._consumption)
                    self._consumption_time = dr_protec.get("consumptionOverTime", self._consumption_time)

                else:
                    _LOGGER.warning(
                        "Error in reading device %s: (%s)",
                        self._name,
                        device_data,
                    )
            else:
                await self.async_log_error(device_data["error"]["code"])
            await self.async_do_stat(start)
        else:
            if time.time() - self._snooze > SNOOZE_TIME:
                self._active = True
                if self._notify == "notification" or self._notify == "both":
                    msg = await translate_error(self.hass, "update_restarted", name=self._name, sku=self._sku)
                    await async_notify_once_or_update(
                        self.hass,
                        msg,
                        title=f"Neviweb130 integration {VERSION}",
                        notification_id="neviweb130_update_restarted",
                    )

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "onOff": self._onoff,
                "wattage": self._wattage,
                "wattage_instant": self._current_power_w,
                "total_kwh_count": self._total_kwh_count,
                "monthly_kwh_count": self._monthly_kwh_count,
                "daily_kwh_count": self._daily_kwh_count,
                "hourly_kwh_count": self._hourly_kwh_count,
                "hourly_kwh": self._hour_kwh,
                "daily_kwh": self._today_kwh,
                "monthly_kwh": self._month_kwh,
                "last_energy_stat_update": self._mark,
                "water_leak_status": self._water_leak_status,
                "water_temperature": self._water_temp,
                "cold_load_pickup_status": self._cold_load_status,
                "cold_load_remaining_time": (
                    format_remaining_time(self._cold_load_remaining_time)
                    if self._cold_load_remaining_time is not None
                    else None
                ),
                "tank_size": self._tank_size,
                "eco_status": self._drstatus_active,
                "eco_optOut": self._drstatus_optout,
                "eco_onoff": self._drstatus_onoff,
                "eco_optout_reason": self._drstatus_optout_reason,
                "water_temp_min": self._water_temp_min,
                "water_time_on": self._watt_time_on,
                "water_temp_time": self._water_temp_time,
                "water_temp_protection_type": self._water_temp_protec,
                "protection_Temperature": self._temperature,
                "protection_Consumption": self._consumption,
                "protection_consumption_overtime": self._consumption_time,
                "error_code": self._error_code,
                "rssi": self._rssi,
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": self._active,
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )
        return data


class Neviweb130WifiTankPowerSwitch(Neviweb130Switch):
    """Implementation of a Neviweb Wi-Fi power controller switch, RM3500WF and RM3510WF."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._away_action = None
        self._away_payload = None
        self._cold_load_status = None
        self._cold_load_temp = None
        self._drstatus_power_abs = "off"
        self._drstatus_power_rel = "off"
        self._drstatus_setpoint = "off"
        self._error_code = None
        self._leg_status_consumption = None
        self._leg_status_over_time = None
        self._leg_status_temp = None
        self._water_leak_closure_conf = None
        self._water_leak_disconnected_status = None
        self._water_leak_status = None
        self._water_tank_on = None
        self._water_temp_protec = None
        self._water_temp_time = None

    @override
    async def async_update(self) -> None:
        if self._active:
            LOAD_ATTRIBUTES = [
                ATTR_WATER_LEAK_ALARM_STATUS,
                ATTR_WATER_TEMPERATURE,
                ATTR_WATER_LEAK_DISCONNECTED_STATUS,
                ATTR_ERROR_CODE_SET1,
                ATTR_WIFI_WATTAGE,
                ATTR_WIFI_WATT_NOW,
                ATTR_COLD_LOAD_PICKUP_STATUS,
                ATTR_TANK_SIZE,
                ATTR_MIN_WATER_TEMP,
                ATTR_WATER_TANK_ON,
                ATTR_WATER_TEMP_TIME,
                ATTR_WIFI,
                ATTR_DRSTATUS,
                ATTR_LEG_PROTEC_STATUS,
                ATTR_COLD_LOAD_PICKUP_REMAIN_TIME,
                ATTR_SYSTEM_MODE,
                ATTR_COLD_LOAD_PICKUP_TEMP,
                ATTR_LEAK_CLOSURE_CONFIG,
                ATTR_AWAY_ACTION,
                ATTR_WATER_TEMP_PROTEC,
            ]
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s: %s", self._name, attributes)
            if self.safe_mode:
                _LOGGER.debug("Safe mode activated for %s", self._id)
                device_data = await async_safe_get_device_attributes(
                    self.hass,
                    self._client,
                    self._id,
                    attributes,
                    _LOGGER,
                    device_sku=self._sku,
                    device_model=self._device_model,
                    firmware=self._firmware,
                )
            else:
                device_data = await self._client.async_get_device_attributes(self._id, attributes)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    onoff = device_data[ATTR_ONOFF]
                    if not ignore_early_update(self._name, self._last_change, ATTR_ONOFF, onoff):
                        self._onoff = onoff
                    self._water_leak_status = device_data[ATTR_WATER_LEAK_ALARM_STATUS]
                    if device_data[ATTR_WATER_LEAK_DISCONNECTED_STATUS] == "probe":
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=device_data[ATTR_WATER_LEAK_DISCONNECTED_STATUS],
                            message="Leak sensor disconnected",
                            name=self._name,
                            id=self._id,
                            sku=self._sku,
                        )
                        await async_notify_critical(
                            self.hass,
                            msg,
                            title=f"Neviweb130 integration {VERSION}",
                            notification_id="neviweb130_error_code",
                        )
                    else:
                        self._water_leak_disconnected_status = device_data[ATTR_WATER_LEAK_DISCONNECTED_STATUS]
                    self._water_temp = device_data[ATTR_WATER_TEMPERATURE]
                    if (
                        ATTR_ERROR_CODE_SET1 in device_data
                        and device_data[ATTR_ERROR_CODE_SET1]
                        and device_data[ATTR_ERROR_CODE_SET1].get("raw", 0) != 0
                    ):
                        self._error_code = device_data[ATTR_ERROR_CODE_SET1]["raw"]
                        message = None
                        match self._error_code:
                            case 32:
                                message = "Temperature sensor disconnected"
                            case 64:
                                message = "Leak sensor disconnected"
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=str(device_data[ATTR_ERROR_CODE_SET1]["raw"]),
                            message=message,
                            name=self._name,
                            id=self._id,
                            sku=self._sku,
                        )
                        await async_notify_critical(
                            self.hass,
                            msg,
                            title=f"Neviweb130 integration {VERSION}",
                            notification_id="neviweb130_error_code",
                        )
                    else:
                        self._error_code = 0
                    if ATTR_DRSTATUS in device_data:
                        self._drstatus_active = device_data[ATTR_DRSTATUS][ATTR_DRACTIVE]
                        self._drstatus_optout = device_data[ATTR_DRSTATUS][ATTR_OPTOUT]
                        self._drstatus_onoff = device_data[ATTR_DRSTATUS][ATTR_ONOFF]
                        self._drstatus_power_abs = device_data[ATTR_DRSTATUS]["powerAbsolute"]
                        self._drstatus_power_rel = device_data[ATTR_DRSTATUS]["powerRelative"]
                        self._drstatus_setpoint = device_data[ATTR_DRSTATUS]["setpoint"]
                    self._current_power_w = device_data[ATTR_WIFI_WATT_NOW]["value"]
                    self._wattage = device_data[ATTR_WIFI_WATTAGE]["value"]
                    self._cold_load_status = device_data[ATTR_COLD_LOAD_PICKUP_STATUS]
                    self._cold_load_temp = device_data[ATTR_COLD_LOAD_PICKUP_TEMP]
                    self._cold_load_remaining_time = device_data[ATTR_COLD_LOAD_PICKUP_REMAIN_TIME]
                    self._rssi = device_data[ATTR_WIFI]
                    self._mode = device_data[ATTR_SYSTEM_MODE]
                    self._tank_size = neviweb_to_ha_size(device_data[ATTR_TANK_SIZE])
                    self._away_action = device_data[ATTR_AWAY_ACTION]["action"]
                    self._away_payload = device_data[ATTR_AWAY_ACTION]["actionPayload"]
                    self._leg_status_temp = device_data[ATTR_LEG_PROTEC_STATUS]["temperature"]
                    self._leg_status_consumption = device_data[ATTR_LEG_PROTEC_STATUS]["consumption"]
                    self._leg_status_over_time = device_data[ATTR_LEG_PROTEC_STATUS]["consumptionOverTime"]
                    self._water_temp_min = neviweb_to_ha_temp(device_data[ATTR_MIN_WATER_TEMP])
                    self._water_tank_on = device_data[ATTR_WATER_TANK_ON]
                    self._water_temp_time = device_data[ATTR_WATER_TEMP_TIME]
                    self._water_temp_protec = device_data[ATTR_WATER_TEMP_PROTEC]
                    self._water_leak_closure_conf = device_data[ATTR_LEAK_CLOSURE_CONFIG]

                else:
                    _LOGGER.warning(
                        "Error in reading device %s: (%s)",
                        self._name,
                        device_data,
                    )
            else:
                await self.async_log_error(device_data["error"]["code"])
            await self.async_do_stat(start)
        else:
            if time.time() - self._snooze > SNOOZE_TIME:
                self._active = True
                if self._notify == "notification" or self._notify == "both":
                    msg = await translate_error(self.hass, "update_restarted", name=self._name, sku=self._sku)
                    await async_notify_once_or_update(
                        self.hass,
                        msg,
                        title=f"Neviweb130 integration {VERSION}",
                        notification_id="neviweb130_update_restarted",
                    )

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "onOff": self._onoff,
                "wattage": self._wattage,
                "wattage_instant": self._current_power_w,
                "total_kwh_count": self._total_kwh_count,
                "monthly_kwh_count": self._monthly_kwh_count,
                "daily_kwh_count": self._daily_kwh_count,
                "hourly_kwh_count": self._hourly_kwh_count,
                "hourly_kwh": self._hour_kwh,
                "daily_kwh": self._today_kwh,
                "monthly_kwh": self._month_kwh,
                "last_energy_stat_update": self._mark,
                "water_leak_status": self._water_leak_status,
                "water_leak_disconect_status": self._water_leak_disconnected_status,
                "water_leak_closure_config": self._water_leak_closure_conf,
                "water_temperature": self._water_temp,
                "cold_load_pickup_status": self._cold_load_status,
                "cold_load_remaining_time": (
                    format_remaining_time(self._cold_load_remaining_time)
                    if self._cold_load_remaining_time is not None
                    else None
                ),
                "cold_load_temperature": self._cold_load_temp,
                "tank_size": self._tank_size,
                "eco_status": self._drstatus_active,
                "eco_optOut": self._drstatus_optout,
                "eco_onoff": self._drstatus_onoff,
                "eco_setpoint": self._drstatus_setpoint,
                "eco_power_absolute": self._drstatus_power_abs,
                "eco_power_relative": self._drstatus_power_rel,
                "water_temp_min": self._water_temp_min,
                "water_time_on": self._water_tank_on,
                "water_temp_time": self._water_temp_time,
                "water_temp_protection_type": self._water_temp_protec,
                "away_action": self._away_action,
                "away_action_payload": self._away_payload,
                "mode": self._mode,
                "leg_status_temperature": self._leg_status_temp,
                "leg_status_consumption": self._leg_status_consumption,
                "leg_status_consumption_over_time": self._leg_status_over_time,
                "error_code": self._error_code,
                "rssi": self._rssi,
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": self._active,
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )
        return data


class Neviweb130ControllerSwitch(Neviweb130Switch):
    """Implementation of a Neviweb multi controller switch, MC3100ZB connected to GT130 or Sedna."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._batt_info = None
        self._batt_percent_normal = None
        self._batt_status_normal = None
        self._battery_status = None
        self._ext_temp = None
        self._humidity = None
        self._input2_status = None
        self._input_status = None
        self._low_temp_status: bool | None = None

    @override
    async def async_update(self) -> None:
        if self._active:
            if self._is_zb_control:
                NAME_ATTRIBUTES = [
                    ATTR_NAME_1,
                    ATTR_NAME_2,
                    ATTR_OUTPUT_NAME_1,
                    ATTR_OUTPUT_NAME_2,
                ]
            else:
                NAME_ATTRIBUTES = [
                    ATTR_NAME_1,
                    ATTR_OUTPUT_NAME_1,
                ]
            if self._is_zb_control:
                if self._firmware == "0.1.1":
                    LOAD_ATTRIBUTES = [
                        ATTR_ONOFF2,
                        ATTR_BATTERY_VOLTAGE,
                        ATTR_BATTERY_STATUS,
                        ATTR_EXT_TEMP,
                        ATTR_REL_HUMIDITY,
                        ATTR_INPUT_STATUS,
                        ATTR_INPUT2_STATUS,
                        ATTR_ROOM_TEMPERATURE,
                        ATTR_TIMER,
                        ATTR_TIMER2,
                        ATTR_RSSI,
                        ATTR_BATT_INFO,
                        ATTR_INPUT_1_ON_DELAY,
                        ATTR_INPUT_2_ON_DELAY,
                        ATTR_INPUT_1_OFF_DELAY,
                        ATTR_INPUT_2_OFF_DELAY,
                        ATTR_BATT_PERCENT_NORMAL,
                        ATTR_BATT_STATUS_NORMAL,
                        ATTR_DRSTATUS,
                        ATTR_TEMP_ALERT,
                        ATTR_LOW_TEMP_STATUS,
                    ]
                else:
                    LOAD_ATTRIBUTES = [
                        ATTR_ONOFF2,
                        ATTR_BATTERY_VOLTAGE,
                        ATTR_BATTERY_STATUS,
                        ATTR_EXT_TEMP,
                        ATTR_REL_HUMIDITY,
                        ATTR_INPUT_STATUS,
                        ATTR_INPUT2_STATUS,
                        ATTR_ROOM_TEMPERATURE,
                        ATTR_TIMER,
                        ATTR_TIMER2,
                        ATTR_RSSI,
                    ]
            if self._is_sedna_control:
                LOAD_ATTRIBUTES = [
                    ATTR_INPUT_STATUS,
                    ATTR_BATTERY_VOLTAGE,
                    ATTR_BATT_INFO,
                ]

            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES + NAME_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            if self.safe_mode:
                _LOGGER.debug("Safe mode activated for %s", self._id)
                device_data = await async_safe_get_device_attributes(
                    self.hass,
                    self._client,
                    self._id,
                    attributes,
                    _LOGGER,
                    device_sku=self._sku,
                    device_model=self._device_model,
                    firmware=self._firmware,
                )
            else:
                device_data = await self._client.async_get_device_attributes(self._id, attributes)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    if self._is_zb_control or self._is_sedna_control:
                        self._onoff = device_data[ATTR_ONOFF]
                        self._input_status = device_data[ATTR_INPUT_STATUS]
                        self._battery_voltage = (
                            device_data[ATTR_BATTERY_VOLTAGE] if device_data[ATTR_BATTERY_VOLTAGE] is not None else 0
                        )
                        self._batt_info = device_data.get(ATTR_BATT_INFO, self._batt_info)
                        self._input_name_1 = device_data[ATTR_NAME_1]
                        self._output_name_1 = device_data[ATTR_OUTPUT_NAME_1]
                    if self._is_zb_control:
                        self._onoff2 = device_data[ATTR_ONOFF2]
                        self._battery_status = device_data[ATTR_BATTERY_STATUS]
                        self._input2_status = device_data[ATTR_INPUT2_STATUS]
                        self._humidity = device_data[ATTR_REL_HUMIDITY]
                        self._room_temp = device_data[ATTR_ROOM_TEMPERATURE]
                        self._ext_temp = device_data[ATTR_EXT_TEMP]
                        self._timer = neviweb_to_ha_timer(device_data[ATTR_TIMER])
                        self._timer2 = neviweb_to_ha_timer(device_data[ATTR_TIMER2])
                        input_1_on_delay = device_data.get(ATTR_INPUT_1_ON_DELAY)
                        if input_1_on_delay is not None:
                            self._input_1_on_delay = neviweb_to_ha_delay(input_1_on_delay)
                        input_2_on_delay = device_data.get(ATTR_INPUT_2_ON_DELAY)
                        if input_2_on_delay is not None:
                            self._input_2_on_delay = neviweb_to_ha_delay(input_2_on_delay)
                        input_1_off_delay = device_data.get(ATTR_INPUT_1_OFF_DELAY)
                        if input_1_off_delay is not None:
                            self._input_1_off_delay = neviweb_to_ha_delay(input_1_off_delay)
                        input_2_off_delay = device_data.get(ATTR_INPUT_2_OFF_DELAY)
                        if input_2_off_delay is not None:
                            self._input_2_off_delay = neviweb_to_ha_delay(input_2_off_delay)
                        self._batt_percent_normal = device_data.get(
                            ATTR_BATT_PERCENT_NORMAL,
                            self._batt_percent_normal,
                        )
                        self._batt_status_normal = device_data.get(ATTR_BATT_STATUS_NORMAL, self._batt_status_normal)
                        self._rssi = device_data.get(ATTR_RSSI, self._rssi)
                        self._temp_alert = device_data.get(ATTR_TEMP_ALERT, self._temp_alert)
                        self._low_temp_status = device_data.get(ATTR_LOW_TEMP_STATUS, self._low_temp_status)
                        self._input_name_2 = device_data[ATTR_NAME_2]
                        self._output_name_2 = device_data[ATTR_OUTPUT_NAME_2]
                        self._have_stat = False
                        if ATTR_DRSTATUS in device_data:
                            self._drstatus_active = device_data[ATTR_DRSTATUS][ATTR_DRACTIVE]
                            self._drstatus_onOff = device_data[ATTR_DRSTATUS][ATTR_ONOFF]

                else:
                    _LOGGER.warning(
                        "Error in reading device %s: (%s)",
                        self._name,
                        device_data,
                    )
            else:
                await self.async_log_error(device_data["error"]["code"])
        else:
            if time.time() - self._snooze > SNOOZE_TIME:
                self._active = True
                if self._notify == "notification" or self._notify == "both":
                    msg = await translate_error(self.hass, "update_restarted", name=self._name, sku=self._sku)
                    await async_notify_once_or_update(
                        self.hass,
                        msg,
                        title=f"Neviweb130 integration {VERSION}",
                        notification_id="neviweb130_update_restarted",
                    )

    @property
    def input1_status(self) -> str | None:
        return self._input_status

    @property
    def input2_status(self) -> str | None:
        return self._input2_status

    @property
    def room_temperature(self) -> float | None:
        return self._room_temp

    @property
    def extern_temperature(self) -> float | None:
        return self._ext_temp

    @property
    def low_temp_status(self):
        if self._low_temp_status:
            return True
        return False

    @property
    def room_humidity(self):
        return self._humidity

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "onOff": self._onoff,
                "input1_status": self._input_status,
                "battery_voltage": self._battery_voltage,
                "battery_display_info": self._batt_info,
                "input1_name": self._input_name_1,
                "output1_name": self._output_name_1,
            }
        )
        if self._is_zb_control:
            data.update(
                {
                    "battery_level": voltage_to_percentage(self._battery_voltage, 2),
                    "battery_status": self._battery_status,
                    "battery_percent_normalized": self._batt_percent_normal,
                    "battery_status_normalized": self._batt_status_normal,
                    "extern_temperature": self._ext_temp,
                    "room_temperature": self._room_temp,
                    "room_humidity": self._humidity,
                    "timer": self._timer,
                    "timer2": self._timer2,
                    "input2_status": self._input2_status,
                    "onOff2": self._onoff2,
                    "eco_status": self._drstatus_active,
                    "eco_onOff": self._drstatus_onOff,
                    "input1_on_delay": self._input_1_on_delay,
                    "input2_on_delay": self._input_2_on_delay,
                    "input1_off_delay": self._input_1_off_delay,
                    "input2_off_delay": self._input_2_off_delay,
                    "input2_name": self._input_name_2,
                    "output2_name": self._output_name_2,
                    "temp_alert": "active" if self._temp_alert == 5 else "inactive",
                    "low_temp_status": self._low_temp_status,
                    "rssi": self._rssi,
                }
            )
        data.update(
            {
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": self._active,
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )

        return data


class Neviweb130DeviceAttributeSwitch(CoordinatorEntity[Neviweb130Coordinator], SwitchEntity):
    """Representation of a specific Neviweb130 device attribute switch."""

    _attr_has_entity_name = True
    _attr_should_poll = True

    _ATTRIBUTE_METHODS = {
        "action_close": lambda self, state: self._client.async_set_sensor_closure_action(self._id, state),
        "alert_temp": lambda self, state: self._client.async_set_switch_temp_alert(self._id, 1 if state else 0),
        "aux_heat_config": lambda self, state: self._client.async_set_aux_config(self._id, "slave" if state else "off"),
        "batt_alert": lambda self, state: self._client.async_set_battery_alert(self._id, state),
        "fuel_alert": lambda self, state: self._client.async_set_fuel_alert(self._id, state),
        "gfci_alert": lambda self, state: self._client.async_set_gfci_alert(self._id, state),
        "leak_alert": lambda self, state: self._client.async_set_sensor_leak_alert(self._id, state),
        "onOff2": lambda self, state: self._client.async_set_onoff2(self._id, "on" if state else "off"),
        "refuel_alert": lambda self, state: self._client.async_set_refuel_alert(self._id, state),
        "safe_mode": lambda self, state: self._client.async_set_safe_mode(self._id, state),
        "temperature_alert": lambda self, state: self._client.async_set_valve_temp_alert(self._id, 1 if state else 0),
        "temp_alert": lambda self, state: self._client.async_set_sensor_temp_alert(self._id, state),
        "valve_alert": lambda self, state: self._client.async_set_valve_alert(
            self._id, state, self.is_zb_valve, self.is_zb_mesh_valve
        ),
        # ...
    }

    def __init__(
        self,
        client: Neviweb130Client,
        device: dict,
        device_name: str,
        attribute: str,
        device_id: str,
        device_type: str,
        attr_info: DeviceInfo,
        coordinator: Neviweb130Coordinator,
        entity_description: Neviweb130SwitchEntityDescription,
        entry: ConfigEntry,
    ):
        """Initialize the switch."""
        super().__init__(coordinator)
        self.coordinator = coordinator
        self.entity_description: Neviweb130SwitchEntityDescription = entity_description
        self._client = client
        self._device = device
        self._entry = entry
        self._id = str(device.get("id"))
        self._device_name = device_name
        self._attribute = entity_description.key
        self._device_id = device_id
        self._device_type = device_type
        self._state = None
        self._attr_device_info = attr_info
        self._attr_friendly_name = f"{self._device.get('friendly_name')} {attribute.replace('_', ' ').capitalize()}"
        self._attr_icon = entity_description.icon
        self._attr_device_class = entity_description.device_class
        self._attr_unique_id = f"{entry.entry_id}_{self._device_id}_{entity_description.key}"

        _LOGGER.debug("device = %s", self._device)

    @property
    def unique_id(self):
        """Return a unique ID."""
        return self._attr_unique_id

    @property
    def is_zb_valve(self):
        """Return True if device is a HC device"""
        device_obj = self.coordinator.data.get(self._id)
        return device_obj.get("is_zb_valve", False) if device_obj else False

    @property
    def is_zb_mesh_valve(self):
        """Return True if device is a HC device"""
        device_obj = self.coordinator.data.get(self._id)
        return device_obj.get("is_zb_mesh_valve", False) if device_obj else False

    @property
    def device_id(self):
        """Return device_id."""
        return self._device_id

    @property
    def is_on(self) -> bool:
        device_obj = self.coordinator.data.get(self._id)
        if device_obj and self._attribute in device_obj:
            return bool(device_obj.get(self._attribute))
        return False

    @property
    def extra_state_attributes(self) -> dict:
        """Return the state attributes of the switch."""
        return {"device_id": self._attr_unique_id}

    async def _set_state(self, state: bool):
        """Set attribute state true or False."""
        method = self._ATTRIBUTE_METHODS.get(self._attribute)
        if method is None:
            _LOGGER.error("No method defined for attribute '%s'", self._attribute)
            return

        try:
            success = await method(self, state)
            if success:
                _LOGGER.debug("Successfully set '%s' to %s", self._attribute, state)
                await self.coordinator.async_request_refresh()
            else:
                _LOGGER.warning("Failed to set '%s' to %s", self._attribute, state)

        except (ClientError, TimeoutError, OSError, SilentAttributeIgnoreError, HomeAssistantError) as err:
            _LOGGER.exception(
                "Error while setting '%s' to %s: %s",
                self._attribute,
                state,
                err,
            )

    async def async_turn_on(self, **kwargs):
        """Turn the switch device on."""
        attribute = self._attribute

        # Fire an issue if attribute is risky
        if attribute in RISKY_ATTRIBUTES:
            create_risky_issue(self.hass, self.entity_id, attribute, True)

        await self._set_state(True)

    async def async_turn_off(self, **kwargs):
        """Turn the switch device off."""
        attribute = self._attribute

        # Fire an issue if attribute is risky
        if attribute in RISKY_ATTRIBUTES:
            create_risky_issue(self.hass, self.entity_id, attribute, False)

        await self._set_state(False)
