"""
Support for Neviweb Zigbee valve connected via GT130 and Wi-Fi valves.

Water valves
model 3150 = VA4201WZ, sedna valve 1 inch via Wi-Fi
model 3150 = VA4200WZ, sedna valve 3/4 inch via Wi-Fi
model 3151 = VA4200ZB, sedna valve 3/4 inch via GT130, Zigbee
model 3153 = VA4220ZB, sedna 2e generation 3/4 inch, Zigbee
model 3150 = VA4220WZ, sedna 2e gen 3/4 inch
model 3155 = ACT4220WF-M, sedna multi-residential master valve 2e gen 3/4 inch, Wi-Fi
model 31532 = ACT4220ZB-M, sedna multi-residential slave valve 2e gen 3/4 inch, Zigbee
model 3150 = VA4220WF, sedna 2e generation 3/4 inch, Wi-Fi
model 3150 = VA4221WZ, sedna 2e gen 1 inch
model 3150 = VA4221WF, sedna 2e generation 1 inch, Wi-Fi
model 3155 = ACT4221WF-M, sedna multi-residential master valve 2e gen. 1 inch, Wi-Fi
model 31532 = ACT4221ZB-M, sedna multi-residential slave valve 2e gen. 1 inch, Zigbee

Flow sensors
FS4220 flow sensor 3/4 inch connected to sedna valve second gen
FS4221 flow sensor 1 inch connected to sedna valve second gen

For more details about this platform, please refer to the documentation at
https://www.sinopetech.com/en/support/#api
"""

from __future__ import annotations

import asyncio
import logging
import time
from enum import StrEnum
from threading import Lock
from typing import Any, Mapping, cast, override

import homeassistant.util.dt as dt_util
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.components.valve import ValveDeviceClass, ValveEntity, ValveEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_ACTIVE,
    ATTR_AWAY_ACTION,
    ATTR_BATT_ACTION_LOW,
    ATTR_BATT_ALERT,
    ATTR_BATT_PERCENT_NORMAL,
    ATTR_BATT_STATUS_NORMAL,
    ATTR_BATTERY_STATUS,
    ATTR_BATTERY_VOLTAGE,
    ATTR_CLOSE_VALVE,
    ATTR_ERROR_CODE_SET1,
    ATTR_FLOW_ALARM1,
    ATTR_FLOW_ALARM1_LENGTH,
    ATTR_FLOW_ALARM1_OPTION,
    ATTR_FLOW_ALARM1_PERIOD,
    ATTR_FLOW_ALARM2,
    ATTR_FLOW_ALARM_TIMER,
    ATTR_FLOW_ENABLED,
    ATTR_FLOW_METER_CONFIG,
    ATTR_FLOW_MODEL_CONFIG,
    ATTR_FLOW_THRESHOLD,
    ATTR_MOTOR_POS,
    ATTR_MOTOR_TARGET,
    ATTR_OCCUPANCY_SENSOR_DELAY,
    ATTR_ONOFF,
    ATTR_POWER_SUPPLY,
    ATTR_RSSI,
    ATTR_STM8_ERROR,
    ATTR_TEMP_ACTION_LOW,
    ATTR_TEMP_ALARM,
    ATTR_TEMP_ALERT,
    ATTR_TRIGGER_ALARM,
    ATTR_VALVE_CLOSURE,
    ATTR_VALVE_INFO,
    ATTR_WATER_LEAK_STATUS,
    ATTR_WIFI,
    DOMAIN,
    ICON_URL,
    MODE_AUTO,
    MODE_MANUAL,
    MODE_OFF,
    SERVICE_SET_ACTIVATION,
    SERVICE_SET_FLOW_ALARM_DISABLE_TIMER,
    SERVICE_SET_FLOW_METER_DELAY,
    SERVICE_SET_FLOW_METER_MODEL,
    SERVICE_SET_FLOW_METER_OPTIONS,
    SERVICE_SET_POWER_SUPPLY,
    SERVICE_SET_VALVE_ALERT,
    SERVICE_SET_VALVE_TEMP_ALERT,
    STATE_VALVE_STATUS,
    VERSION,
)
from .devices import save_devices
from .helpers import (
    NamingHelper,
    async_notify_critical,
    async_notify_once_or_update,
    async_safe_get_device_attributes,
    file_exists,
    ignore_early_update,
    safe_number,
    translate_error,
)
from .schema import (
    HA_TO_NEVIWEB_DELAY,
    HA_TO_NEVIWEB_DURATION,
    SET_ACTIVATION_SCHEMA,
    SET_FLOW_ALARM_DISABLE_TIMER_SCHEMA,
    SET_FLOW_METER_DELAY_SCHEMA,
    SET_FLOW_METER_MODEL_SCHEMA,
    SET_FLOW_METER_OPTIONS_SCHEMA,
    SET_POWER_SUPPLY_SCHEMA,
    SET_VALVE_ALERT_SCHEMA,
    SET_VALVE_TEMP_ALERT_SCHEMA,
)

_LOGGER = logging.getLogger(__name__)

SNOOZE_TIME = 1200
ZIGBEE_STAT_DIVISOR = 1
WIFI_STAT_DIVISOR = 1000

SUPPORT_FLAGS = ValveEntityFeature.OPEN | ValveEntityFeature.CLOSE

UPDATE_ATTRIBUTES = [ATTR_ONOFF]

VALVE_TYPES: dict[str, tuple[str, StrEnum, str | None, str | None, StatisticMeanType | None]] = {
    "flow": (
        "mdi:pipe-valve",
        SensorDeviceClass.VOLUME_FLOW_RATE,
        None,
        "volume_flow_rate",
        StatisticMeanType.ARITHMETIC,
    ),
    "valve": ("mdi:pipe-valve", ValveDeviceClass.WATER, None, None, None),
}

SUPPORTED_WIFI_MODES = [
    MODE_AUTO,
    MODE_MANUAL,
    MODE_OFF,
]

IMPLEMENTED_WIFI_MESH_VALVE_MODEL = [3155]
IMPLEMENTED_ZB_MESH_VALVE_MODEL = [3153, 31532]
IMPLEMENTED_WIFI_VALVE_MODEL = [3150]
IMPLEMENTED_ZB_VALVE_MODEL = [3151]

IMPLEMENTED_DEVICE_MODEL = (
    IMPLEMENTED_WIFI_VALVE_MODEL
    + IMPLEMENTED_ZB_VALVE_MODEL
    + IMPLEMENTED_WIFI_MESH_VALVE_MODEL
    + IMPLEMENTED_ZB_MESH_VALVE_MODEL
)


