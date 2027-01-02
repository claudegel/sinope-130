"""Constants for neviweb130 component."""

import json
import pathlib

# Base component constants, some loaded directly from the manifest
_LOADER_PATH = pathlib.Path(__loader__.path)  # type: ignore[name-defined]
_MANIFEST_PATH = _LOADER_PATH.parent / "manifest.json"
with pathlib.Path.open(_MANIFEST_PATH, encoding="Latin1") as json_file:
    data = json.load(json_file)
NAME = f"{data['name']}"
DOMAIN = f"{data['domain']}"
VERSION = f"{data['version']}"
ISSUE_URL = f"{data['issue_tracker']}"
REQUIRE = "2026.11.0"
DOC_URL = f"{data['documentation']}"

STARTUP_MESSAGE = f"""
-------------------------------------------------------------------
{NAME} ({DOMAIN})
Version: {VERSION}

Exigence : Home Assistant {REQUIRE} ou supérieur
Requirement: Home Assistant {REQUIRE} or later

Ceci est une intégration personnalisée!
This is a custom integration!

Pour signaler un problème :
To report an issue:
{ISSUE_URL}

Documentation:

{DOC_URL}

When installed from Marketplace, updates are handled by Marketplace only.
To use the built-in updater instead, set update_method: neviweb130 in configuration.yaml.

Si installé via Marketplace, les mises à jour sont gérées par Marketplace seulement.
Pour utiliser plutôt le système de mise à jour intégré, ajoutez update_method: neviweb130 dans configuration.yaml.
-------------------------------------------------------------------
"""

CONF_ACCOUNTS = "accounts"
CONF_CLOUD = "cloud"
CONF_HOMEKIT_MODE = "homekit_mode"
CONF_IGNORE_MIWI = "ignore_miwi"
CONF_LOCATION = "location"
CONF_LOCATION2 = "location2"
CONF_LOCATION3 = "location3"
CONF_NETWORK = "network"
CONF_NETWORK2 = "network2"
CONF_NETWORK3 = "network3"
CONF_NOTIFY = "notify"
CONF_PREFIX = "prefix"
CONF_SAFE_MODE = "safe_mode"
CONF_STAT_INTERVAL = "stat_interval"
CONF_UPDATE_METHOD = "update_method"

UPDATE_METHOD_MARKETPLACE = "marketplace"
UPDATE_METHOD_NEVIWEB130 = "neviweb130"
# install_defaults.json is only in the release zip
try:
    with (_LOADER_PATH.parent / "install_defaults.json").open(encoding="utf-8") as json_file:
        DEFAULT_UPDATE_METHOD = str(json.load(json_file)["update_method"])
except (OSError, ValueError, KeyError, TypeError):
    DEFAULT_UPDATE_METHOD = UPDATE_METHOD_MARKETPLACE

# Neviweb clouds: value of the cloud option (also sent as login interface) -> API host
CLOUD_HOSTS = {
    "neviweb": "https://neviweb.com",
    "schluter": "https://schluterditraheat.com",
}

