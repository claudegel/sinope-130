"""
Support for Neviweb sensors connected via GT130 Zigbee.
model 5051 = WL4200, WL4200C and WL4200S water leak detector connected to GT130.
model 5053 = WL4200C, perimeter cable water leak detector connected to GT130 (will be removed).
model 5050 = WL4200, WL4210 and WL4200S, water leak detector connected to Sedna valve.
model 5052 = WL4200, WL4200C perimeter cable water leak detector connected to sedna 2 gen.
model 4210 = WL4210, WL4210S connected to GT130.
model 42102 = WL4210, WL4210S connected to sedna valve.
model 5056 = LM4110-ZB, level monitor (SE500ZB).
model 5055 = LM4110-LTE, level monitor (SE5000), multiples tanks.
model 130 = gateway GT130.
model 3156 = gateway GT4220WF, GT4220WF-M for mesh valve network.
For more details about this platform, please refer to the documentation at
https://www.sinopetech.com/en/support/#api
"""

from __future__ import annotations

import datetime
import logging
import time
from collections.abc import Mapping
from dataclasses import replace
from threading import Lock
from typing import Any, cast, override

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfVolume,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_ACTIVE,
    ATTR_ANGLE,
    ATTR_BATT_ALERT,
    ATTR_BATT_PERCENT_NORMAL,
    ATTR_BATT_STATUS_NORMAL,
    ATTR_BATTERY_STATUS,
    ATTR_BATTERY_TYPE,
    ATTR_BATTERY_VOLTAGE,
    ATTR_CONF_CLOSURE,
    ATTR_ERROR_CODE_SET1,
    ATTR_FUEL_ALERT,
    ATTR_FUEL_PERCENT_ALERT,
    ATTR_GAUGE_TYPE,
    ATTR_LEAK_ALERT,
    ATTR_MODE,
    ATTR_OCCUPANCY,
    ATTR_REFUEL,
    ATTR_ROOM_TEMP_ALARM,
    ATTR_ROOM_TEMPERATURE,
    ATTR_RSSI,
    ATTR_SAMPLING,
    ATTR_SENSOR_TYPE,
    ATTR_STATUS,
    ATTR_TANK_HEIGHT,
    ATTR_TANK_PERCENT,
    ATTR_TANK_TYPE,
    ATTR_TEMP_ALERT,
    ATTR_WATER_LEAK_STATUS,
    DOMAIN,
    ENERGY_STAT_SENSORS,
    FULL_MODEL,
    ICON_URL,
    MANUFACTURER,
    MODEL_ATTRIBUTES,
    RUNTIME_COMPATIBLE_MODELS,
    RUNTIME_PREFIXES,
    SERVICE_SET_ACTIVATION,
    SERVICE_SET_BATTERY_ALERT,
    SERVICE_SET_BATTERY_TYPE,
    SERVICE_SET_FUEL_ALERT,
    SERVICE_SET_GAUGE_TYPE,
    SERVICE_SET_LOW_FUEL_ALERT,
    SERVICE_SET_NEVIWEB_STATUS,
    SERVICE_SET_REFUEL_ALERT,
    SERVICE_SET_SENSOR_CLOSURE_ACTION,
    SERVICE_SET_SENSOR_LEAK_ALERT,
    SERVICE_SET_SENSOR_TEMP_ALERT,
    SERVICE_SET_TANK_HEIGHT,
    SERVICE_SET_TANK_TYPE,
    SIGNAL_EVENTS_CHANGED,
    SKU_WITHOUT_ENERGY_STATS,
    SKU_WITHOUT_FLOW_STATS,
    STATE_WATER_LEAK,
    TH6_MODES_VALUES,
    USAGE_SENSORS,
    VALVE_MODEL,
    VERSION,
    WATER_STAT_SENSORS,
)
from .coordinator import Neviweb130Client, Neviweb130Coordinator
from .helpers import (
    NamingHelper,
    Neviweb130SensorEntityDescription,
    async_notify_critical,
    async_notify_once_or_update,
    async_safe_get_device_attributes,
    file_exists,
    generate_runtime_count_attributes,
    generate_runtime_sensor_descriptions,
    translate_error,
)
from .schema import (
    HA_TO_NEVIWEB_GAUGE,
    HA_TO_NEVIWEB_HEIGHT,
    HA_TO_NEVIWEB_LEVEL,
    SET_ACTIVATION_SCHEMA,
    SET_BATTERY_ALERT_SCHEMA,
    SET_BATTERY_TYPE_SCHEMA,
    SET_FUEL_ALERT_SCHEMA,
    SET_GAUGE_TYPE_SCHEMA,
    SET_LOW_FUEL_ALERT_SCHEMA,
    SET_NEVIWEB_STATUS_SCHEMA,
    SET_REFUEL_ALERT_SCHEMA,
    SET_SENSOR_CLOSURE_ACTION_SCHEMA,
    SET_SENSOR_LEAK_ALERT_SCHEMA,
    SET_SENSOR_TEMP_ALERT_SCHEMA,
    SET_TANK_HEIGHT_SCHEMA,
    SET_TANK_TYPE_SCHEMA,
    WEATHER_ICON_MAP,
)

_LOGGER = logging.getLogger(__name__)

SNOOZE_TIME = 1200

UPDATE_ATTRIBUTES = [ATTR_BATTERY_VOLTAGE, ATTR_BATTERY_STATUS]

IMPLEMENTED_GATEWAY = [130, 3156]
IMPLEMENTED_TANK_MONITOR = [5056]
IMPLEMENTED_LTE_TANK_MONITOR = [5055]
IMPLEMENTED_SENSOR_MODEL = [5051, 5053]
IMPLEMENTED_NEW_SENSOR_MODEL = [4210]
IMPLEMENTED_NEW_CONNECTED_SENSOR = [42102]
IMPLEMENTED_CONNECTED_SENSOR = [5050, 5052]
IMPLEMENTED_DEVICE_MODEL = (
    IMPLEMENTED_SENSOR_MODEL
    + IMPLEMENTED_TANK_MONITOR
    + IMPLEMENTED_LTE_TANK_MONITOR
    + IMPLEMENTED_CONNECTED_SENSOR
    + IMPLEMENTED_GATEWAY
    + IMPLEMENTED_NEW_SENSOR_MODEL
    + IMPLEMENTED_NEW_CONNECTED_SENSOR
)

# Define attributes to be monitored for each device type