def get_firmware(device_info):
    return "{major}.{middle}.{minor}".format(**device_info["signature"]["softVersion"])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    discovery_info=None,
) -> None:
    """Set up the Neviweb130 valve."""
    data = hass.data[DOMAIN][entry.entry_id]

    data["conf_dir"] = hass.data[DOMAIN]["conf_dir"]
    data["device_dict"] = hass.data[DOMAIN]["device_dict"]
    config_prefix = data["prefix"]

    if "neviweb130_client" not in data:
        _LOGGER.error("Neviweb130 client initialization failed.")
        return

    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    entities: list[Neviweb130Valve] = []
    device_registry = dr.async_get(hass)

    platform = __name__.split(".")[-1]  # "valve"
    naming = NamingHelper(domain=DOMAIN, prefix=config_prefix)

    for index, gateway_data in enumerate(
        [
            data["neviweb130_client"].gateway_data,
            data["neviweb130_client"].gateway_data2,
            data["neviweb130_client"].gateway_data3,
        ],
        start=1,
    ):
        if gateway_data is not None and gateway_data != "_":
            for device_info in gateway_data:
                if "signature" in device_info and "model" in device_info["signature"]:
                    model = device_info["signature"]["model"]
                    if model in IMPLEMENTED_DEVICE_MODEL:
                        device_name = naming.device_name(platform, index, device_info)
                        device_sku = device_info["sku"]
                        device_firmware = get_firmware(device_info)
                        device_family = device_info["family"]
                        # Ensure the device is registered in the device registry
                        device_registry.async_get_or_create(
                            config_entry_id=entry.entry_id,
                            identifiers={(DOMAIN, str(device_info["id"]))},
                            name=device_name,
                            manufacturer="claudegel",
                            model=str(device_info["signature"]["model"]),
                            sw_version=device_firmware,
                        )

                        if device_info["signature"]["model"] in IMPLEMENTED_ZB_VALVE_MODEL:
                            device_type = "valve"
                            device = Neviweb130Valve(
                                data,
                                device_info,
                                device_name,
                                device_sku,
                                device_firmware,
                                device_type,
                                device_family,
                                coordinator,
                                entry,
                            )
                        elif device_info["signature"]["model"] in IMPLEMENTED_WIFI_VALVE_MODEL:
                            device_type = "valve"
                            device = Neviweb130WifiValve(
                                data,
                                device_info,
                                device_name,
                                device_sku,
                                device_firmware,
                                device_type,
                                device_family,
                                coordinator,
                                entry,
                            )
                        elif device_info["signature"]["model"] in IMPLEMENTED_ZB_MESH_VALVE_MODEL:
                            device_type = "flow"
                            device = Neviweb130MeshValve(
                                data,
                                device_info,
                                device_name,
                                device_sku,
                                device_firmware,
                                device_type,
                                device_family,
                                coordinator,
                                entry,
                            )
                        else:  # IMPLEMENTED_WIFI_MESH_VALVE_MODEL
                            device_type = "flow"
                            device = Neviweb130WifiMeshValve(
                                data,
                                device_info,
                                device_name,
                                device_sku,
                                device_firmware,
                                device_type,
                                device_family,
                                coordinator,
                                entry,
                            )

                        _LOGGER.debug("Device registered = %s, name: %s", device_info["id"], device_name)

                        if device is not None:
                            entities.append(device)
                            coordinator.register_device(device)

    async_add_entities(entities)

    entity_map: dict[str, Neviweb130Valve] | None = None
    _entity_map_lock = Lock()

    async def get_valve(service: ServiceCall) -> Neviweb130Valve:
        entity_id = service.data.get(ATTR_ENTITY_ID)
        if entity_id is None:
            msg = await translate_error(hass, "missing_parameter", param=ATTR_ENTITY_ID)
            raise ServiceValidationError(msg)

        nonlocal entity_map
        if entity_map is None:
            with _entity_map_lock:
                if entity_map is None:
                    entity_map = {entity.entity_id: entity for entity in entities if entity.entity_id is not None}
                    if len(entity_map) != len(entities):
                        entity_map = None
                        msg = await translate_error(hass, "entities_not_ready")
                        raise ServiceValidationError(msg)

        valve = entity_map.get(entity_id)
        if valve is None:
            msg = await translate_error(
                hass, "entity_must_be_domain", entity=entity_id, domain=DOMAIN, platform="valve"
            )
            raise ServiceValidationError(msg)
        return valve

    async def set_valve_alert_service(service: ServiceCall) -> None:
        """Set alert for water valve."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "batt": service.data[ATTR_BATT_ALERT],
        }
        await valve.async_set_valve_alert(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_valve_temp_alert_service(service: ServiceCall) -> None:
        """Set alert for water valve temperature location."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "temp": service.data[ATTR_TEMP_ALERT],
        }
        await valve.async_set_valve_temp_alert(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_flow_meter_model_service(service: ServiceCall) -> None:
        """Set the flow meter model connected to water valve."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "model": service.data[ATTR_FLOW_MODEL_CONFIG],
        }
        await valve.async_set_flow_meter_model(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_flow_meter_delay_service(service: ServiceCall) -> None:
        """Set the flow meter delay before alert is turned on."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "delay": service.data[ATTR_FLOW_ALARM1_PERIOD][0],
        }
        await valve.async_set_flow_meter_delay(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_flow_meter_options_service(service: ServiceCall) -> None:
        """Set the flow meter options when leak is detected."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "alarm": service.data[ATTR_TRIGGER_ALARM],
            "close": service.data[ATTR_CLOSE_VALVE],
        }
        await valve.async_set_flow_meter_options(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_power_supply_service(service: ServiceCall) -> None:
        """Set power supply type for water valve."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "supply": service.data[ATTR_POWER_SUPPLY],
        }
        await valve.async_set_power_supply(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_activation_service(service: ServiceCall) -> None:
        """Activate or deactivate Neviweb polling for missing device."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "active": service.data[ATTR_ACTIVE],
        }
        await valve.async_set_activation(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_flow_alarm_disable_timer_service(service: ServiceCall) -> None:
        """Set alert for water valve temperature location."""
        valve = await get_valve(service)
        value = {
            "id": valve.id,
            "timer": service.data[ATTR_FLOW_ALARM_TIMER],
        }
        await valve.async_set_flow_alarm_disable_timer(value)
        valve.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_VALVE_ALERT,
        set_valve_alert_service,
        schema=SET_VALVE_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_VALVE_TEMP_ALERT,
        set_valve_temp_alert_service,
        schema=SET_VALVE_TEMP_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_FLOW_METER_MODEL,
        set_flow_meter_model_service,
        schema=SET_FLOW_METER_MODEL_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_FLOW_METER_DELAY,
        set_flow_meter_delay_service,
        schema=SET_FLOW_METER_DELAY_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_FLOW_METER_OPTIONS,
        set_flow_meter_options_service,
        schema=SET_FLOW_METER_OPTIONS_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_POWER_SUPPLY,
        set_power_supply_service,
        schema=SET_POWER_SUPPLY_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_FLOW_ALARM_DISABLE_TIMER,
        set_flow_alarm_disable_timer_service,
        schema=SET_FLOW_ALARM_DISABLE_TIMER_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ACTIVATION,
        set_activation_service,
        schema=SET_ACTIVATION_SCHEMA,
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


def neviweb_to_ha_delay(value):
    """Convert Neviweb values to HA values."""
    keys = [k for k, v in HA_TO_NEVIWEB_DELAY.items() if v == value]
    if keys:
        return keys[0]
    return None


def neviweb_to_ha_duration(value):
    """Convert Neviweb values to HA values."""
    keys = [k for k, v in HA_TO_NEVIWEB_DURATION.items() if v == value]
    if keys:
        return keys[0]
    return None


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
        return round(value / 1000, 5)
    else:
        return None


def model_to_HA(value):
    if value == 4546:
        return "FS4220"
    elif value == 9887:
        return "FS4221"
    elif value == 1:
        return "FS4222"
    else:
        return "No flow"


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


class Neviweb130Valve(CoordinatorEntity, ValveEntity):
    """Implementation of a Neviweb VA4200ZB valve."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(coordinator)
        _LOGGER.debug("Setting up %s: %s", name, device_info)
        self._conf_dir = data["conf_dir"]
        self._device_dict = data["device_dict"]
        self._device = device_info
        self._name = name
        self._sku = sku
        self._firmware = firmware
        self._family = str(family)
        self._client = data["neviweb130_client"]
        self._stat_interval = data["stat_interval"]
        self._notify = data["notify"]
        self._prefix = data["prefix"]
        self._entry = entry
        self._id = str(device_info["id"])
        self._device_model = str(device_info["signature"]["model"])
        self._device_model_cfg = str(device_info["signature"]["modelCfg"])
        self._hard_rev = str(device_info["signature"]["hardRev"])
        self._identifier = device_info["identifier"]
        self._device_type = device_type
        self._is_zb_valve = device_info["signature"]["model"] in IMPLEMENTED_ZB_VALVE_MODEL
        self._is_wifi_valve = device_info["signature"]["model"] in IMPLEMENTED_WIFI_VALVE_MODEL
        self._is_zb_mesh_valve = device_info["signature"]["model"] in IMPLEMENTED_ZB_MESH_VALVE_MODEL
        self._is_wifi_mesh_valve = device_info["signature"]["model"] in IMPLEMENTED_WIFI_MESH_VALVE_MODEL
        self._is_wifi = (
            device_info["signature"]["model"] in IMPLEMENTED_WIFI_VALVE_MODEL
            or device_info["signature"]["model"] in IMPLEMENTED_WIFI_MESH_VALVE_MODEL
        )
        self._active: bool = True
        self._batt_percent_normal = None
        self._batt_status_normal = None
        self._battery_alert: bool = False
        self._battery_status = None
        self._battery_voltage = 0
        self._daily_kwh_count: float = 0.0
        self._energy_stat_time = time.time() - 1500
        self._flowmeter_alarm_length = None
        self._flowmeter_alert_delay: str | None = None
        self._flowmeter_model: str | None = None
        self._flowmeter_multiplier = None
        self._flowmeter_opt_action = None
        self._flowmeter_opt_alarm = None
        self._flowmeter_threshold = None
        self._flowmeter_timer = None
        self._have_stat: bool = False
        self._hour_kwh: float = 0.0
        self._hourly_kwh_count: float = 0.0
        self._last_valve_change: float | None = None
        raw_mark = retrieve_data(self._id, self._device_dict, 2)
        self._mark: str | float | int | None = raw_mark
        self._marker: str | float | None = None
        self._month_kwh: float = 0.0
        self._monthly_kwh_count: float = 0.0
        self._motor_position = None
        self._motor_target = None
        self._onoff = None
        self._power_supply: str | None = None
        self._reports_position = False
        self._rssi = None
        self._snooze: float = 0.0
        self._stm8Error_motorJam = False
        self._stm8Error_motorLimit = False
        self._stm8Error_motorPosition = False
        self._temp_alert: bool = False
        self._today_kwh: float = 0.0
        self._total_kwh_count: float = float(retrieve_data(self._id, self._device_dict, 1) or 0.0)
        self._valve_status: str | None = None
        self._water_leak_status: str | None = None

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
            LOAD_ATTRIBUTES = [
                ATTR_BATTERY_VOLTAGE,
                ATTR_BATTERY_STATUS,
                ATTR_POWER_SUPPLY,
                ATTR_RSSI,
                ATTR_BATT_PERCENT_NORMAL,
                ATTR_BATT_STATUS_NORMAL,
            ]
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            device_data: dict[str, Any]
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
            device_alert = None
            if self._is_zb_valve or self._is_zb_mesh_valve:
                device_alert = await self._client.async_get_device_alert(self._id)
                _LOGGER.debug(
                    "Updating alert for %s (%s sec): %s",
                    self._name,
                    elapsed,
                    device_alert,
                )
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    self._valve_status = STATE_VALVE_STATUS if device_data[ATTR_ONOFF] == "on" else "closed"
                    self._onoff = device_data[ATTR_ONOFF]
                    self._battery_voltage = (
                        device_data[ATTR_BATTERY_VOLTAGE] if device_data[ATTR_BATTERY_VOLTAGE] is not None else 0
                    )
                    self._battery_status = device_data[ATTR_BATTERY_STATUS]
                    self._power_supply = device_data[ATTR_POWER_SUPPLY]
                    if device_alert is not None and ATTR_BATT_ALERT in device_alert:
                        self._battery_alert = bool(device_alert[ATTR_BATT_ALERT])
                    if device_alert is not None and ATTR_TEMP_ALERT in device_alert:
                        self._temp_alert = bool(device_alert[ATTR_TEMP_ALERT])
                    self._rssi = device_data.get(ATTR_RSSI, self._rssi)
                    self._batt_percent_normal = device_data.get(ATTR_BATT_PERCENT_NORMAL, self._batt_percent_normal)
                    self._batt_status_normal = device_data.get(ATTR_BATT_STATUS_NORMAL, self._batt_status_normal)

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
        """Return the name of the valve."""
        return self._name

    @property
    @override
    def icon(self) -> str | None:
        """Return the icon to use in the frontend."""
        device_info = VALVE_TYPES.get(self._device_type)
        if device_info is None:
            return None

        return device_info[0]

    @property
    def entity_picture(self) -> str | None:
        """Replace entity picture by valve or leak icon."""
        icon_path = self.icon_type
        if file_exists(self.hass, icon_path):
            return icon_path

        return None

    @property
    @override
    def device_class(self) -> ValveDeviceClass | None:
        """Return the device class of this entity."""
        device_type = VALVE_TYPES.get(self._device_type)
        if device_type is None:
            return None

        return cast(ValveDeviceClass, device_type[1])

    @property
    def unit_class(self) -> str | None:
        return VALVE_TYPES.get(self._device_type, (None, None, None, None, None))[3]

    @property
    def statistic_mean_type(self) -> StatisticMeanType | None:
        return VALVE_TYPES.get(self._device_type, (None, None, None, None, None))[4]

    @property
    def is_open(self):
        """Return current operation i.e. OPEN, CLOSED."""
        return self._onoff != MODE_OFF

    @property
    def is_closed(self):
        """Return current operation i.e. ON, OFF."""
        return self._onoff == MODE_OFF

    @property
    def reports_position(self):
        """Return current position True or False."""
        return self._reports_position

    async def async_open_valve(self, **kwargs):
        """Open the valve."""

        if self._is_wifi:
            await self._client.async_set_valve_onoff(self._id, 100)
        else:
            await self._client.async_set_onoff(self._id, "on")

        self._last_valve_change = time.time()
        self._motor_position = 100
        self._motor_target = 100
        self._valve_status = "open"
        self._onoff = "on"

        await self._delayed_refresh(wifi=self._is_wifi)

    async def async_close_valve(self, **kwargs):
        """Close the valve."""

        if self._is_wifi:
            await self._client.async_set_valve_onoff(self._id, 0)
        else:
            await self._client.async_set_onoff(self._id, "off")

        self._last_valve_change = time.time()
        self._motor_position = 0
        self._motor_target = 0
        self._valve_status = "closed"
        self._onoff = MODE_OFF

        await self._delayed_refresh(wifi=self._is_wifi)

    @property
    def valve_status(self):
        """Return current valve status, opened or closed."""
        return self._valve_status is not None

    @property
    def icon_type(self) -> str:
        """Select valve icon based on valve state and leak status."""
        if self._water_leak_status == "water":
            return f"{ICON_URL}/leak.png"
        return f"{ICON_URL}/valve-open.png" if self.is_open else f"{ICON_URL}/valve-close.png"

    @property
    def leak_icon(self) -> str | None:
        """Select icon file based on valve leak_status value."""
        if self._water_leak_status is not None:
            return f"{ICON_URL}/drop.png" if self._water_leak_status == "ok" else f"{ICON_URL}/leak.png"
        return None

    @property
    def battery_icon(self) -> str:
        """Return battery icon file based on battery voltage."""
        if self._battery_voltage is None or self._battery_voltage == 0:
            return f"{ICON_URL}/battery-unknown.png"

        batt = voltage_to_percentage(self._battery_voltage, 4)
        level = min(batt // 20 + 1, 5)
        return f"{ICON_URL}/battery-{level}.png"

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
    def total_flow_count(self):
        if self._total_kwh_count is not None:
            return self._total_kwh_count
        return None

    @property
    def monthly_flow_count(self):
        if self._monthly_kwh_count is not None:
            return self._monthly_kwh_count
        return None

    @property
    def daily_flow_count(self):
        if self._daily_kwh_count is not None:
            return self._daily_kwh_count
        return None

    @property
    def hourly_flow_count(self):
        if self._hourly_kwh_count is not None:
            return self._hourly_kwh_count
        return None

    @property
    def flowmeter_timer(self):
        if self._flowmeter_timer is not None:
            return self._flowmeter_timer
        return None

    @property
    def valve_temp_alert(self):
        if self._temp_alert is not None:
            return self._temp_alert
        return None

    @property
    def water_leak_status(self):
        if self._water_leak_status is not None:
            return self._water_leak_status
        return None

    @property
    def battery_status(self):
        if self._battery_status is not None:
            return self._battery_status
        return None

    @property
    def activation(self) -> bool:
        return bool(self._active)

    @property
    def power_supply(self):
        """Set valve power supply type."""
        return self._power_supply

    @property
    def flow_meter(self):
        """Set flow meter model for 2nd gen valves."""
        return self._flowmeter_model

    @property
    def flow_duration(self):
        """Set flow duration limit for flowmeter abnormal flow detection."""
        return self._flowmeter_alert_delay

    @property
    def is_zb_valve(self) -> bool:
        """Return True if device is a Zigbee valve device."""
        return self._is_zb_valve

    @property
    def is_zb_mesh_valve(self) -> bool:
        """Return True if device is a Zigbee mesh valve device."""
        return self._is_zb_mesh_valve

    @property
    def valve_alert(self) -> bool:
        """Set valve battery alert action, True or False."""
        return self._battery_alert

    @property
    def temperature_alert(self) -> bool:
        """Set valve temperature alert action, 1=True or 0=False."""
        return self._temp_alert

    @property
    def motor_position(self):
        """Return valve motor position, 0 to 100."""
        return self._motor_position

    @property
    def motor_target(self):
        """Return valve motor target position, 0 to 100."""
        return self._motor_target

    @property
    def stm8Error_motorJam(self):
        """Return error value in case of motor jam."""
        return self._stm8Error_motorJam

    @property
    def stm8Error_motorPosition(self):
        """Return error value in case of motor jam."""
        return self._stm8Error_motorPosition

    @property
    def stm8Error_motorLimit(self):
        """Return error value in case of motor jam."""
        return self._stm8Error_motorLimit

    @property
    def safe_mode(self) -> bool:
        """Return whether safe mode is active for this device."""
        return self._id in self._client.safe_mode

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "valve_status": self._valve_status,
                "battery_level": voltage_to_percentage(self._battery_voltage, 4),
                "battery_voltage": self._battery_voltage,
                "battery_status": self._battery_status,
                "battery_icon": self.battery_icon,
                "power_supply": self._power_supply,
                "battery_alert": alert_to_text(self._battery_alert, "bat"),
                "temperature_alert": alert_to_text(self._temp_alert, "temp"),
                "battery_percent_normalized": self._batt_percent_normal,
                "battery_status_normalized": self._batt_status_normal,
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
    def supported_features(self):
        """Return the list of supported features."""
        return SUPPORT_FLAGS

    @property
    def battery_level(self):
        return voltage_to_percentage(self._battery_voltage, 4)

    @property
    def battery_voltage(self):
        """Return the current battery voltage of the valve in %."""
        return self._battery_voltage

    async def async_set_valve_alert(self, value):
        """Set valve battery alert action."""

        batt = value["batt"]

        success = await self._client.async_set_valve_alert(
            value["id"],
            batt,
            self._is_zb_valve,
            self._is_zb_mesh_valve,
        )

        if not success:
            _LOGGER.warning(
                "Valve alert command ignored for %s (batt=%s)",
                self._name,
                batt,
            )
            return False

        # Update only if success
        self._battery_alert = batt
        return True

    async def async_set_valve_temp_alert(self, value):
        """Set valve temperature alert action."""
        await self._client.async_set_valve_temp_alert(value["id"], value["temp"])
        self._temp_alert = value["temp"]

    async def async_set_flow_meter_model(self, value):
        """Set water valve flow meter model connected."""
        await self._client.async_set_flow_meter_model(value["id"], value["model"])
        self._flowmeter_model = value["model"]

    async def async_set_flow_alarm_disable_timer(self, value):
        """Set flowmeter alarm action disabled timer, for valves with flowmeter."""
        await self._client.async_set_flow_alarm_timer(value["id"], value["timer"])
        self._flowmeter_timer = value["timer"]

    async def async_set_flow_meter_delay(self, value):
        """Set water valve flow meter delay before alert."""
        await self._client.async_set_flow_meter_delay(value["id"], value["delay"])
        self._flowmeter_alert_delay = value["delay"]

    async def async_set_power_supply(self, value):
        """Set water valve power supply type."""
        sup = None
        match value["supply"]:
            case "batt":
                sup = "batteries"
            case "power":
                sup = "acups-01"
            case _:
                sup = "both"
        await self._client.async_set_power_supply(value["id"], sup)
        self._power_supply = sup

    async def async_set_flow_meter_options(self, value):
        """Set water valve flow meter options when leak detected."""
        if not value["alarm"] and not value["action"]:
            length = 0
            threshold = 0
        else:
            length = 60
            threshold = 1
        await self._client.async_set_flow_meter_options(value["id"], value["action"], value["alarm"])
        self._flowmeter_opt_alarm = value["alarm"]
        self._flowmeter_opt_action = value["action"]
        self._flowmeter_threshold = threshold
        self._flowmeter_alarm_length = length

    async def async_set_activation(self, value):
        """Activate (True) or deactivate (False) Neviweb polling for a missing device."""
        self._active = value["active"]

    async def _delayed_refresh(self, delay: float = 2.0, wifi: bool = False) -> None:
        """Push immediate state and schedule a delayed refresh via coordinator for Wi-Fi devices."""
        # Push local state immediately to UI
        self.async_write_ha_state()

        # Only Wi-Fi devices need a delayed refresh
        if wifi:
            # Wait to let Neviweb apply the changes
            await asyncio.sleep(delay)

            # Refresh via coordinator
            await self.coordinator.async_request_refresh()

    async def async_do_stat(self, start):
        """Get device flow statistic."""
        divisor = WIFI_STAT_DIVISOR if self._is_wifi else ZIGBEE_STAT_DIVISOR
        if self._flowmeter_multiplier != 0:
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
                        monthly_kwh_count += safe_number(device_monthly_stats[k]["period"]) / divisor
                        k += 1
                    self._monthly_kwh_count = round(monthly_kwh_count, 2)
                    self._month_kwh = round(safe_number(device_monthly_stats[n - 1]["period"]), 2) / divisor
                    dt_month = dt_util.parse_datetime(device_monthly_stats[n - 1]["date"])
                    if dt_month is not None:
                        dt_month = dt_util.as_local(dt_month)
                        _LOGGER.debug("stat month = %s", dt_month.month)
                    else:
                        _LOGGER.debug("stat month = unknown (invalid date from Neviweb)")
                else:
                    self._month_kwh = 0.0
                    msg = await translate_error(self.hass, "no_stat", param="monthly", name=self._name)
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
                            daily_kwh_count += safe_number(device_daily_stats[k]["period"]) / divisor
                        k += 1
                    self._daily_kwh_count = round(daily_kwh_count, 2)
                    self._today_kwh = round(safe_number(device_daily_stats[n - 1]["period"]), 2) / divisor
                    dt_day = dt_util.parse_datetime(device_daily_stats[n - 1]["date"])
                    if dt_day is not None:
                        dt_day = dt_util.as_local(dt_day)
                        _LOGGER.debug("stat day = %s", dt_day.day)
                    else:
                        _LOGGER.debug("stat day = unknown (invalid date from Neviweb)")
                else:
                    self._today_kwh = 0.0
                    msg = await translate_error(self.hass, "no_stat", param="daily", name=self._name)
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
                            hourly_kwh_count += safe_number(device_hourly_stats[k]["period"]) / divisor
                        k += 1
                    self._hourly_kwh_count = round(hourly_kwh_count, 2)
                    self._hour_kwh = round(safe_number(device_hourly_stats[n - 1]["period"]), 2) / divisor
                    self._marker = device_hourly_stats[n - 1]["date"]
                    dt_hour = dt_util.parse_datetime(device_hourly_stats[n - 1]["date"])
                    if dt_hour is not None:
                        dt_hour = dt_util.as_local(dt_hour)
                        _LOGGER.debug("stat hour = %s", dt_hour.hour)
                    else:
                        _LOGGER.debug("stat hour = unknown (invalid date from Neviweb)")
                else:
                    self._hour_kwh = 0.0
                    msg = await translate_error(self.hass, "no_stat", param="hourly", name=self._name)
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
                        await save_data(
                            self._id, self._device_dict, self._total_kwh_count, self._marker, self._conf_dir
                        )
                        self._mark = self._marker
                _LOGGER.debug("Device dict updated: %s", self._device_dict)
                self.async_write_ha_state()
                self._energy_stat_time = time.time()
            if self._energy_stat_time == 0:
                self._energy_stat_time = start
        else:
            self._hour_kwh = 0.0
            self._today_kwh = 0.0
            self._month_kwh = 0.0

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
            msg = await translate_error(self.hass, "daily_access")
            _LOGGER.warning(msg)
        elif error_data == "TimeoutError":
            _LOGGER.warning("Timeout error detected... Retry later")
        elif error_data == "MAINTENANCE":
            msg = await translate_error(self.hass, "maintenance")
            _LOGGER.warning(msg)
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
                "Device attribute not supported for %s (id: %s): %s... (SKU: %s)",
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
                "Device busy can't reach (neviweb update ?), retry later %s (id: %s): %s... (SKU: %s)",
                self._name,
                self._id,
                error_data,
                self._sku,
            )
        elif error_data == "DVCUNVLB":
            msg = await translate_error(self.hass, "update_stopped", name=self._name, id=self._id, sku=self._sku)
            if self._notify == "logging" or self._notify == "both":
                _LOGGER.warning("%s:", error_data, msg)
                _LOGGER.warning(
                    "You can re-activate device %s with "
                    + "service.neviweb130_set_activation or wait 20 minutes "
                    + "for update to restart or just restart HA",
                    self._name,
                )
            if self._notify == "notification" or self._notify == "both":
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


class Neviweb130WifiValve(Neviweb130Valve):
    """Implementation of a Neviweb Wi-Fi valve, VA4200WZ, VA4201WZ, VA4220WZ, VA4221WZ, VA4220WF, VA4221WF."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._away_action = None
        self._batt_action_low = None
        self._flowmeter_divisor = 1
        self._flowmeter_offset = 0
        self._flowmeter_opt_action_1 = None
        self._flowmeter_opt_action_2 = None
        self._flowmeter_opt_alarm_1 = None
        self._flowmeter_opt_alarm_2 = None
        self._flowmeter_opt_duration_1 = 0
        self._flowmeter_opt_duration_2 = 0
        self._flowmeter_opt_flow_min_1 = 1
        self._flowmeter_opt_flow_min_2 = 1
        self._flowmeter_opt_observationPeriod_1 = 0
        self._flowmeter_opt_observationPeriod_2 = 0
        self._occupancy_delay = None
        self._temp_action_low = None
        self._valve_closure = None
        self._valve_info_cause = None
        self._valve_info_id = None
        self._valve_info_status = None
        self._water_leak_status = None

    @override
    async def async_update(self) -> None:
        if self._active:
            if self._sku in ("VA4200WZ", "VA4201WZ", "VA4220WZ", "VA4221WZ"):
                LOAD_ATTRIBUTES = [
                    ATTR_BATTERY_STATUS,
                    ATTR_BATTERY_VOLTAGE,
                    ATTR_BATT_ALERT,
                    ATTR_BATT_PERCENT_NORMAL,
                    ATTR_BATT_STATUS_NORMAL,
                    ATTR_MOTOR_POS,
                    ATTR_MOTOR_TARGET,
                    ATTR_POWER_SUPPLY,
                    ATTR_STM8_ERROR,
                    ATTR_TEMP_ALARM,
                    ATTR_VALVE_CLOSURE,
                ]
            else:
                LOAD_ATTRIBUTES = [
                    ATTR_WIFI,
                    ATTR_MOTOR_POS,
                    ATTR_MOTOR_TARGET,
                    ATTR_TEMP_ALARM,
                    ATTR_VALVE_INFO,
                    ATTR_BATTERY_VOLTAGE,
                    ATTR_BATTERY_STATUS,
                    ATTR_POWER_SUPPLY,
                    ATTR_BATT_ALERT,
                    ATTR_STM8_ERROR,
                    ATTR_FLOW_METER_CONFIG,
                    ATTR_FLOW_ALARM1,
                    ATTR_FLOW_ALARM2,
                    ATTR_TEMP_ACTION_LOW,
                    ATTR_BATT_ACTION_LOW,
                    ATTR_OCCUPANCY_SENSOR_DELAY,
                    ATTR_BATT_STATUS_NORMAL,
                    ATTR_BATT_PERCENT_NORMAL,
                    ATTR_WATER_LEAK_STATUS,
                    ATTR_AWAY_ACTION,
                ]

            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            device_data: dict[str, Any]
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
                    valve_info = device_data.get(ATTR_VALVE_INFO, {})
                    if valve_info:
                        self._valve_info_status = valve_info.get("status", self._valve_info_status)
                        self._valve_info_cause = valve_info.get("cause", self._valve_info_cause)
                        self._valve_info_id = valve_info.get("identifier", self._valve_info_id)
                        self._valve_status = STATE_VALVE_STATUS if self._valve_info_status == "opened" else "closed"
                    else:
                        motor_pos = device_data.get(ATTR_MOTOR_POS)
                        if not ignore_early_update(self._name, self._last_valve_change, ATTR_MOTOR_POS, motor_pos):
                            self._valve_status = STATE_VALVE_STATUS if motor_pos == 100 else "closed"
                    self._onoff = "on" if self._valve_status == STATE_VALVE_STATUS else MODE_OFF
                    self._temp_alert = device_data[ATTR_TEMP_ALARM]
                    self._battery_voltage = (
                        device_data[ATTR_BATTERY_VOLTAGE] if device_data[ATTR_BATTERY_VOLTAGE] is not None else 0
                    )
                    self._battery_status = device_data[ATTR_BATTERY_STATUS]
                    self._power_supply = device_data[ATTR_POWER_SUPPLY]
                    self._battery_alert = device_data[ATTR_BATT_ALERT]
                    self._motor_position = device_data[ATTR_MOTOR_POS]
                    self._motor_target = device_data.get(ATTR_MOTOR_TARGET, self._motor_target)
                    stm8_error = device_data.get(ATTR_STM8_ERROR, {})
                    if stm8_error:
                        self._stm8Error_motorJam = stm8_error.get("motorJam", self._stm8Error_motorJam)
                        self._stm8Error_motorPosition = stm8_error.get("motorPosition", self._stm8Error_motorPosition)
                        self._stm8Error_motorLimit = stm8_error.get("motorLimit", self._stm8Error_motorLimit)
                    else:
                        # Valves model without STM8
                        self._stm8Error_motorJam = False
                        self._stm8Error_motorPosition = False
                        self._stm8Error_motorLimit = False
                    self._batt_percent_normal = device_data.get(ATTR_BATT_PERCENT_NORMAL, self._batt_percent_normal)
                    self._batt_status_normal = device_data.get(ATTR_BATT_STATUS_NORMAL, self._batt_status_normal)

                    if self._sku not in ("VA4200WZ", "VA4201WZ", "VA4220WZ", "VA4221WZ"):
                        water_leak_status = device_data.get(ATTR_WATER_LEAK_STATUS)
                        if water_leak_status is not None:
                            self._water_leak_status = water_leak_status
                        flow_meter_config = device_data.get(ATTR_FLOW_METER_CONFIG, {})
                        flow_meter_offset = flow_meter_config.get("offset")

                        if self._water_leak_status == "flowMeter" and flow_meter_offset not in (None, 0):
                            msg = await translate_error(
                                self.hass,
                                "error_code",
                                code=self._water_leak_status,
                                message="",
                                name=self._name,
                                id=self._id,
                                sku=self._sku,
                            )
                            await async_notify_critical(
                                self.hass,
                                msg,
                                title=f"Neviweb130 integration {VERSION}",
                                notification_id="neviweb130_device_error",
                            )
                        self._flowmeter_multiplier = flow_meter_config.get("multiplier", self._flowmeter_multiplier)
                        self._flowmeter_offset = flow_meter_config.get("offset", self._flowmeter_offset)
                        self._flowmeter_divisor = flow_meter_config.get("divisor", self._flowmeter_divisor)
                        self._flowmeter_model = model_to_HA(self._flowmeter_multiplier)
                        flow_alarm_1 = device_data.get(ATTR_FLOW_ALARM1, {})
                        actions = flow_alarm_1.get("actions", {})
                        self._flowmeter_opt_alarm_1 = actions.get(ATTR_TRIGGER_ALARM, self._flowmeter_opt_alarm_1)
                        self._flowmeter_opt_action_1 = actions.get(ATTR_CLOSE_VALVE, self._flowmeter_opt_action_1)
                        self._flowmeter_opt_flow_min_1 = flow_alarm_1.get("flowMin", self._flowmeter_opt_flow_min_1)
                        self._flowmeter_opt_duration_1 = flow_alarm_1.get("duration", self._flowmeter_opt_duration_1)
                        self._flowmeter_opt_observationPeriod_1 = flow_alarm_1.get(
                            "observationPeriod",
                            self._flowmeter_opt_observationPeriod_1,
                        )
                        flow_alarm_2 = device_data.get(ATTR_FLOW_ALARM2, {})
                        actions_2 = flow_alarm_2.get("actions", {})
                        self._flowmeter_opt_alarm_2 = actions_2.get(ATTR_TRIGGER_ALARM, self._flowmeter_opt_alarm_2)
                        self._flowmeter_opt_action_2 = actions_2.get(ATTR_CLOSE_VALVE, self._flowmeter_opt_action_2)
                        self._flowmeter_opt_flow_min_2 = flow_alarm_2.get("flowMin", self._flowmeter_opt_flow_min_2)
                        self._flowmeter_opt_duration_2 = flow_alarm_2.get("duration", self._flowmeter_opt_duration_2)
                        self._flowmeter_opt_observationPeriod_2 = flow_alarm_2.get(
                            "observationPeriod",
                            self._flowmeter_opt_observationPeriod_2,
                        )
                        self._temp_action_low = device_data.get(ATTR_TEMP_ACTION_LOW, self._temp_action_low)
                        self._batt_action_low = device_data.get(ATTR_BATT_ACTION_LOW, self._batt_action_low)
                        self._occupancy_delay = device_data.get(ATTR_OCCUPANCY_SENSOR_DELAY, self._occupancy_delay)
                        self._rssi = device_data.get(ATTR_WIFI, self._rssi)
                        self._away_action = device_data.get(ATTR_AWAY_ACTION, self._away_action)

                    else:
                        closure = device_data.get(ATTR_VALVE_CLOSURE, {})
                        self._valve_closure = closure.get("source", self._valve_closure)
                    if self._flowmeter_multiplier != 0:
                        self._have_stat = True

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
    def native_unit_of_measurement(self) -> str | None:
        return VALVE_TYPES.get(self._device_type, (None, None, None, None, None))[2]

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        if self._sku not in ("VA4200WZ", "VA4201WZ", "VA4220WZ", "VA4221WZ"):
            data.update(
                {
                    "temperature_alert": self._temp_alert,
                    "leak_icon": self.leak_icon,
                    "battery_level": voltage_to_percentage(self._battery_voltage, 4),
                    "battery_voltage": self._battery_voltage,
                    "battery_status": self._battery_status,
                    "battery_icon": self.battery_icon,
                    "power_supply": self._power_supply,
                    "battery_alert": self._battery_alert,
                    "motor_position": self._motor_position,
                    "motor_target_position": self._motor_target,
                    "water_leak_status": self._water_leak_status,
                    "valve_status": self._valve_info_status,
                    "valve_cause": self._valve_info_cause,
                    "valve_info_id": self._valve_info_id,
                    "alert_motor_jam": self._stm8Error_motorJam,
                    "alert_motor_position": self._stm8Error_motorPosition,
                    "alert_motor_limit": self._stm8Error_motorLimit,
                    "away_action": self._away_action,
                    "flow_meter_alarm_delay_1": neviweb_to_ha_delay(self._flowmeter_opt_observationPeriod_1),
                    "flow_meter_alarm_duration_1": neviweb_to_ha_delay(self._flowmeter_opt_duration_1),
                    "flow_meter_alarm_flowMin_1": self._flowmeter_opt_flow_min_1,
                    "flowmeter_options_1": trigger_close(self._flowmeter_opt_action_1, self._flowmeter_opt_alarm_1),
                    "flow_meter_alarm_delay_2": neviweb_to_ha_delay(self._flowmeter_opt_observationPeriod_2),
                    "flow_meter_alarm_duration_2": neviweb_to_ha_delay(self._flowmeter_opt_duration_2),
                    "flow_meter_alarm_flowMin_2": self._flowmeter_opt_flow_min_2,
                    "flowmeter_options_2": trigger_close(self._flowmeter_opt_action_2, self._flowmeter_opt_alarm_2),
                    "temp_action_low": self._temp_action_low,
                    "batt_action_low": self._batt_action_low,
                    "battery_percent_normalized": self._batt_percent_normal,
                    "battery_status_normalized": self._batt_status_normal,
                    "flow_meter_multiplier": self._flowmeter_multiplier,
                    "flow_meter_offset": self._flowmeter_offset,
                    "flow_meter_divisor": self._flowmeter_divisor,
                    "flow_meter_model": self._flowmeter_model,
                    "occupancy_sensor_delay": neviweb_to_ha_delay(self._occupancy_delay),
                    "total_flow_count": L_2_sqm(self._total_kwh_count),
                    "monthly_flow_count": L_2_sqm(self._monthly_kwh_count),
                    "daily_flow_count": L_2_sqm(self._daily_kwh_count),
                    "hourly_flow_count": L_2_sqm(self._hourly_kwh_count),
                    "hourly_flow": L_2_sqm(self._hour_kwh),
                    "daily_flow": L_2_sqm(self._today_kwh),
                    "monthly_flow": L_2_sqm(self._month_kwh),
                    "last_flow_stat_update": self._mark,
                    "rssi": self._rssi,
                }
            )
        else:
            data.update(
                {
                    "temperature_alert": self._temp_alert,
                    "alert_motor_jam": self._stm8Error_motorJam,
                    "alert_motor_position": self._stm8Error_motorPosition,
                    "alert_motor_limit": self._stm8Error_motorLimit,
                    "battery_alert": self._battery_alert,
                    "battery_icon": self.battery_icon,
                    "battery_level": voltage_to_percentage(self._battery_voltage, 4),
                    "battery_status": self._battery_status,
                    "battery_voltage": self._battery_voltage,
                    "battery_percent_normalized": self._batt_percent_normal,
                    "battery_status_normalized": self._batt_status_normal,
                    "flow_meter_model": self._flowmeter_model,
                    "motor_position": self._motor_position,
                    "motor_target_position": self._motor_target,
                    "power_supply": self._power_supply,
                    "valve_closure_source": self._valve_closure,
                    "valve_status": self._valve_status,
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


class Neviweb130MeshValve(Neviweb130Valve):
    """Implementation of a Neviweb mesh valve VA4220ZB and ACT4220ZB-M."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._error_code = None
        self._flowmeter_divisor = 1
        self._flowmeter_enabled = None
        self._flowmeter_offset = 0
        self._flowmeter_opt_action = None
        self._water_leak_status = None

    @override
    async def async_update(self) -> None:
        if self._active:
            LOAD_ATTRIBUTES = [
                ATTR_RSSI,
                ATTR_BATTERY_VOLTAGE,
                ATTR_BATTERY_STATUS,
                ATTR_POWER_SUPPLY,
                ATTR_STM8_ERROR,
                ATTR_WATER_LEAK_STATUS,
                ATTR_FLOW_METER_CONFIG,
                ATTR_FLOW_ALARM_TIMER,
                ATTR_FLOW_THRESHOLD,
                ATTR_FLOW_ALARM1_PERIOD,
                ATTR_FLOW_ALARM1_LENGTH,
                ATTR_FLOW_ALARM1_OPTION,
                ATTR_FLOW_ENABLED,
                ATTR_BATT_STATUS_NORMAL,
                ATTR_BATT_PERCENT_NORMAL,
                ATTR_ERROR_CODE_SET1,
            ]
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            device_data: dict[str, Any]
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
            device_alert = None
            if self._is_zb_valve or self._is_zb_mesh_valve:
                device_alert = await self._client.async_get_device_alert(self._id)
                _LOGGER.debug(
                    "Updating alert for %s (%s sec): %s",
                    self._name,
                    elapsed,
                    device_alert,
                )
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_data)

            if "error" not in device_data:
                if "errorCode" not in device_data:
                    self._valve_status = STATE_VALVE_STATUS if device_data[ATTR_ONOFF] == "on" else "closed"
                    self._onoff = device_data[ATTR_ONOFF]
                    self._battery_voltage = (
                        device_data[ATTR_BATTERY_VOLTAGE] if device_data[ATTR_BATTERY_VOLTAGE] is not None else 0
                    )
                    self._battery_status = device_data[ATTR_BATTERY_STATUS]
                    self._power_supply = device_data[ATTR_POWER_SUPPLY]
                    if device_alert is not None and ATTR_BATT_ALERT in device_alert:
                        self._battery_alert = device_alert[ATTR_BATT_ALERT]
                    stm8_error = device_data.get(ATTR_STM8_ERROR, {})
                    if stm8_error:
                        self._stm8Error_motorJam = stm8_error.get("motorJam", self._stm8Error_motorJam)
                        self._stm8Error_motorPosition = stm8_error.get("motorPosition", self._stm8Error_motorPosition)
                        self._stm8Error_motorLimit = stm8_error.get("motorLimit", self._stm8Error_motorLimit)
                    else:
                        # Valves model without STM8
                        self._stm8Error_motorJam = False
                        self._stm8Error_motorPosition = False
                        self._stm8Error_motorLimit = False
                    meter_config = device_data.get(ATTR_FLOW_METER_CONFIG, {})
                    self._flowmeter_multiplier = meter_config.get("multiplier", self._flowmeter_multiplier)
                    self._flowmeter_offset = meter_config.get("offset", self._flowmeter_offset)
                    self._flowmeter_divisor = meter_config.get("divisor", self._flowmeter_divisor)
                    self._flowmeter_model = model_to_HA(self._flowmeter_multiplier)
                    self._water_leak_status = device_data[ATTR_WATER_LEAK_STATUS]
                    if self._water_leak_status == "flowMeter" and device_data[ATTR_FLOW_METER_CONFIG]["offset"] != 0:
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=device_data[ATTR_WATER_LEAK_STATUS],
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
                    self._flowmeter_timer = device_data.get(ATTR_FLOW_ALARM_TIMER, self._flowmeter_timer)
                    if self._flowmeter_timer == 0:
                        self._flowmeter_threshold = device_data.get(ATTR_FLOW_THRESHOLD, self._flowmeter_threshold)
                        self._flowmeter_alert_delay = device_data.get(
                            ATTR_FLOW_ALARM1_PERIOD,
                            self._flowmeter_alert_delay,
                        )
                        self._flowmeter_alarm_length = device_data.get(
                            ATTR_FLOW_ALARM1_LENGTH,
                            self._flowmeter_alarm_length,
                        )
                        flow_alarm_option = device_data.get(ATTR_FLOW_ALARM1_OPTION, {})
                        self._flowmeter_opt_alarm = flow_alarm_option.get(
                            ATTR_TRIGGER_ALARM,
                            self._flowmeter_opt_alarm,
                        )
                        self._flowmeter_opt_action = flow_alarm_option.get(
                            ATTR_CLOSE_VALVE,
                            self._flowmeter_opt_action,
                        )
                    self._batt_percent_normal = device_data.get(ATTR_BATT_PERCENT_NORMAL, self._batt_percent_normal)
                    self._batt_status_normal = device_data.get(ATTR_BATT_STATUS_NORMAL, self._batt_status_normal)
                    self._rssi = device_data.get(ATTR_RSSI, self._rssi)
                    self._flowmeter_enabled = device_data.get(ATTR_FLOW_ENABLED, self._flowmeter_enabled)
                    if self._flowmeter_multiplier != 0:
                        self._have_stat = True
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
                        _LOGGER.warning(
                            "Error code set1 updated: %s",
                            str(device_data[ATTR_ERROR_CODE_SET1]["raw"]),
                        )
                    else:
                        self._error_code = 0

                else:
                    _LOGGER.warning(
                        "Error reading device %s: (%s)",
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
    def native_unit_of_measurement(self) -> str | None:
        return VALVE_TYPES.get(self._device_type, (None, None, None, None, None))[2]

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "valve_status": self._valve_status,
                "leak_icon": self.leak_icon,
                "battery_level": voltage_to_percentage(self._battery_voltage, 4),
                "battery_voltage": self._battery_voltage,
                "battery_status": self._battery_status,
                "battery_percent_normalized": self._batt_percent_normal,
                "battery_status_normalized": self._batt_status_normal,
                "battery_icon": self.battery_icon,
                "power_supply": self._power_supply,
                "alert_motor_jam": self._stm8Error_motorJam,
                "alert_motor_position": self._stm8Error_motorPosition,
                "alert_motor_limit": self._stm8Error_motorLimit,
                "error_code": self._error_code,
                "flow_meter_multiplier": self._flowmeter_multiplier,
                "flow_meter_offset": self._flowmeter_offset,
                "flow_meter_divisor": self._flowmeter_divisor,
                "flow_meter_model": self._flowmeter_model,
                "flow_meter_disable_timer": self._flowmeter_timer,
                "flow_meter_alert_delay": self._flowmeter_alert_delay,
                "flow_meter_alarm_length": self._flowmeter_alarm_length,
                "flowmeter_options": trigger_close(self._flowmeter_opt_action, self._flowmeter_opt_alarm),
                "flowmeter_enabled": self._flowmeter_enabled,
                "water_leak_status": self._water_leak_status,
                "battery_alert": alert_to_text(self._battery_alert, "bat"),
                "total_flow_count": L_2_sqm(self._total_kwh_count),
                "monthly_flow_count": L_2_sqm(self._monthly_kwh_count),
                "daily_flow_count": L_2_sqm(self._daily_kwh_count),
                "hourly_flow_count": L_2_sqm(self._hourly_kwh_count),
                "hourly_flow": L_2_sqm(self._hour_kwh),
                "daily_flow": L_2_sqm(self._today_kwh),
                "monthly_flow": L_2_sqm(self._month_kwh),
                "last_flow_stat_update": self._mark,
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


class Neviweb130WifiMeshValve(Neviweb130Valve):
    """Implementation of a Neviweb Wi-Fi mesh valve, ACT4220WF-M, ACT4221WF-M."""

    def __init__(self, data, device_info, name, sku, firmware, device_type, family, coordinator, entry):
        """Initialize."""
        super().__init__(data, device_info, name, sku, firmware, device_type, family, coordinator, entry)
        self._batt_action_low = None
        self._flow_alarm_1 = None
        self._flow_alarm_2 = None
        self._flowmeter_divisor = 1
        self._flowmeter_offset = 0
        self._temp_action_low = None
        self._valve_info_cause = None
        self._valve_info_id = None
        self._valve_info_status = None
        self._water_leak_status = None

    @override
    async def async_update(self) -> None:
        if self._active:
            LOAD_ATTRIBUTES = [
                ATTR_MOTOR_POS,
                ATTR_MOTOR_TARGET,
                ATTR_TEMP_ALARM,
                ATTR_VALVE_INFO,
                ATTR_BATTERY_STATUS,
                ATTR_POWER_SUPPLY,
                ATTR_BATTERY_VOLTAGE,
                ATTR_STM8_ERROR,
                ATTR_FLOW_METER_CONFIG,
                ATTR_WATER_LEAK_STATUS,
                ATTR_FLOW_ALARM_TIMER,
                ATTR_FLOW_THRESHOLD,
                ATTR_FLOW_ALARM1_PERIOD,
                ATTR_FLOW_ALARM1_LENGTH,
                ATTR_FLOW_ALARM1_OPTION,
                ATTR_FLOW_ALARM1,
                ATTR_FLOW_ALARM2,
                ATTR_TEMP_ACTION_LOW,
                ATTR_BATT_ACTION_LOW,
            ]
            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LOAD_ATTRIBUTES
            _LOGGER.debug("Updated attributes for %s (firmware: %s): %s", self._name, self._firmware, attributes)
            device_data: dict[str, Any]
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
                    valve_info = device_data.get(ATTR_VALVE_INFO, {})
                    if valve_info:
                        self._valve_info_status = valve_info.get("status", self._valve_info_status)
                        self._valve_info_cause = valve_info.get("cause", self._valve_info_cause)
                        self._valve_info_id = valve_info.get("identifier", self._valve_info_id)
                        self._valve_status = STATE_VALVE_STATUS if self._valve_info_status == "opened" else "closed"
                    else:
                        motor_pos = device_data.get(ATTR_MOTOR_POS)
                        if motor_pos is not None:
                            self._valve_status = STATE_VALVE_STATUS if motor_pos == 100 else "closed"
                    self._onoff = "on" if self._valve_status == STATE_VALVE_STATUS else MODE_OFF
                    self._motor_position = device_data[ATTR_MOTOR_POS]
                    self._motor_target = device_data[ATTR_MOTOR_TARGET]
                    self._temp_alert = device_data[ATTR_TEMP_ALARM]
                    self._battery_status = device_data[ATTR_BATTERY_STATUS]
                    self._power_supply = device_data[ATTR_POWER_SUPPLY]
                    self._battery_voltage = (
                        device_data[ATTR_BATTERY_VOLTAGE] if device_data[ATTR_BATTERY_VOLTAGE] is not None else 0
                    )
                    stm8_error = device_data.get(ATTR_STM8_ERROR, {})
                    if stm8_error:
                        self._stm8Error_motorJam = stm8_error.get("motorJam", self._stm8Error_motorJam)
                        self._stm8Error_motorPosition = stm8_error.get("motorPosition", self._stm8Error_motorPosition)
                        self._stm8Error_motorLimit = stm8_error.get("motorLimit", self._stm8Error_motorLimit)
                    else:
                        # Valves model without STM8
                        self._stm8Error_motorJam = False
                        self._stm8Error_motorPosition = False
                        self._stm8Error_motorLimit = False
                    meter_config = device_data.get(ATTR_FLOW_METER_CONFIG, {})
                    self._flowmeter_multiplier = meter_config.get("multiplier", self._flowmeter_multiplier)
                    self._flowmeter_offset = meter_config.get("offset", self._flowmeter_offset)
                    self._flowmeter_divisor = meter_config.get("divisor", self._flowmeter_divisor)
                    self._flowmeter_model = model_to_HA(self._flowmeter_multiplier)
                    self._water_leak_status = device_data[ATTR_WATER_LEAK_STATUS]
                    if self._water_leak_status == "flowMeter" and device_data[ATTR_FLOW_METER_CONFIG]["offset"] != 0:
                        msg = await translate_error(
                            self.hass,
                            "error_code",
                            code=device_data[ATTR_WATER_LEAK_STATUS],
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
                    self._flowmeter_timer = device_data.get(ATTR_FLOW_ALARM_TIMER, self._flowmeter_timer)
                    if self._flowmeter_timer == 0:
                        self._flowmeter_threshold = device_data.get(ATTR_FLOW_THRESHOLD, self._flowmeter_threshold)
                        self._flowmeter_alert_delay = device_data.get(
                            ATTR_FLOW_ALARM1_PERIOD,
                            self._flowmeter_alert_delay,
                        )
                        self._flowmeter_alarm_length = device_data.get(
                            ATTR_FLOW_ALARM1_LENGTH,
                            self._flowmeter_alarm_length,
                        )
                        flow_alarm_option = device_data.get(ATTR_FLOW_ALARM1_OPTION, {})
                        self._flowmeter_opt_alarm = flow_alarm_option.get(
                            ATTR_TRIGGER_ALARM,
                            self._flowmeter_opt_alarm,
                        )
                        self._flowmeter_opt_action = flow_alarm_option.get(
                            ATTR_CLOSE_VALVE,
                            self._flowmeter_opt_action,
                        )
                    self._flow_alarm_1 = device_data.get(ATTR_FLOW_ALARM1, self._flow_alarm_1)
                    self._flow_alarm_2 = device_data.get(ATTR_FLOW_ALARM2, self._flow_alarm_2)
                    self._temp_action_low = device_data.get(ATTR_TEMP_ACTION_LOW, self._temp_action_low)
                    self._batt_action_low = device_data.get(ATTR_BATT_ACTION_LOW, self._batt_action_low)
                    if self._flowmeter_multiplier != 0:
                        self._have_stat = True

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
    def native_unit_of_measurement(self) -> str | None:
        return VALVE_TYPES.get(self._device_type, (None, None, None, None, None))[2]

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the extra state attributes."""
        data = {}
        data.update(
            {
                "motor_position": self._motor_position,
                "motor_target_position": self._motor_target,
                "temperature_alert": self._temp_alert,
                "leak_icon": self.leak_icon,
                "valve_status": self._valve_info_status,
                "valve_cause": self._valve_info_cause,
                "valve_info_id": self._valve_info_id,
                "battery_level": voltage_to_percentage(self._battery_voltage, 4),
                "battery_voltage": self._battery_voltage,
                "battery_status": self._battery_status,
                "battery_icon": self.battery_icon,
                "power_supply": self._power_supply,
                "alert_motor_jam": self._stm8Error_motorJam,
                "alert_motor_position": self._stm8Error_motorPosition,
                "alert_motor_limit": self._stm8Error_motorLimit,
                "flow_alarm1": self._flow_alarm_1,
                "flow_alarm2": self._flow_alarm_2,
                "temp_action_low": self._temp_action_low,
                "batt_action_low": self._batt_action_low,
                "flow_meter_multiplier": self._flowmeter_multiplier,
                "flow_meter_offset": self._flowmeter_offset,
                "flow_meter_divisor": self._flowmeter_divisor,
                "flow_meter_model": self._flowmeter_model,
                "flow_meter_disable_timer": self._flowmeter_timer,
                "flow_meter_alert_delay": self._flowmeter_alert_delay,
                "flow_meter_alarm_length": self._flowmeter_alarm_length,
                "flowmeter_options": trigger_close(self._flowmeter_opt_action, self._flowmeter_opt_alarm),
                "water_leak_status": self._water_leak_status,
                "total_flow_count": L_2_sqm(self._total_kwh_count),
                "monthly_flow_count": L_2_sqm(self._monthly_kwh_count),
                "daily_flow_count": L_2_sqm(self._daily_kwh_count),
                "hourly_flow_count": L_2_sqm(self._hourly_kwh_count),
                "hourly_flow": L_2_sqm(self._hour_kwh),
                "daily_flow": L_2_sqm(self._today_kwh),
                "monthly_flow": L_2_sqm(self._month_kwh),
                "last_flow_stat_update": self._mark,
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