ATTR_ACCESSORY_TYPE = "accessoryType"
ATTR_ACTIVE = "active"
ATTR_AIR_ACTIVATION_TEMP = "airCurtainActivationTemperature"
ATTR_AIR_CONFIG = "airCurtainConfig"
ATTR_AIR_EX_MIN_TIME_ON = "airExchangerMinTimeOn"
ATTR_AIR_MAX_POWER_TEMP = "airCurtainMaxPowerTemperature"
ATTR_ALERT = "alert"
ATTR_ANGLE = "angle"
ATTR_AUX_CYCLE_LENGTH = "auxCycleLength"
ATTR_AUX_HEAT_MIN_TIME_OFF = "auxHeatMinTimeOff"
ATTR_AUX_HEAT_MIN_TIME_ON = "auxHeatMinTimeOn"
ATTR_AUX_HEAT_SOURCE_TYPE = "auxHeatSourceType"
ATTR_AUX_HEAT_START_DELAY = "auxHeatStartDelay"
ATTR_AUX_INTERSTAGE_DELAY = "auxInterstageDelay"
ATTR_AUX_INTERSTAGE_MIN_DELAY = "auxInterstageMinDelay"
ATTR_AUX_OPTIM = "auxOptim"
ATTR_AVAIL_MODE = "availableMode"
ATTR_AWAY_ACTION = "awayAction"
ATTR_BACKLIGHT = "backlightAdaptive"
ATTR_BACKLIGHT_AUTO_DIM = "backlightAutoDim"
ATTR_BACK_LIGHT = "backlight"
ATTR_BALANCE_PT = "balancePoint"
ATTR_BALANCE_PT_TEMP_HIGH = "balancePointTempHigh"
ATTR_BALANCE_PT_TEMP_LOW = "balancePointTempLow"
ATTR_BATTERY_STATUS = "batteryStatus"
ATTR_BATTERY_TYPE = "batteryType"
ATTR_BATTERY_VOLTAGE = "batteryVoltage"
ATTR_BATT_ACTION_LOW = "batteryActionLow"
ATTR_BATT_ALERT = "alertLowBatt"
ATTR_BATT_INFO = "displayBatteryInfo"
ATTR_BATT_PERCENT_NORMAL = "batteryPercentNormalized"
ATTR_BATT_STATUS_NORMAL = "batteryStatusNormalized"
ATTR_BLUE = "blue"
ATTR_CLOSE_VALVE = "closeValve"
ATTR_COLD_LOAD_PICKUP = "coldLoadPickup"
ATTR_COLD_LOAD_PICKUP_REMAIN_TIME = "coldLoadPickupRemainingTime"
ATTR_COLD_LOAD_PICKUP_STATUS = "coldLoadPickupStatus"
ATTR_COLD_LOAD_PICKUP_TEMP = "coldLoadPickupTemperature"
ATTR_CONF_CLOSURE = "cfgValveClosure"
ATTR_CONTROLLED_DEVICE = "controlledDevice"
ATTR_COOL_CYCLE_LENGTH = "coolCycleLength"
ATTR_COOL_INTERSTAGE_DELAY = "coolInterstageDelay"
ATTR_COOL_INTERSTAGE_MIN_DELAY = "coolInterstageMinDelay"
ATTR_COOL_LOCK_TEMP = "coolLockoutTemperature"
ATTR_COOL_MIN_TIME_OFF = "coolMinTimeOff"
ATTR_COOL_MIN_TIME_ON = "coolMinTimeOn"
ATTR_COOL_PURGE_TIME = "coolPurgeTime"
ATTR_COOL_SETPOINT = "coolSetpoint"
ATTR_COOL_SETPOINT_AWAY = "coolSetpointAway"
ATTR_COOL_SETPOINT_MAX = "coolSetpointMax"
ATTR_COOL_SETPOINT_MIN = "coolSetpointMin"
ATTR_CYCLE_LENGTH = "cycleLength"
ATTR_CYCLE_OUTPUT2 = "cycleLengthOutput2"  # status on/off, value (second)
ATTR_DELAY = "delay"
ATTR_DISPLAY2 = "config2ndDisplay"
ATTR_DISPLAY_CAP = "displayCapability"
ATTR_DISPLAY_CONF = "displayConfig"
ATTR_DRACCESORYCONF = "drAccessoryConfig"
ATTR_DRACTIVE = "drActive"
ATTR_DRAIR_CURT_CONF = "drAirCurtainConfig"
ATTR_DRAUXCONF = "drAuxConfig"
ATTR_DRFANCONF = "drFanSpeedConfig"
ATTR_DRSETPOINT = "drSetpoint"
ATTR_DRSTATUS = "drStatus"
ATTR_DR_AUX_CONF = "drAuxConfig"
ATTR_DR_FAN_SPEED_CONF = "drFanSpeedConfig"
ATTR_DR_PROTEC_STATUS = "drProtectionLegStatus"
ATTR_DR_WATER_TEMP_TIME = "drConfigWaterTempTime"
ATTR_DUAL_STATUS = "dualEnergyStatus"
ATTR_EARLY_START = "earlyStartCfg"
ATTR_ERROR_CODE_SET1 = "errorCodeSet1"
ATTR_EXT_TEMP = "externalTemperature"
ATTR_FAN_CAP = "fanCapabilities"
ATTR_FAN_FILTER_REMAIN = "fanFilterReminderPeriod"
ATTR_FAN_SPEED = "fanSpeed"
ATTR_FAN_SPEED_OPTIM = "fanSpeedOptim"
ATTR_FAN_SWING_CAP = "fanSwingCapabilities"
ATTR_FAN_SWING_CAP_HORIZ = "fanSwingCapabilityHorizontal"
ATTR_FAN_SWING_CAP_VERT = "fanSwingCapabilityVertical"
ATTR_FAN_SWING_HORIZ = "fanSwingHorizontal"
ATTR_FAN_SWING_VERT = "fanSwingVertical"
ATTR_FLOOR_AIR_LIMIT = "floorMaxAirTemperature"
ATTR_FLOOR_AUX = "auxHeatConfig"
ATTR_FLOOR_MAX = "floorLimitHigh"
ATTR_FLOOR_MIN = "floorLimitLow"
ATTR_FLOOR_MODE = "airFloorMode"
ATTR_FLOOR_OUTPUT1 = "loadWattOutput1"  # status on/off, value=xx
ATTR_FLOOR_OUTPUT2 = "loadWattOutput2"  # status on/off, value=xx
ATTR_FLOOR_SENSOR = "floorSensorType"
ATTR_FLOW_ALARM1 = "flowMeterAlarm1Config"
ATTR_FLOW_ALARM1_LENGTH = "alarm1Length"
ATTR_FLOW_ALARM1_OPTION = "alarm1Options"
ATTR_FLOW_ALARM1_PERIOD = "alarm1Period"
ATTR_FLOW_ALARM2 = "flowMeterAlarm2Config"
ATTR_FLOW_ALARM_TIMER = "flowMeterAlarmDisableTimer"
ATTR_FLOW_ENABLED = "flowMeterEnabled"
ATTR_FLOW_METER_CONFIG = "flowMeterMeasurementConfig"
ATTR_FLOW_MODEL_CONFIG = "flowModel"
ATTR_FLOW_THRESHOLD = "alarm1FlowThreshold"
ATTR_FUEL_ALERT = "alertLowFuel"
ATTR_FUEL_PERCENT_ALERT = "alertLowFuelPercent"
ATTR_GAUGE_TYPE = "gaugeType"
ATTR_GFCI_ALERT = "alertGfci"
ATTR_GFCI_STATUS = "gfciStatus"
ATTR_GREEN = "green"
ATTR_HC_DEV = "hcDevice"
ATTR_HC_LOCK_STATUS = "heatCoolLockoutStatus"
ATTR_HEATCOOL_SETPOINT_MIN_DELTA = "heatCoolSetpointMinDelta"
ATTR_HEAT_COOL = "heatCoolMode"
ATTR_HEAT_INSTALLATION_TYPE = "heatInstallationType"
ATTR_HEAT_INTERSTAGE_DELAY = "heatInterstageDelay"
ATTR_HEAT_INTERSTAGE_MIN_DELAY = "heatInterstageMinDelay"
ATTR_HEAT_LOCKOUT_TEMP = "heatLockoutTemp"
ATTR_HEAT_LOCK_TEMP = "heatLockoutTemperature"
ATTR_HEAT_MIN_TIME_OFF = "heatMinTimeOff"
ATTR_HEAT_MIN_TIME_ON = "heatMinTimeOn"
ATTR_HEAT_OUTPUT_POLARITY = "heatOutputPolarity"
ATTR_HEAT_PURGE_TIME = "heatPurgeTime"
ATTR_HEAT_SOURCE_TYPE = "heatSourceType"
ATTR_HUMIDIFIER_TYPE = "humidifierType"
ATTR_HUMIDITY = "humidity"
ATTR_HUMIDITY_DISPLAY = "humidityDisplay"
ATTR_HUMIDITY_SETPOINT = "humiditySetpoint"
ATTR_HUMIDITY_SETPOINT_MODE = "humiditySetpointMode"
ATTR_HUMIDITY_SETPOINT_OFF = "humiditySetpoint.off"
ATTR_HUMIDITY_SETPOINT_OFFSET = "humiditySetpointOffset"
ATTR_HVAC_INPUT_1_FUNCTION = "hvacInput1Function"
ATTR_INPUT2_STATUS = "input2Status"
ATTR_INPUT_1_OFF_DELAY = "inputOffDebounceDelay"
ATTR_INPUT_1_ON_DELAY = "inputOnDebounceDelay"
ATTR_INPUT_2_OFF_DELAY = "inputOffDebounceDelay2"
ATTR_INPUT_2_ON_DELAY = "inputOnDebounceDelay2"
ATTR_INPUT_NUMBER = "input_number"
ATTR_INPUT_STATUS = "inputStatus"
ATTR_INTENSITY = "intensity"
ATTR_INTENSITY_MIN = "intensityMin"
ATTR_INTERLOCK_HC_MODE = "interlockMasterHeatCoolMode"
ATTR_INTERLOCK_ID = "interlockUniqueId"
ATTR_INTERLOCK_PARTNER = "interlockPartnerActive"
ATTR_KEYPAD = "lockKeypad"
ATTR_KEY_DOUBLE_UP = "configKeyDoubleUp"
ATTR_LANGUAGE = "language"
ATTR_LEAK_ALERT = "alertWaterLeak"
ATTR_LEAK_CLOSURE_CONFIG = "waterLeakClosureConfig"
ATTR_LED_OFF_COLOR = "statusLedOffColor"
ATTR_LED_OFF_INTENSITY = "statusLedOffIntensity"
ATTR_LED_ON_COLOR = "statusLedOnColor"
ATTR_LED_ON_INTENSITY = "statusLedOnIntensity"
ATTR_LEG_PROTEC_STATUS = "legProtectionStatus"
ATTR_LIGHT_WATTAGE = "loadWattOutput1"  # status on/off, value=xx
ATTR_LOW_TEMP_STATUS = "alertLowTempStatus"
ATTR_MIN_WATER_TEMP = "minWaterTankTemperature"
ATTR_MODE = "mode"
ATTR_MODEL = "model"
ATTR_MOTOR_POS = "motorPosition"
ATTR_MOTOR_TARGET = "motorTargetPosition"
ATTR_NAME_1 = "input1name"
ATTR_NAME_2 = "input2name"
ATTR_OCCUPANCY = "occupancyMode"
ATTR_OCCUPANCY_SENSOR_DELAY = "occupancySensorUnoccupiedDelay"
ATTR_ONOFF = "onOff"
ATTR_ONOFF2 = "onOff2"
ATTR_ONOFF_NUM = "onOff_num"
ATTR_OPTOUT = "optOut"
ATTR_OUTPUT1 = "loadWattOutput1"
ATTR_OUTPUT_CONNECT_STATE = "bulkOutputConnectedState"
ATTR_OUTPUT_NAME_1 = "output1name"
ATTR_OUTPUT_NAME_2 = "output2name"
ATTR_OUTPUT_PERCENT_DISPLAY = "outputPercentDisplay"
ATTR_PHASE_CONTROL = "phaseControl"
ATTR_POLARITY = "polarity"
ATTR_POWER_MODE = "powerMode"
ATTR_POWER_SUPPLY = "backupPowerSupply"
ATTR_PUMP_PROTEC = "pumpProtection"  # status on/off, duration, frequency
ATTR_PUMP_PROTEC_DURATION = "pumpProtectDuration"  # status on/off, value
ATTR_PUMP_PROTEC_PERIOD = "pumpProtectPeriod"  # status on/off, value
ATTR_PWM_FLOOR_SENSOR_OFFSET = "floorSensorOffset"
ATTR_PWM_FLOOR_SETPOINT = "floorSetpointPwm"
ATTR_PWM_FLOOR_SETPOINT_MAX = "floorSetpointPwmMax"
ATTR_PWM_FLOOR_SETPOINT_MIN = "floorSetpointPwmMin"
ATTR_PWM_SETPOINT_TIMEOUT = "floorSetpointPwmTimeout"
ATTR_RED = "red"
ATTR_REFUEL = "alertRefuel"
ATTR_REL_HUMIDITY = "relativeHumidity"
ATTR_REVERSING_VALVE_POLARITY = "reversingValvePolarity"
ATTR_ROOM_SETPOINT = "roomSetpoint"
ATTR_ROOM_SETPOINT_AWAY = "roomSetpointAway"
ATTR_ROOM_SETPOINT_MAX = "roomSetpointMax"
ATTR_ROOM_SETPOINT_MIN = "roomSetpointMin"
ATTR_ROOM_TEMPERATURE = "roomTemperature"
ATTR_ROOM_TEMP_ALARM = "roomTemperatureAlarmStatus"
ATTR_ROOM_TEMP_DISPLAY = "roomTemperatureDisplay"
ATTR_RSSI = "rssi"
ATTR_SAMPLING = "samplingTime"
ATTR_SCHEDULED_PEAK_DELAY = "scheduledPeakNoticeDelay"
ATTR_SCHEDULED_PEAK_STATUS = "scheduledPeakStatus"
ATTR_SENSOR_TYPE = "sensorType"
ATTR_SETPOINT = "setpoint"
ATTR_SETPOINT_MODE = "setpointMode"
ATTR_SIGNATURE = "signature"
ATTR_SOUND_CAP = "soundCapability"
ATTR_SOUND_CONF = "soundConfig"
ATTR_STATE = "state"
ATTR_STATUS = "status"
ATTR_STM8_ERROR = "stm8Error"
ATTR_SYSTEM_MODE = "systemMode"
ATTR_SYSTEM_MODE_AVAIL = "systemModeAvailability"
ATTR_TANK_HEIGHT = "tankHeight"
ATTR_TANK_PERCENT = "tankPercent"
ATTR_TANK_SIZE = "tankSize"
ATTR_TANK_TYPE = "tankType"
ATTR_TEMP = "temperatureFormat"
ATTR_TEMPERATURE = "temperature"
ATTR_TEMP_ACTION_LOW = "temperatureActionLow"
ATTR_TEMP_ALARM = "temperatureAlarmStatus"
ATTR_TEMP_ALERT = "alertLowTemp"
ATTR_TEMP_OFFSET_HEAT = "temperatureOffsetHeat"
ATTR_TIME = "time"
ATTR_TIMER = "powerTimer"
ATTR_TIMER2 = "powerTimer2"
ATTR_TIME_FORMAT = "timeFormat"
ATTR_TRIGGER_ALARM = "triggerAlarm"
ATTR_TYPE = "type"
ATTR_VALUE = "value"
ATTR_VALVE_CLOSURE = "valveClosureSource"  # source
ATTR_VALVE_INFO = "valveInfo"
ATTR_WATER_LEAK_ALARM_STATUS = "waterleakDetectionAlarmStatus"
ATTR_WATER_LEAK_DISCONNECTED_STATUS = "waterleakDisconnectedAlarmStatus"
ATTR_WATER_LEAK_STATUS = "waterLeakStatus"
ATTR_WATER_TANK_ON = "waterTankTimeOn"
ATTR_WATER_TEMPERATURE = "waterTemperature"
ATTR_WATER_TEMP_MIN = "drConfigWaterTempMin"
ATTR_WATER_TEMP_PROTECT = "waterTempProtectionType"
ATTR_WATER_TEMP_TIME = "waterTempTime"
ATTR_WATTAGE = "loadConnected"
ATTR_WATTAGE_INSTANT = "wattageInstant"
ATTR_WATTAGE_OVERRIDE = "wattageOverride"
ATTR_WATT_TIME_ON = "drWTTimeOn"
ATTR_WIFI = "wifiRssi"
ATTR_WIFI_KEYPAD = "keyboardLock"
ATTR_WIFI_WATTAGE = "loadWatt"
ATTR_WIFI_WATT_NOW = "loadWattNow"