SENSOR_TYPES: tuple[Neviweb130SensorEntityDescription, ...] = (
    #  Common attributes
    Neviweb130SensorEntityDescription(
        key="rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="rssi",
        value_fn=lambda data: data["rssi"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        unit_class="signal_strength",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:wifi",
    ),
    Neviweb130SensorEntityDescription(
        key="total_kwh_count",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="total_kwh_count",
        value_fn=lambda data: data.get("total_kwh_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="monthly_kwh_count",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="monthly_kwh_count",
        value_fn=lambda data: data.get("monthly_kwh_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="daily_kwh_count",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="daily_kwh_count",
        value_fn=lambda data: data.get("daily_kwh_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="hourly_kwh_count",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="hourly_kwh_count",
        value_fn=lambda data: data.get("hourly_kwh_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="monthly_kwh",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="monthly_kwh",
        value_fn=lambda data: data.get("monthly_kwh"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="daily_kwh",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="daily_kwh",
        value_fn=lambda data: data.get("daily_kwh"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="hourly_kwh",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        translation_key="hourly_kwh",
        value_fn=lambda data: data.get("hourly_kwh"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        unit_class="energy",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="wattage",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="wattage",
        value_fn=lambda data: data["wattage"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfPower.WATT,
        unit_class="power",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:lightning-bolt",
    ),
    Neviweb130SensorEntityDescription(
        key="wattage_instant",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="wattage_instant",
        value_fn=lambda data: data["wattage_instant"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfPower.WATT,
        unit_class="power",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:flash",
    ),
    #  Climate attributes
    Neviweb130SensorEntityDescription(
        key="pi_heating_demand",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="pi_heating_demand",
        value_fn=lambda data: data["pi_heating_demand"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=PERCENTAGE,
        unit_class="percentage",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    Neviweb130SensorEntityDescription(
        key="native_current_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="current_temperature",
        value_fn=lambda data: data["current_temperature"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        unit_class="temperature",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    Neviweb130SensorEntityDescription(
        key="current_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="humidity",
        value_fn=lambda data: data["current_humidity"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=PERCENTAGE,
        unit_class="percentage",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:water-percent",
    ),
    Neviweb130SensorEntityDescription(
        key="gfci_status",
        translation_key="gfci_status",
        value_fn=lambda data: data["gfci_status"],
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:alarm",
    ),
    Neviweb130SensorEntityDescription(
        key="outdoor_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="outdoor_temp",
        value_fn=lambda data: data["outdoor_temp"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        unit_class="temperature",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    Neviweb130SensorEntityDescription(
        key="weather_icon",
        translation_key="weather_icon",
        value_fn=lambda data: data["weather_icon"],
        signal=SIGNAL_EVENTS_CHANGED,
        icon="mdi:weather-partly-snowy-rainy",
    ),
    #  Valve attributes
    Neviweb130SensorEntityDescription(
        key="total_flow_count",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="total_flow_count",
        value_fn=lambda data: data.get("total_flow_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="monthly_flow_count",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="monthly_flow_count",
        value_fn=lambda data: data.get("monthly_flow_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="daily_flow_count",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="daily_flow_count",
        value_fn=lambda data: data.get("daily_flow_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="hourly_flow_count",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="hourly_flow_count",
        value_fn=lambda data: data.get("hourly_flow_count"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="monthly_flow",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="monthly_flow",
        value_fn=lambda data: data.get("monthly_flow"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="daily_flow",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        translation_key="daily_flow",
        value_fn=lambda data: data.get("daily_flow"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="hourly_flow",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL,
        translation_key="hourly_flow",
        value_fn=lambda data: data.get("hourly_flow"),
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        unit_class="volume",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:water",
    ),
    Neviweb130SensorEntityDescription(
        key="motor_position",
        device_class=None,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="motor_position",
        value_fn=lambda data: data["motor_position"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement="%",
        unit_class="percentage",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:valve",
    ),
    Neviweb130SensorEntityDescription(
        key="motor_target",
        device_class=None,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="motor_target",
        value_fn=lambda data: data["motor_target"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement="%",
        unit_class="percentage",
        mean_type=StatisticMeanType.NONE,
        icon="mdi:valve",
    ),
    #  Real sensors attributes
    Neviweb130SensorEntityDescription(
        key="gauge_angle",
        device_class=None,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        translation_key="gauge_angle",
        value_fn=lambda data: data["gauge_angle"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement="°",
        unit_class="angle",
        mean_type=StatisticMeanType.ARITHMETIC,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:gauge",
    ),
    Neviweb130SensorEntityDescription(
        key="battery_level",
        device_class=None,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="battery_level",
        value_fn=lambda data: data["battery_level"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement="%",
        unit_class="percentage",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:battery",
    ),
    Neviweb130SensorEntityDescription(
        key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="battery_voltage",
        value_fn=lambda data: data["battery_voltage"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        unit_class=None,
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:battery-high",
    ),
    Neviweb130SensorEntityDescription(
        key="sensor_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="sensor_temperature",
        value_fn=lambda data: data["sensor_temperature"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        unit_class="temperature",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    #  Switch attributes
    Neviweb130SensorEntityDescription(
        key="room_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class="measurement",
        translation_key="humidity",
        value_fn=lambda data: data["room_humidity"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        unit_class="humidity",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:water-percent",
    ),
    Neviweb130SensorEntityDescription(
        key="room_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="room_temperature",
        value_fn=lambda data: data["room_temperature"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        unit_class="temperature",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    Neviweb130SensorEntityDescription(
        key="extern_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="extern_temperature",
        value_fn=lambda data: data["extern_temperature"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        unit_class="temperature",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    Neviweb130SensorEntityDescription(
        key="water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="water_temperature",
        value_fn=lambda data: data["water_temperature"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        unit_class="temperature",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:thermometer",
    ),
    Neviweb130SensorEntityDescription(
        key="wifirssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        translation_key="wifirssi",
        value_fn=lambda data: data["wifirssi"],
        signal=SIGNAL_EVENTS_CHANGED,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        unit_class="signal_strength",
        mean_type=StatisticMeanType.ARITHMETIC,
        icon="mdi:wifi",
    ),
)


def usage_sensor_description(key: str, is_water: bool) -> Neviweb130SensorEntityDescription:
    """Describe a usage sensor, for electricity or water.

    Usages are integers in Wh or mL (see energy_records.py). Home Assistant shows them in kWh, or in
    the volume unit of the user; the unit can be changed in the settings of the entity.
    """
    return Neviweb130SensorEntityDescription(
        key=key,
        device_class=SensorDeviceClass.WATER if is_water else SensorDeviceClass.ENERGY,
        # No state class: the Energy dashboard must use the statistic of the device, not these sensors
        state_class=None,
        translation_key=key,
        # HA doesn't accept mL for water: Neviweb130UsageSensor converts them to litres
        native_unit_of_measurement=UnitOfVolume.LITERS if is_water else UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=None if is_water else UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=1 if is_water else 2,
        icon="mdi:water" if is_water else "mdi:lightning-bolt",
    )


# Add runtime-generated sensor descriptions
for prefix in RUNTIME_PREFIXES:
    runtime_desc = generate_runtime_sensor_descriptions(TH6_MODES_VALUES, prefix)
    SENSOR_TYPES = (*SENSOR_TYPES, *runtime_desc)


def get_attributes_for_model(model: int, sku: str | None = None) -> list[str]:
    """Select entity attributes specific for this model."""
    result = list(MODEL_ATTRIBUTES.get(int(model), {}).get("sensor", []))
    if sku:
        sku_upper = sku.strip().upper()
        if sku_upper in SKU_WITHOUT_FLOW_STATS:
            result = [a for a in result if a not in WATER_STAT_SENSORS]
        if sku_upper in SKU_WITHOUT_ENERGY_STATS:
            result = [a for a in result if a not in ENERGY_STAT_SENSORS]
    _LOGGER.debug("Sensor entities found for model %s = %s", model, result)
    return result


def determine_device_type(model):
    if model in IMPLEMENTED_SENSOR_MODEL or model in IMPLEMENTED_NEW_SENSOR_MODEL:
        return "leak"
    elif model in IMPLEMENTED_TANK_MONITOR or model in IMPLEMENTED_LTE_TANK_MONITOR:
        return "level"
    elif model in IMPLEMENTED_CONNECTED_SENSOR or model in IMPLEMENTED_NEW_CONNECTED_SENSOR:
        return "leak"
    return "gateway"


def get_sensor_class(model):
    if model in IMPLEMENTED_SENSOR_MODEL or model in IMPLEMENTED_NEW_SENSOR_MODEL:
        return Neviweb130Sensor
    elif model in IMPLEMENTED_CONNECTED_SENSOR or model in IMPLEMENTED_NEW_CONNECTED_SENSOR:
        return Neviweb130ConnectedSensor
    elif model in IMPLEMENTED_TANK_MONITOR or model in IMPLEMENTED_LTE_TANK_MONITOR:
        return Neviweb130TankSensor
    elif model in IMPLEMENTED_GATEWAY:
        return Neviweb130GatewaySensor
    return None


# TH6xxxWF group
for model in RUNTIME_COMPATIBLE_MODELS["TH6"]:
    if model in MODEL_ATTRIBUTES:
        for prefix in RUNTIME_PREFIXES:
            attrs = generate_runtime_count_attributes(TH6_MODES_VALUES, prefix)
            MODEL_ATTRIBUTES[model]["sensor"].extend(a for a in attrs if a not in MODEL_ATTRIBUTES[model]["sensor"])


def get_firmware(device_info):
    return "{major}.{middle}.{minor}".format(**device_info["signature"]["softVersion"])


def create_physical_sensors(data, entry, coordinator, device_registry):
    entities: list[SensorEntity] = []

    config_prefix = data["prefix"]
    platform = __name__.split(".")[-1]  # "sensor"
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
                manufacturer=MANUFACTURER,
                model=device_info.get("sku") or str(model),
                model_id=str(model),
                sw_version=get_firmware(device_info),
            )

            device_class = get_sensor_class(model)
            if device_class:
                if device_class == Neviweb130GatewaySensor:
                    device = device_class(
                        data,
                        device_info,
                        device_name,
                        device_type,
                        device_info["sku"],
                        get_firmware(device_info),
                        device_info["location$id"],
                        device_family,
                        coordinator,
                        entry,
                    )
                else:
                    device = device_class(
                        data,
                        device_info,
                        device_name,
                        device_type,
                        device_info["sku"],
                        get_firmware(device_info),
                        device_family,
                        coordinator,
                        entry,
                    )

                _LOGGER.debug("Device registered = %s, name: %s", device_info["id"], device_name)

                if device is not None:
                    entities.append(device)
                    coordinator.register_device(device)

    return entities


async def create_attribute_sensors(hass, entry, data, coordinator, device_registry):
    entities: list[SensorEntity] = []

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
            sku = device_info.get("sku")
            if model not in FULL_MODEL:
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
                manufacturer=MANUFACTURER,
                model=device_info.get("sku") or str(model),
                model_id=str(model),
                sw_version=get_firmware(device_info),
            )

            attributes_name = get_attributes_for_model(model, sku)
            has_usage = any(attribute in USAGE_SENSORS for attribute in attributes_name)
            for attribute in attributes_name:
                sensor_class: type[Neviweb130DeviceAttributeSensor] = Neviweb130DeviceAttributeSensor
                descriptions = SENSOR_TYPES
                if attribute in USAGE_SENSORS:
                    sensor_class = Neviweb130UsageSensor
                    descriptions = (usage_sensor_description(attribute, is_water=model in VALVE_MODEL),)
                for desc in descriptions:
                    if desc.key == attribute:
                        if has_usage and attribute in (*ENERGY_STAT_SENSORS, *WATER_STAT_SENSORS):
                            # Former names of the usage sensors: not enabled on new installations
                            desc = replace(desc, entity_registry_enabled_default=attribute in USAGE_SENSORS)
                        entities.append(
                            sensor_class(
                                client=data["neviweb130_client"],
                                device=device_info,
                                device_name=device_name,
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
    """Set up the Neviweb sensor."""
    data = hass.data[DOMAIN][entry.entry_id]
    # data["scan_interval"]
    # data["notify"]

    if "neviweb130_client" not in data:
        _LOGGER.error("Neviweb130 client initialization failed.")
        return

    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    device_registry = dr.async_get(hass)

    entities: list[SensorEntity] = []

    #  Add sensors
    entities += create_physical_sensors(data, entry, coordinator, device_registry)

    #  Add attribute sensors for each device type
    entities += await create_attribute_sensors(hass, entry, data, coordinator, device_registry)

    # Add daily request counter sensor
    counter = data["counter"]
    entities.append(Neviweb130DailyRequestSensor(hass, counter, entry))

    async_add_entities(entities)

    entity_map: dict[str, SensorEntity] | None = None
    _entity_map_lock = Lock()

    async def get_sensor(service: ServiceCall) -> SensorEntity:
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

        sensor = entity_map.get(entity_id)
        if not sensor:
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=entity_id,
                domain=DOMAIN,
                platform="sensor",
            )
            raise ServiceValidationError(msg)
        return sensor

    async def set_sensor_leak_alert_service(service: ServiceCall) -> None:
        """Set water leak sensor leak alert action."""
        sensor = await get_sensor(service)
        typed_sensor = cast(Neviweb130BaseSensor, sensor)
        value = {"id": typed_sensor.id, "leak": service.data[ATTR_LEAK_ALERT]}
        await typed_sensor.async_set_sensor_leak_alert(value)
        typed_sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_sensor_temp_alert_service(service: ServiceCall) -> None:
        """Set water leak sensor low temperature alert action."""
        sensor = await get_sensor(service)
        typed_sensor = cast(Neviweb130BaseSensor, sensor)
        value = {"id": typed_sensor.id, "temp": service.data[ATTR_TEMP_ALERT]}
        await typed_sensor.async_set_sensor_temp_alert(value)
        typed_sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_sensor_closure_action_service(service: ServiceCall) -> None:
        """Set water leak sensor connected to Sedna valve closure action in case of leak alert."""
        sensor = await get_sensor(service)
        typed_sensor = cast(Neviweb130BaseSensor, sensor)
        value = {"id": typed_sensor.id, "close": service.data[ATTR_CONF_CLOSURE]}
        await typed_sensor.async_set_sensor_closure_action(value)
        typed_sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_battery_type_service(service: ServiceCall) -> None:
        """Set battery type for water leak sensor."""
        sensor = await get_sensor(service)
        typed_sensor = cast(Neviweb130BaseSensor, sensor)
        value = {"id": typed_sensor.id, "type": service.data[ATTR_BATTERY_TYPE]}
        await typed_sensor.async_set_battery_type(value)
        typed_sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_tank_type_service(service: ServiceCall) -> None:
        """Set tank type for fuel tank."""
        sensor = await get_sensor(service)
        if not isinstance(sensor, Neviweb130TankSensor):
            msg = await translate_error(
                hass,
                "cannot_use_entity",
                entity=sensor.entity_id,
                service="set_tank_type",
            )
            raise ServiceValidationError(msg)
        value = {"id": sensor.id, "type": service.data[ATTR_TANK_TYPE]}
        await sensor.async_set_tank_type(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_gauge_type_service(service: ServiceCall) -> None:
        """Set gauge type for propane tank."""
        sensor = await get_sensor(service)
        if not isinstance(sensor, Neviweb130TankSensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=sensor.entity_id,
                domain=DOMAIN,
                platform="tank sensor",
            )
            raise ServiceValidationError(msg)
        value = {"id": sensor.id, "gauge": service.data[ATTR_GAUGE_TYPE]}
        await sensor.async_set_gauge_type(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_low_fuel_alert_service(service: ServiceCall) -> None:
        """Set low fuel alert on tank, propane or oil."""
        sensor = await get_sensor(service)
        if not isinstance(sensor, Neviweb130TankSensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=sensor.entity_id,
                domain=DOMAIN,
                platform="tank sensor",
            )
            raise ServiceValidationError(msg)
        value = {"id": sensor.id, "low": service.data[ATTR_FUEL_PERCENT_ALERT]}
        await sensor.async_set_low_fuel_alert(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_tank_height_service(service: ServiceCall) -> None:
        """Set tank height for oil tank."""
        sensor = await get_sensor(service)
        if not isinstance(sensor, Neviweb130TankSensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=sensor.entity_id,
                domain=DOMAIN,
                platform="tank sensor",
            )
            raise ServiceValidationError(msg)
        value = {"id": sensor.id, "height": service.data[ATTR_TANK_HEIGHT]}
        await sensor.async_set_tank_height(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_fuel_alert_service(service: ServiceCall) -> None:
        """Set fuel alert for LM4110-ZB."""
        sensor = await get_sensor(service)
        if not isinstance(sensor, Neviweb130TankSensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=sensor.entity_id,
                domain=DOMAIN,
                platform="tank sensor",
            )
            raise ServiceValidationError(msg)
        value = {"id": sensor.id, "fuel": service.data[ATTR_FUEL_ALERT]}
        await sensor.async_set_fuel_alert(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_refuel_alert_service(service: ServiceCall) -> None:
        """Set refuel alert for LM4110-ZB."""
        sensor = await get_sensor(service)
        if not isinstance(sensor, Neviweb130TankSensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=sensor.entity_id,
                domain=DOMAIN,
                platform="tank sensor",
            )
            raise ServiceValidationError(msg)
        value = {"id": sensor.id, "refuel": service.data[ATTR_REFUEL]}
        await sensor.async_set_refuel_alert(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_battery_alert_service(service: ServiceCall) -> None:
        """Set battery alert for LM4110-ZB and leak sensors."""
        sensor = await get_sensor(service)
        typed_sensor = cast(Neviweb130BaseSensor, sensor)
        if isinstance(sensor, Neviweb130GatewaySensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=sensor.entity_id,
                domain=DOMAIN,
                platform="tank sensor or leak sensor",
            )
            raise ServiceValidationError(msg)
        value = {"id": typed_sensor.id, "batt": service.data[ATTR_BATT_ALERT]}
        await typed_sensor.async_set_battery_alert(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_activation_service(service: ServiceCall) -> None:
        """Activate or deactivate Neviweb polling for missing device."""
        sensor = await get_sensor(service)
        typed_sensor = cast(Neviweb130BaseSensor, sensor)
        value = {"id": typed_sensor.id, "active": service.data[ATTR_ACTIVE]}
        await typed_sensor.async_set_activation(value)
        typed_sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    async def set_neviweb_status_service(service: ServiceCall) -> None:
        """Set Neviweb global status, home or away."""
        entity_id = service.data.get(ATTR_ENTITY_ID)

        sensor = await get_sensor(service)

        if not isinstance(sensor, Neviweb130GatewaySensor):
            msg = await translate_error(
                hass,
                "entity_must_be_domain",
                entity=entity_id,
                domain=DOMAIN,
                platform="sensor",
            )
            raise ServiceValidationError(msg)

        value = {"id": sensor.id, "mode": service.data[ATTR_MODE]}
        await sensor.async_set_neviweb_status(value)
        sensor.async_schedule_update_ha_state(True)
        hass.async_create_task(coordinator.async_request_refresh())

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SENSOR_LEAK_ALERT,
        set_sensor_leak_alert_service,
        schema=SET_SENSOR_LEAK_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SENSOR_TEMP_ALERT,
        set_sensor_temp_alert_service,
        schema=SET_SENSOR_TEMP_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SENSOR_CLOSURE_ACTION,
        set_sensor_closure_action_service,
        schema=SET_SENSOR_CLOSURE_ACTION_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_BATTERY_TYPE,
        set_battery_type_service,
        schema=SET_BATTERY_TYPE_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_TANK_TYPE,
        set_tank_type_service,
        schema=SET_TANK_TYPE_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_GAUGE_TYPE,
        set_gauge_type_service,
        schema=SET_GAUGE_TYPE_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_LOW_FUEL_ALERT,
        set_low_fuel_alert_service,
        schema=SET_LOW_FUEL_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_TANK_HEIGHT,
        set_tank_height_service,
        schema=SET_TANK_HEIGHT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_FUEL_ALERT,
        set_fuel_alert_service,
        schema=SET_FUEL_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_REFUEL_ALERT,
        set_refuel_alert_service,
        schema=SET_REFUEL_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_BATTERY_ALERT,
        set_battery_alert_service,
        schema=SET_BATTERY_ALERT_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ACTIVATION,
        set_activation_service,
        schema=SET_ACTIVATION_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_NEVIWEB_STATUS,
        set_neviweb_status_service,
        schema=SET_NEVIWEB_STATUS_SCHEMA,
    )


def neviweb_to_ha_gauge(value):
    keys = [k for k, v in HA_TO_NEVIWEB_GAUGE.items() if v == value]
    if keys:
        return keys[0]
    return None


def neviweb_to_ha_level(value):
    keys = [k for k, v in HA_TO_NEVIWEB_LEVEL.items() if v == value]
    if keys:
        return keys[0]
    return None


def voltage_to_percentage(voltage, type_val):
    """Convert voltage level from volt to percentage."""
    if voltage is None:
        return None
    if type_val == "alkaline":
        return int((min(voltage, 3.0) - 2.0) / (3.0 - 2.0) * 100)
    else:
        return int((min(voltage, 3.0) - 2.2) / (3.0 - 2.2) * 100)


def neviweb_to_ha_height(value):
    keys = [k for k, v in HA_TO_NEVIWEB_HEIGHT.items() if v == value]
    if keys:
        return keys[0]
    return None


def convert(sampling):
    """Convert Neviweb sampling timestamp to datetime."""

    if sampling is None:
        return None

    try:
        ts = int(sampling) // 1000
    except (ValueError, TypeError):
        _LOGGER.debug("Invalid sampling timestamp: %s", sampling)
        return None

    return dt_util.utc_from_timestamp(ts)


def convert_to_percent(angle, low, high):
    """Convert tank gauge angle to tank percentage."""

    if angle is None or low is None or high is None:
        return None

    x = angle
    x_min = 110
    if low == 5:
        x_max = 415
        delta = 55
    else:
        x_max = 406
        delta = 46
    if delta <= x <= 70:
        x = delta
    if 0 <= x <= delta:
        x = x + 360
    y = (x - x_min) / (x_max - x_min)

    value_range = high - low
    pct = y * value_range + low

    return round(pct)


class Neviweb130BaseSensor(CoordinatorEntity):
    """Common base class for all Neviweb sensors."""

    def __init__(self, data, device_info, name, device_type, sku, firmware, family, coordinator, entry):
        super().__init__(coordinator)
        _LOGGER.debug("Setting up %s: %s", name, device_info)
        self._device = device_info
        self._name = name
        self._sku = sku
        self._firmware = firmware
        self._family = str(family)
        self._client = data["neviweb130_client"]
        self._notify = data["notify"]
        self._prefix = data["prefix"]
        self._entry = entry
        self._id = str(device_info["id"])
        self._device_model = str(device_info["signature"]["model"])
        self._device_model_cfg = str(device_info["signature"]["modelCfg"])
        self._hard_rev = str(device_info["signature"]["hardRev"])
        self._identifier = device_info["identifier"]
        self._device_type = device_type
        self._is_leak = (
            device_info["signature"]["model"] in IMPLEMENTED_SENSOR_MODEL
            or device_info["signature"]["model"] in IMPLEMENTED_NEW_SENSOR_MODEL
        )
        self._is_connected = (
            device_info["signature"]["model"] in IMPLEMENTED_CONNECTED_SENSOR
            or device_info["signature"]["model"] in IMPLEMENTED_NEW_CONNECTED_SENSOR
        )
        self._is_new_connected = device_info["signature"]["model"] in IMPLEMENTED_NEW_CONNECTED_SENSOR
        self._is_new_leak = (
            device_info["signature"]["model"] in IMPLEMENTED_NEW_SENSOR_MODEL
            or device_info["signature"]["model"] in IMPLEMENTED_NEW_CONNECTED_SENSOR
        )
        self._is_lte_monitor = device_info["signature"]["model"] in IMPLEMENTED_LTE_TANK_MONITOR
        self._is_monitor = device_info["signature"]["model"] in IMPLEMENTED_TANK_MONITOR
        self._is_gateway = device_info["signature"]["model"] in IMPLEMENTED_GATEWAY
        self._active: bool = True
        self._angle: int | None = None
        self._batt_percent_normal = None
        self._batt_status_normal = None
        self._battery_alert: bool | None = None
        self._battery_status = None
        self._battery_type: str = "alkaline"
        self._battery_voltage = None
        self._closure_action: str | None = None
        self._cur_temp = None
        self._error_code = None
        self._fuel_alert: bool | None = None
        self._fuel_percent_alert: int | None = None
        self._gauge_type: str | None = None
        self._have_stat: bool = False
        self._leak_alert: bool | None = None
        self._leak_status: str = "ok"
        self._rssi = None
        self._sampling = None
        self._sensor_type = None
        self._snooze: float = 0.0
        self._tank_height: str | None = None
        self._tank_percent: float | None = None
        self._tank_type: str | None = None
        self._temp_alert: bool | None = None
        self._temp_status = None

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._id)},
            name=self._name,
            manufacturer=MANUFACTURER,
            model=self._sku or self._device_model,
            model_id=self._device_model,
            sw_version=self._firmware,
            hw_version=self._hard_rev,
            serial_number=self._identifier,
            configuration_url="https://www.sinopetech.com/support",
        )

    @property
    @override
    def unique_id(self) -> str:
        """Return unique ID based on Neviweb device ID."""
        return f"{self._entry.entry_id}_{self._id}"

    @property
    def id(self) -> str:
        """Alias for DataUpdateCoordinator."""
        return self._id

    @property
    def entity_picture(self) -> str | None:
        """Replace entity picture by leak icon."""
        if self._leak_status is None:
            return None

        icon_path = self.icon_type
        if icon_path is not None and file_exists(self.hass, icon_path):
            return icon_path

        return None

    @property
    @override
    def name(self):
        """Return the name of the sensor."""
        return self._name

    @property
    @override
    def icon(self) -> str | None:
        """Return the icon to use in the frontend."""
        return None

    @property
    def leak_status(self) -> str:
        """Return current sensor leak status: 'water' or 'ok'."""
        return self._leak_status

    @property
    def icon_type(self) -> str | None:
        """Select icon file based on leak_status value."""
        if self._is_gateway or self._is_monitor:
            return None

        is_water_sensor = self._is_leak or self._is_connected
        if is_water_sensor:
            return f"{ICON_URL}/drop.png" if self.leak_status == "ok" else f"{ICON_URL}/leak.png"
        return None

    @property
    def battery_icon(self) -> str | None:
        """Return battery icon file based on battery voltage."""
        if self._is_gateway:
            return None

        batt = (
            voltage_to_percentage(self._battery_voltage, "lithium") if self._is_monitor else self._batt_percent_normal
        )

        if batt is None:
            return f"{ICON_URL}/battery-unknown.png"

        level = min(batt // 20 + 1, 5)
        return f"{ICON_URL}/battery-{level}.png"

    @property
    def rssi(self):
        if self._rssi is not None:
            return self._rssi
        return None

    @property
    def activation(self) -> bool | None:
        return bool(self._active)

    @property
    def leak_alert(self) -> bool | None:
        return self._leak_alert

    @property
    def temp_alert(self) -> bool | None:
        return self._temp_alert

    @property
    def batt_alert(self) -> bool | None:
        return self._battery_alert

    @property
    def batt_type(self) -> str | None:
        return self._battery_type

    @property
    def action_close(self) -> str | None:
        return self._closure_action

    @property
    def tank_type(self) -> str | None:
        return self._tank_type

    @property
    def tank_height(self) -> str | None:
        return self._tank_height

    @property
    def gauge_type(self) -> str | None:
        return self._gauge_type

    @property
    def sensor_type(self) -> str | None:
        """Define which sensor is attached to device."""
        return self._sensor_type

    @property
    def battery_voltage(self):
        """Return the current battery voltage of the sensor in %."""
        return voltage_to_percentage(self._battery_voltage, self._battery_type)

    @property
    def battery_status(self):
        """Return the current battery status."""
        return self._battery_status

    @property
    def battery_level(self):
        """Return battery level in %."""
        return voltage_to_percentage(self._battery_voltage, self._battery_type)

    @property
    def safe_mode(self) -> bool:
        """Return whether safe mode is active for this device."""
        return self._id in self._client.safe_mode

    @property
    def sensor_temperature(self):
        """Return leak sensor room temperature."""
        return self._cur_temp

    async def async_set_sensor_leak_alert(self, value):
        """Set water leak sensor leak alert action."""
        await self._client.async_set_sensor_leak_alert(value["id"], value["leak"])
        self._leak_alert = value["leak"]

    async def async_set_sensor_temp_alert(self, value):
        """Set water leak sensor low temperature alert action."""
        await self._client.async_set_sensor_temp_alert(value["id"], value["temp"])
        self._temp_alert = value["temp"]

    async def async_set_sensor_closure_action(self, value):
        """Set water leak sensor connected to Sedna valve closure action in case of leak alert."""
        await self._client.async_set_sensor_closure_action(value["id"], value["close"])
        self._closure_action = value["close"]

    async def async_set_battery_alert(self, value):
        """Set low battery alert LM4110-ZB sensor."""
        await self._client.async_set_battery_alert(value["id"], value["batt"])
        self._battery_alert = value["batt"]

    async def async_set_battery_type(self, value):
        """Set battery type, alkaline or lithium for water leak sensor."""
        await self._client.async_set_battery_type(value["id"], value["type"])
        self._battery_type = value["type"]

    async def async_set_activation(self, value):
        """Activate (True) or deactivate (False) Neviweb polling for a missing device."""
        self._active = value["active"]

    async def async_log_error(self, error_data):
        """Send error message to LOG."""
        if error_data == "USRSESSEXP":
            msg = await translate_error(self.hass, "usr_session")
            _LOGGER.warning(msg)
            if self._notify == "notification" or self._notify == "both":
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
                + "did not respond to the server within the prescribed delay"
                + " (SKU: %s)",
                self._name,
                self._id,
                self._sku,
            )
        elif error_data == "SVCERR":
            _LOGGER.warning(
                "Service error, device not available retry later %s (id: %s): %s...(SKU: %s)",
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


class Neviweb130Sensor(Neviweb130BaseSensor, SensorEntity):
    """Implementation of a Neviweb sensor connected to GT130."""

    async def async_update(self) -> None:
        if self._active:
            if self._is_leak:
                LEAK_ATTRIBUTE = [
                    ATTR_WATER_LEAK_STATUS,
                    ATTR_ROOM_TEMPERATURE,
                    ATTR_ROOM_TEMP_ALARM,
                    ATTR_LEAK_ALERT,
                    ATTR_BATTERY_TYPE,
                    ATTR_BATT_ALERT,
                    ATTR_TEMP_ALERT,
                    ATTR_RSSI,
                    ATTR_BATT_PERCENT_NORMAL,
                    ATTR_BATT_STATUS_NORMAL,
                ]
            else:
                LEAK_ATTRIBUTE = []
            if self._is_new_leak:
                NEW_LEAK_ATTRIBUTE = [ATTR_ERROR_CODE_SET1, ATTR_SENSOR_TYPE]
            else:
                NEW_LEAK_ATTRIBUTE = []

            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LEAK_ATTRIBUTE + NEW_LEAK_ATTRIBUTE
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

            if device_data and "error" not in device_data:
                if "errorCode" not in device_data:
                    if self._is_leak or self._is_new_leak:
                        leak_status = device_data.get(ATTR_WATER_LEAK_STATUS, self._leak_status)
                        if leak_status == "probe":
                            msg = await translate_error(
                                self.hass,
                                "error_code",
                                code=leak_status,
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
                            self._leak_status = leak_status
                        else:
                            self._leak_status = STATE_WATER_LEAK if leak_status == STATE_WATER_LEAK else "ok"
                        self._cur_temp = device_data[ATTR_ROOM_TEMPERATURE]
                        self._leak_alert = device_data[ATTR_LEAK_ALERT]
                        self._temp_status = device_data[ATTR_ROOM_TEMP_ALARM]
                        self._temp_alert = device_data[ATTR_TEMP_ALERT]
                        self._battery_alert = device_data[ATTR_BATT_ALERT]
                        self._battery_status = device_data.get(ATTR_BATTERY_STATUS, self._battery_status)
                        self._battery_type = device_data.get(ATTR_BATTERY_TYPE, self._battery_type)
                        self._batt_percent_normal = device_data.get(
                            ATTR_BATT_PERCENT_NORMAL,
                            self._batt_percent_normal,
                        )
                        self._batt_status_normal = device_data.get(ATTR_BATT_STATUS_NORMAL, self._batt_status_normal)
                        if self._is_new_leak:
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
                            self._sensor_type = device_data.get(ATTR_SENSOR_TYPE, self._sensor_type)
                        self._battery_voltage = device_data[ATTR_BATTERY_VOLTAGE]
                        self._rssi = device_data.get(ATTR_RSSI, self._rssi)

                else:
                    _LOGGER.warning("Error in reading device %s: (%s)", self._name, device_data)

            elif device_data is not None:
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
    def device_class(self):
        """Return the device class of this entity."""
        return SensorDeviceClass.ENUM

    @property
    def options(self) -> list[str]:
        return ["ok", "water", "probe"]

    @property
    @override
    def native_value(self) -> str:
        """Return the state of the sensor."""
        return self._leak_status

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the state attributes."""
        data = {}
        data.update(
            {
                "leak_status": self._leak_status,
                "temperature": self._cur_temp,
                "temp_alarm": self._temp_status,
                "temperature_alert": self._temp_alert,
                "leak_alert": self._leak_alert,
                "icon_type": self.icon_type,
                "battery_level": voltage_to_percentage(self._battery_voltage, self._battery_type),
                "battery_voltage": self._battery_voltage,
                "battery_status": self._battery_status,
                "battery_percent_normalized": self._batt_percent_normal,
                "battery_status_normalized": self._batt_status_normal,
                "battery_alert": self._battery_alert,
                "battery_type": self._battery_type,
                "battery_icon": self.battery_icon,
                "family": self._family,
                "rssi": self._rssi,
            }
        )
        if self._is_new_leak:
            data.update(
                {
                    "error_code": self._error_code,
                    "sensor_type": self._sensor_type,
                }
            )
        data.update(
            {
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": "Active" if self._active else "Inactive",
                "device_type": self._device_type,
                "id": self._id,
            }
        )
        return data


class Neviweb130ConnectedSensor(Neviweb130BaseSensor, SensorEntity):
    """Implementation of a Neviweb leak sensors connected to Sedna valve."""

    @override
    async def async_update(self) -> None:
        if self._active:
            if self._is_connected or self._is_new_connected:
                LEAK_ATTRIBUTE = [
                    ATTR_WATER_LEAK_STATUS,
                    ATTR_ROOM_TEMPERATURE,
                    ATTR_ROOM_TEMP_ALARM,
                    ATTR_BATTERY_TYPE,
                    ATTR_BATT_ALERT,
                    ATTR_TEMP_ALERT,
                    ATTR_BATT_PERCENT_NORMAL,
                    ATTR_BATT_STATUS_NORMAL,
                    ATTR_CONF_CLOSURE,
                ]
            else:
                LEAK_ATTRIBUTE = []
            if self._is_new_connected:
                NEW_LEAK_ATTRIBUTE = [ATTR_SENSOR_TYPE]
            else:
                NEW_LEAK_ATTRIBUTE = []

            """Get the latest data from Neviweb and update the state."""
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + LEAK_ATTRIBUTE + NEW_LEAK_ATTRIBUTE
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

            if device_data and "error" not in device_data:
                if "errorCode" not in device_data:
                    if self._is_connected or self._is_new_connected:
                        leak_status = device_data.get(ATTR_WATER_LEAK_STATUS, self._leak_status)
                        if leak_status == "probe":
                            msg = await translate_error(
                                self.hass,
                                "error_code",
                                code=leak_status,
                                message="",
                                name=self._name,
                                id=self._id,
                                sku=self._sku,
                            )
                            await async_notify_critical(
                                self.hass,
                                msg,
                                title=f"Neviweb130 integration {VERSION}",
                                notification_id="neviweb130_sensor_error",
                            )
                            self._leak_status = leak_status
                        else:
                            self._leak_status = STATE_WATER_LEAK if leak_status == STATE_WATER_LEAK else "ok"
                        self._cur_temp = device_data[ATTR_ROOM_TEMPERATURE]
                        self._temp_status = device_data[ATTR_ROOM_TEMP_ALARM]
                        self._temp_alert = device_data.get(ATTR_TEMP_ALERT, self._temp_alert)
                        self._battery_alert = device_data.get(ATTR_BATT_ALERT, self._battery_alert)
                        self._battery_status = device_data.get(ATTR_BATTERY_STATUS, self._battery_status)
                        self._battery_type = device_data.get(ATTR_BATTERY_TYPE, self._battery_type)
                        self._batt_percent_normal = device_data.get(
                            ATTR_BATT_PERCENT_NORMAL,
                            self._batt_percent_normal,
                        )
                        self._batt_status_normal = device_data.get(ATTR_BATT_STATUS_NORMAL, self._batt_status_normal)
                        self._closure_action = device_data[ATTR_CONF_CLOSURE]
                        self._battery_voltage = device_data[ATTR_BATTERY_VOLTAGE]
                        if self._is_new_connected:
                            self._sensor_type = device_data.get(ATTR_SENSOR_TYPE, self._sensor_type)
                else:
                    _LOGGER.warning("Error in reading device %s: (%s)", self._name, device_data)
            elif device_data is not None:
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
    def device_class(self):
        """Return the device class of this entity."""
        return SensorDeviceClass.ENUM

    @property
    def options(self) -> list[str]:
        return ["ok", "water", "probe"]

    @property
    @override
    def native_value(self) -> str:
        """Return the state of the sensor."""
        return self._leak_status

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the state attributes."""
        data = {}
        data.update(
            {
                "leak_status": self._leak_status,
                "temperature": self._cur_temp,
                "temp_alarm": self._temp_status,
                "temperature_alert": self._temp_alert,
                "icon_type": self.icon_type,
                "battery_level": voltage_to_percentage(self._battery_voltage, self._battery_type),
                "battery_voltage": self._battery_voltage,
                "battery_status": self._battery_status,
                "battery_percent_normalized": self._batt_percent_normal,
                "battery_status_normalized": self._batt_status_normal,
                "battery_alert": self._battery_alert,
                "battery_type": self._battery_type,
                "battery_icon": self.battery_icon,
                "closure_action": self._closure_action,
            }
        )
        if self._is_new_connected:
            data.update(
                {
                    "sensor_type": self._sensor_type,
                }
            )
        data.update(
            {
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": "Active" if self._active else "Inactive",
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )
        return data


class Neviweb130TankSensor(Neviweb130BaseSensor, SensorEntity):
    """Implementation of a Neviweb tank level sensor LM4110ZB."""

    _refuel: bool = False

    @override
    async def async_update(self) -> None:
        """Update device."""
        if self._active:
            if self._is_monitor:
                MONITOR_ATTRIBUTE = [
                    ATTR_ANGLE,
                    ATTR_TANK_PERCENT,
                    ATTR_TANK_TYPE,
                    ATTR_GAUGE_TYPE,
                    ATTR_TANK_HEIGHT,
                    ATTR_FUEL_ALERT,
                    ATTR_REFUEL,
                    ATTR_BATT_ALERT,
                    ATTR_FUEL_PERCENT_ALERT,
                    ATTR_ERROR_CODE_SET1,
                    ATTR_RSSI,
                ]
            else:
                MONITOR_ATTRIBUTE = [
                    ATTR_ANGLE,
                    ATTR_TANK_PERCENT,
                    ATTR_TANK_TYPE,
                    ATTR_GAUGE_TYPE,
                    ATTR_TANK_HEIGHT,
                ]
            start = time.time()
            attributes = UPDATE_ATTRIBUTES + MONITOR_ATTRIBUTE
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
            _LOGGER.debug(
                "Updating %s (%s sec): %s",
                self._name,
                elapsed,
                device_data,
            )

            if device_data and "error" not in device_data:
                if "errorCode" not in device_data:
                    self._angle = device_data[ATTR_ANGLE]["value"]
                    if self._angle == -2:
                        msg = await translate_error(
                            self.hass,
                            "gauge_disconnected",
                            name=self._name,
                            id=self._id,
                            sku=self._sku,
                        )
                        await async_notify_critical(
                            self.hass,
                            msg,
                            title=f"Neviweb130 integration {VERSION}",
                            notification_id="neviweb130_sensor_error",
                        )
                    self._sampling = device_data[ATTR_ANGLE][ATTR_SAMPLING]
                    self._tank_percent = device_data[ATTR_TANK_PERCENT]
                    self._tank_type = device_data[ATTR_TANK_TYPE]
                    self._tank_height = neviweb_to_ha_height(device_data[ATTR_TANK_HEIGHT])
                    self._gauge_type = neviweb_to_ha_gauge(device_data[ATTR_GAUGE_TYPE])
                    self._battery_voltage = device_data[ATTR_BATTERY_VOLTAGE]
                    if self._is_monitor:
                        self._fuel_alert = device_data[ATTR_FUEL_ALERT]
                        self._refuel = device_data[ATTR_REFUEL]
                        self._fuel_percent_alert = device_data[ATTR_FUEL_PERCENT_ALERT]
                        self._battery_alert = device_data[ATTR_BATT_ALERT]
                        self._rssi = device_data.get(ATTR_RSSI, self._rssi)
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
                    _LOGGER.warning(
                        "Error in reading device %s: (%s)",
                        self._name,
                        device_data,
                    )

            elif device_data is not None:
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
    def device_class(self) -> SensorDeviceClass | None:
        return None

    @property
    def native_unit_of_measurement(self) -> str | None:
        return PERCENTAGE

    @property
    def state_class(self) -> SensorStateClass | None:
        return SensorStateClass.MEASUREMENT

    @property
    @override
    def native_value(self) -> float | None:
        """Return the state of the tank sensor."""
        return float(self._tank_percent) if self._tank_percent is not None else None

    @property
    @override
    def icon_type(self) -> str | None:
        """Return the icon corresponding to gaz level"""
        base = "propane"

        if not self._is_monitor:
            return None

        if self._tank_percent is None:
            return f"{ICON_URL}/{base}-unknown.png"

        demand = self._tank_percent

        thresholds = [
            (1, "-0"),
            (11, "-1"),
            (21, "-2"),
            (31, "-3"),
            (41, "-4"),
            (51, "-5"),
            (61, "-6"),
            (71, "-7"),
        ]

        for limit, suffix in thresholds:
            if demand < limit:
                return f"{ICON_URL}/{base}{suffix}.png"

        return f"{ICON_URL}/{base}-8.png"

    @property
    def level_status(self) -> str | None:
        """Return current sensor fuel level status."""
        tank = self._tank_percent
        alert = self._fuel_percent_alert

        if tank is None or alert is None:
            return None

        return "OK" if tank > alert else "Low"

    @property
    def refuel_status(self):
        """Return current sensor refuel status."""
        if self._refuel:
            return "Refueled"
        else:
            return "Normal"

    @property
    def refuel_alert(self) -> bool:
        """Return True if alert is on."""
        return self._refuel

    @property
    def fuel_alert(self) -> bool | None:
        """Return True if fuel alert is on."""
        return self._fuel_alert

    @property
    def low_fuel_alert(self) -> str | None:
        """Return low fuel alert level."""
        return neviweb_to_ha_level(self._fuel_percent_alert)

    @property
    def gauge_angle(self) -> int | None:
        """Return gauge angle."""
        return self._angle

    @property
    def gauge_error(self) -> int | None:
        """Return gauge angle, -2 = disconnected, other values = connected."""
        return self._angle

    @property
    def battery_level(self):
        """Return gauge angle."""
        return voltage_to_percentage(self._battery_voltage, "lithium")

    @property
    def battery_voltage(self):
        """Return battery voltage."""
        return self._battery_voltage

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the state attributes."""
        data = {}
        data.update(
            {
                "gauge_angle": self._angle,
                "last_sampling_time": convert(self._sampling),
                "battery_level": voltage_to_percentage(self._battery_voltage, "lithium"),
                "battery_voltage": self._battery_voltage,
                "battery_icon": self.battery_icon,
                "tank_type": self._tank_type,
                "tank_height": self._tank_height,
                "tank_percent": self._tank_percent,
                "gauge_type": self._gauge_type,
            }
        )
        if self._is_monitor:
            data.update(
                {
                    "battery_alert": self._battery_alert,
                    "fuel_alert": "OK" if self._fuel_alert else "Low",
                    "refuel_alert": "Refueled" if self._refuel else "Normal",
                    "fuel_percent_alert": neviweb_to_ha_level(self._fuel_percent_alert),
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
                "activation": "Active" if self._active else "Inactive",
                "device_type": self._device_type,
                "family": self._family,
                "id": self._id,
            }
        )
        return data

    async def async_set_tank_type(self, value):
        """Set tank type for LM4110-ZB sensor."""
        await self._client.async_set_tank_type(value["id"], value["type"])
        self._tank_type = value["type"]

    async def async_set_gauge_type(self, value):
        """Set gauge type for LM4110-ZB sensor."""
        await self._client.async_set_gauge_type(value["id"], value["gauge"])
        self._gauge_type = value["gauge"]

    async def async_set_low_fuel_alert(self, value):
        """Set low fuel alert limit LM4110-ZB sensor."""
        low = neviweb_to_ha_level(value["low"])
        await self._client.async_set_low_fuel_alert(value["id"], low)
        self._fuel_percent_alert = value["low"]

    async def async_set_refuel_alert(self, value):
        """Set refuel alert for LM4110-ZB sensor True/False."""
        await self._client.async_set_refuel_alert(value["id"], value["refuel"])
        self._refuel = value["refuel"]

    async def async_set_tank_height(self, value):
        """Set tank height in inches for LM4110-ZB sensor."""
        await self._client.async_set_tank_height(value["id"], value["height"])
        self._tank_height = value["height"]

    async def async_set_fuel_alert(self, value):
        """Set low fuel alert LM4110-ZB sensor."""
        await self._client.async_set_fuel_alert(value["id"], value["fuel"])
        self._fuel_alert = value["fuel"]


class Neviweb130GatewaySensor(Neviweb130BaseSensor, SensorEntity):
    """Implementation of a Neviweb gateway sensor, GT130."""

    def __init__(self, data, device_info, name, device_type, sku, firmware, location, family, coordinator, entry):
        super().__init__(
            data=data,
            device_info=device_info,
            name=name,
            device_type=device_type,
            sku=sku,
            firmware=firmware,
            family=family,
            coordinator=coordinator,
            entry=entry,
        )

        self._location: str = str(location)
        self._gateway_status: str = "online"
        self._occupancy_mode: str = "home"

    @override
    async def async_update(self) -> None:
        """Update device."""
        if self._active:
            start = time.time()
            device_status = await self._client.async_get_device_status(self._id)
            neviweb_status = await self._client.async_get_neviweb_status(self._location)
            end = time.time()
            elapsed = round(end - start, 3)
            _LOGGER.debug("Updating %s (%s sec): %s", self._name, elapsed, device_status)
            if not device_status:
                _LOGGER.warning("No status received for gateway %s", self._name)
            elif "error" in device_status:
                await self.async_log_error(device_status["error"]["code"])
            elif "errorCode" in device_status:
                _LOGGER.warning(
                    "Error in reading device status for %s: (%s)",
                    self._name,
                    device_status,
                )
            elif ATTR_STATUS not in device_status:
                _LOGGER.warning("Gateway status missing for %s: (%s)", self._name, device_status)
            else:
                self._gateway_status = device_status[ATTR_STATUS]

            # Neviweb can return an error dict instead of the status
            occupancy = neviweb_status.get(ATTR_OCCUPANCY)
            if isinstance(occupancy, str):
                self._occupancy_mode = occupancy

    @property
    def gateway_status(self) -> str | None:
        """Return current gateway status: 'online' or 'offline'."""
        return self._gateway_status if self._gateway_status is not None else None

    @property
    @override
    def native_value(self) -> str | None:
        """Return the state of the gateway."""
        return self._gateway_status

    @property
    def icon(self) -> str:
        if self._gateway_status == "online":
            return "mdi:lan-connect"
        return "mdi:lan-disconnect"

    @property
    def occupancy_mode(self):
        """Return the status of Neviweb, Home or Away."""
        return self._occupancy_mode

    @property
    def location(self):
        """Return Neviweb location ID."""
        return self._location

    @property
    @override
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the state attributes."""
        data = {}
        data.update(
            {
                "gateway_status": self._gateway_status,
                "neviweb_occupancy_mode": self._occupancy_mode,
                "sku": self._sku,
                "device_model": self._device_model,
                "device_model_cfg": self._device_model_cfg,
                "firmware": self._firmware,
                "activation": "Active" if self._active else "Inactive",
                "device_type": self._device_type,
                "neviweb_location": self._location,
                "family": self._family,
                "id": self._id,
            }
        )
        return data

    async def async_set_neviweb_status(self, value):
        """Set Neviweb global mode away or home"""
        await self._client.async_post_neviweb_status(self._location, value["mode"])
        self._occupancy_mode = value["mode"]


class Neviweb130DailyRequestSensor(SensorEntity):
    """Daily Neviweb130 request counter sensor."""

    _attr_has_entity_name = True
    _attr_name = "Neviweb130 Daily Requests"
    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "requests"

    def __init__(self, hass, counter, entry: ConfigEntry):
        self.hass = hass
        self._counter = counter
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_daily_requests"
        self._notified = False

    @property
    def native_value(self):
        """Return the current request count."""
        return self._counter.get_count()

    @property
    def extra_state_attributes(self):
        """Expose date and limit."""
        data = self._counter.data
        limit = self.hass.data[DOMAIN][self._entry.entry_id]["request_limit"]
        return {
            "date": data.get("date"),
            "Neviweb_limit": 30000,
            "safety_limit": limit,
        }

    async def async_update(self):
        """Send notification if we reach the limit."""
        count = self._counter.get_count()
        limit = self.hass.data[DOMAIN][self._entry.entry_id]["request_limit"]

        # Notify when above threshold
        if count > limit and not self._notified:
            self._notified = True
            msg = await translate_error(self.hass, "request_count", count=count, limit=limit)
            await async_notify_once_or_update(
                self.hass,
                msg,
                title=f"Neviweb130 integration {VERSION}",
                notification_id="neviweb130_requests_limit",
            )

        # Reset notification flag if day changed
        today = datetime.date.today().isoformat()
        if self._counter.data.get("date") != today:
            self._notified = False


class Neviweb130DeviceAttributeSensor(CoordinatorEntity[Neviweb130Coordinator], SensorEntity):
    """Representation of a specific Neviweb130 device attribute sensor."""

    _attr_has_entity_name = True
    _attr_should_poll = True

    def __init__(
        self,
        client: Neviweb130Client,
        device: dict,
        device_name: str,
        attribute: str,
        device_id: str,
        attr_info: DeviceInfo,
        coordinator: Neviweb130Coordinator,
        entity_description: Neviweb130SensorEntityDescription,
        entry: ConfigEntry,
    ):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.coordinator = coordinator
        self.entity_description = entity_description
        self._client = client
        self._device = device
        self._id = str(device.get("id"))
        self._device_name = device_name
        self._attribute = entity_description.key
        self._device_id = device_id
        self._attr_unique_id = f"{entry.entry_id}_{self._device_id}_{entity_description.key}"
        self._attr_device_info = attr_info
        self._attr_friendly_name = f"{self._device.get('friendly_name')} {attribute.replace('_', ' ').capitalize()}"
        self._attr_icon = entity_description.icon
        self._attr_translation_key = entity_description.translation_key
        self._attr_device_class = entity_description.device_class
        self._attr_state_class = entity_description.state_class
        self._attr_entity_category = entity_description.entity_category

    @property
    def unique_id(self):
        """Return a unique ID."""
        return self._attr_unique_id

    @property
    def device_id(self):
        """Return device_id."""
        return self._device_id

    @property
    def icon(self):
        if self.entity_description.key == "weather_icon":
            return "mdi:weather-partly-snowy-rainy"
        return self.entity_description.icon

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return dynamic volume unit (L or m³) for valve water sensors."""
        if self.entity_description.key in WATER_STAT_SENSORS:
            dev_obj = next(
                (d for d in self.coordinator._devices if str(getattr(d, "id", "")) == self._device_id),
                None,
            )
            if dev_obj and getattr(dev_obj, "_flow_unit", "cubic_meter") == "liter":
                return UnitOfVolume.LITERS
            return UnitOfVolume.CUBIC_METERS
        return super().native_unit_of_measurement

    @property
    def entity_picture(self):
        key = self.entity_description.key

        if key == "weather_icon":
            try:
                code = str(int(self.native_value))
            except (ValueError, TypeError):
                return None

            icon_name = WEATHER_ICON_MAP.get(code)
            if icon_name:
                path = f"{ICON_URL}/weather/{icon_name}.png"
                if file_exists(self.hass, path):
                    return path

        if key == "battery_level":
            device_obj = self.coordinator.data.get(self._id)
            icon_path = device_obj.get("battery_icon") if device_obj else None

            if icon_path and file_exists(self.hass, icon_path):
                return icon_path

        return None

    @property
    @override
    def native_value(self):
        """Return the state of the attribute sensor."""
        device_obj = self.coordinator.data.get(self._id)
        if device_obj and self._attribute in device_obj:
            value = device_obj[self._attribute]
            return value
        else:
            _LOGGER.debug(
                "AttributeSensor: %s attribute %s not found for device: %s.",
                self._attr_unique_id,
                self._attribute,
                self._id,
            )
            return None

    @property
    def extra_state_attributes(self) -> dict:
        """Return the state attributes of the sensor."""
        return {"device_id": self._attr_unique_id}


class Neviweb130UsageSensor(Neviweb130DeviceAttributeSensor):
    """Electricity or water used in the latest hour, today, this month, this year or in total."""

    @property
    @override
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit of native_value. The user can choose another one for display."""
        return self.entity_description.native_unit_of_measurement

    @property
    @override
    def native_value(self) -> int | float | None:
        """Return the usage in Wh or L, or None if it is unknown."""
        value = self.hass.data[DOMAIN]["stats_store"].get_device(self._id).get(self._attribute)
        if value is not None and self.device_class == SensorDeviceClass.WATER:
            return value / 1000  # mL to L
        return value