MODE_AUTO = "auto"
MODE_AUTO_BYPASS = "autoBypass"
MODE_AWAY = "away"
MODE_EM_HEAT = "emergencyHeat"
# Schluter DITRA-HEAT-E-RS1 setpointMode shown as "Frost safe" in the Schluter app
MODE_FROST_PROTEC = "frostProtection"
MODE_HOME = "home"
MODE_MANUAL = "manual"
MODE_OFF = "off"

STATE_KEYPAD_STATUS = "unlocked"
STATE_VALVE_STATUS = "opened"
STATE_WATER_LEAK = "water"

SERVICE_SET_ACCESSORY_TYPE = "set_accessory_type"
SERVICE_SET_ACTIVATION = "set_activation"
SERVICE_SET_AIR_FLOOR_MODE = "set_air_floor_mode"
SERVICE_SET_AUXILIARY_LOAD = "set_auxiliary_load"
SERVICE_SET_AUX_CYCLE_OUTPUT = "set_aux_cycle_output"
SERVICE_SET_AUX_HEATING_SOURCE = "set_aux_heating_source"
SERVICE_SET_AUX_HEAT_START_DELAY = "set_aux_heat_start_delay"
SERVICE_SET_BACKLIGHT = "set_backlight"
SERVICE_SET_BATTERY_ALERT = "set_battery_alert"
SERVICE_SET_BATTERY_TYPE = "set_battery_type"
SERVICE_SET_CLIMATE_KEYPAD_LOCK = "set_climate_keypad_lock"
SERVICE_SET_CLIMATE_NEVIWEB_STATUS = "set_climate_neviweb_status"
SERVICE_SET_CONTROLLED_DEVICE = "set_controlled_device"
SERVICE_SET_CONTROL_ONOFF = "set_control_onoff"
SERVICE_SET_COOL_DISSIPATION_TIME = "set_cool_dissipation_time"
SERVICE_SET_COOL_INTERSTAGE_DELAY = "set_cool_interstage_delay"
SERVICE_SET_COOL_LOCKOUT_TEMPERATURE = "set_cool_lockout_temperature"
SERVICE_SET_COOL_SETPOINT_AWAY = "set_cool_setpoint_away"
SERVICE_SET_COOL_SETPOINT_MAX = "set_cool_setpoint_max"
SERVICE_SET_COOL_SETPOINT_MIN = "set_cool_setpoint_min"
SERVICE_SET_CYCLE_OUTPUT = "set_cycle_output"
SERVICE_SET_DISPLAY_CONFIG = "set_display_config"
SERVICE_SET_EARLY_START = "set_early_start"
SERVICE_SET_EM_HEAT = "set_em_heat"
SERVICE_SET_FAN_FILTER_REMINDER = "set_fan_filter_reminder"
SERVICE_SET_FAN_SPEED = "set_fan_speed"
SERVICE_SET_FLOOR_AIR_LIMIT = "set_floor_air_limit"
SERVICE_SET_FLOOR_LIMIT_HIGH = "set_floor_limit_high"
SERVICE_SET_FLOOR_LIMIT_LOW = "set_floor_limit_low"
SERVICE_SET_FLOOR_OFFSET = "set_floor_offset"
SERVICE_SET_FLOOR_SETPOINT = "set_floor_setpoint"
SERVICE_SET_FLOOR_SETPOINT_MAX = "set_floor_setpoint_max"
SERVICE_SET_FLOOR_SETPOINT_MIN = "set_floor_setpoint_min"
SERVICE_SET_FLOOR_TIMEOUT = "set_floor_timeout"
SERVICE_SET_FLOW_ALARM_DISABLE_TIMER = "set_flow_alarm_disable_timer"
SERVICE_SET_FLOW_METER_DELAY = "set_flow_meter_delay"
SERVICE_SET_FLOW_METER_MODEL = "set_flow_meter_model"
SERVICE_SET_FLOW_METER_OPTIONS = "set_flow_meter_options"
SERVICE_SET_FUEL_ALERT = "set_fuel_alert"
SERVICE_SET_GAUGE_TYPE = "set_gauge_type"
SERVICE_SET_HC_SECOND_DISPLAY = "set_hc_second_display"
SERVICE_SET_HEATCOOL_SETPOINT_DELTA = "set_heatcool_setpoint_delta"
SERVICE_SET_HEAT_DISSIPATION_TIME = "set_heat_dissipation_time"
SERVICE_SET_HEAT_INSTALLATION_TYPE = "set_heat_installation_type"
SERVICE_SET_HEAT_INTERSTAGE_DELAY = "set_heat_interstage_delay"
SERVICE_SET_HEAT_LOCKOUT_TEMPERATURE = "set_heat_lockout_temperature"
SERVICE_SET_HEAT_PUMP_OPERATION_LIMIT = "set_heat_pump_operation_limit"
SERVICE_SET_HUMIDITY_SETPOINT_MODE = "set_humidity_mode"
SERVICE_SET_HVAC_DR_OPTIONS = "set_hvac_dr_options"
SERVICE_SET_HVAC_DR_SETPOINT = "set_hvac_dr_setpoint"
SERVICE_SET_INPUT_OUTPUT_NAMES = "set_input_output_names"
SERVICE_SET_KEY_DOUBLE_UP = "set_key_double_up"
SERVICE_SET_LANGUAGE = "set_language"
SERVICE_SET_LED_INDICATOR = "set_led_indicator"
SERVICE_SET_LED_OFF_INTENSITY = "set_led_off_intensity"
SERVICE_SET_LED_ON_INTENSITY = "set_led_on_intensity"
SERVICE_SET_LIGHT_KEYPAD_LOCK = "set_light_keypad_lock"
SERVICE_SET_LIGHT_MIN_INTENSITY = "set_light_min_intensity"
SERVICE_SET_LIGHT_TIMER = "set_light_timer"
SERVICE_SET_LOAD_DR_OPTIONS = "set_load_dr_options"
SERVICE_SET_LOW_FUEL_ALERT = "set_low_fuel_alert"
SERVICE_SET_LOW_TEMP_PROTECTION = "set_low_temp_protection"
SERVICE_SET_MIN_TIME_OFF = "set_min_time_off"
SERVICE_SET_MIN_TIME_ON = "set_min_time_on"
SERVICE_SET_NEVIWEB_STATUS = "set_neviweb_status"
SERVICE_SET_ON_OFF_INPUT_DELAY = "set_on_off_input_delay"
SERVICE_SET_PHASE_CONTROL = "set_phase_control"
SERVICE_SET_POWER_SUPPLY = "set_power_supply"
SERVICE_SET_PUMP_PROTECTION = "set_pump_protection"
SERVICE_SET_REFUEL_ALERT = "set_refuel_alert"
SERVICE_SET_REMAINING_TIME = "set_remaining_time"
SERVICE_SET_REVERSING_VALVE_POLARITY = "set_reversing_valve_polarity"
SERVICE_SET_ROOM_SETPOINT_AWAY = "set_room_setpoint_away"
SERVICE_SET_SCHEDULE_MODE = "set_schedule_mode"
SERVICE_SET_SECOND_DISPLAY = "set_second_display"
SERVICE_SET_SENSOR_ALERT = "set_sensor_alert"
SERVICE_SET_SENSOR_TYPE = "set_sensor_type"
SERVICE_SET_SETPOINT_MAX = "set_setpoint_max"
SERVICE_SET_SETPOINT_MIN = "set_setpoint_min"
SERVICE_SET_SOUND_CONFIG = "set_sound_config"
SERVICE_SET_SWITCH_KEYPAD_LOCK = "set_switch_keypad_lock"
SERVICE_SET_SWITCH_TEMP_ALERT = "set_switch_temp_alert"
SERVICE_SET_SWITCH_TIMER = "set_switch_timer"
SERVICE_SET_SWITCH_TIMER_2 = "set_switch_timer2"
SERVICE_SET_TANK_HEIGHT = "set_tank_height"
SERVICE_SET_TANK_SIZE = "set_tank_size"
SERVICE_SET_TANK_TYPE = "set_tank_type"
SERVICE_SET_TEMPERATURE_FORMAT = "set_temperature_format"
SERVICE_SET_TEMPERATURE_OFFSET = "set_temperature_offset"
SERVICE_SET_TIME_FORMAT = "set_time_format"
SERVICE_SET_VALVE_ALERT = "set_valve_alert"
SERVICE_SET_VALVE_TEMP_ALERT = "set_valve_temp_alert"
SERVICE_SET_WATTAGE = "set_wattage"

# Descriptions of the Neviweb error messages received.
NEVIWEB_ERROR_MESSAGES: dict[str, str] = {
    "ACCDAYREQMAX": ("Maximum daily request reached (30000 requests/day). Reduce polling frequency."),
    "ACCSESSEXC": (
        "Too many open sessions. This commonly occurs after multiple "
        "Home Assistant restarts or when Neviweb is open elsewhere."
    ),
    "ACCRATELIMIT": (
        "Maximum login rate reached. Too many authentication attempts. Wait a few minutes before retrying."
    ),
    "DVCACTNSPTD": ("Device action not supported. This service call is not available for the selected device."),
    "DVCATTRNSPTD": ("Device attribute not supported. The device firmware does not support the requested attribute."),
    "DVCBUSY": ("Device busy. Neviweb is currently performing an update."),
    "DVCCOMMTO": ("Device communication timeout. The device did not respond in time."),
    "DVCNOTSYNC": ("Device not synchronized with Neviweb."),
    "DVCUNVLB": ("Device unavailable. Neviweb cannot communicate with the device."),
    "MAINTENANCE": ("Neviweb is temporarily unavailable for maintenance."),
    "SVCERR": ("Service unavailable."),
    "SVCINVREQ": ("Invalid request sent to Neviweb."),
    "SVCUNAUTH": ("Bad or malformed service request rejected by Neviweb server."),
    "USRBADLOGIN": ("Invalid username or password."),
    "USRSESSEXP": ("User session expired. Reduce scan_interval below 10 minutes."),
    "VALINVLD": ("Invalid value sent to Neviweb."),
    "ReadTimeout": ("The request was sent but no response was received from the device."),
    "TimeoutError": ("Request timeout."),
}

# Thermostats supporting backlightAdaptive="bedroom"
HAVE_BEDROOM_BACKLIGHT: set[int] = {
    300,
    336,
    343,
    348,
    350,
    354,
    738,
    739,
    740,
    742,
    1510,
    1512,
    6727,
    6730,
    6731,
    6734,
}
