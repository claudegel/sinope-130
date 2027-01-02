# Changelog

All modification for this custom_component will be added in this file.

## [v5.0.0b0] - 2026-11-__
### Added
- Almost complete rewrite of neviweb130 to comply with HA config_flow and coordinator
- Add config_flow.py
- Add coordinator.py
- Add session_manager.py
- Add devices.py
- Add binary_sensor.py
- Add button.py
- Add number.py
- Add select.py
- Add attributes entities as sensor, number, button, select, switch and binary_sensor.
- Add complete translation of entities, error messages, notifications etc.
- Add neviweb130 reload without HA restart.
- Add log file download.
- Add energy_records.py: keep the hourly, daily and monthly records of Neviweb in HA long-term statistics.
- Add hourly, daily, monthly, yearly and total usage sensors for energy and water. They replace the former *_kwh,
  *_kwh_count, *_flow and *_flow_count sensors and attributes, and the flow_unit select, which are removed.
- Add energy statistic for TH1133CR, TH1134CR, TH1133WF, TH1134WF, TH1143WF, TH1144WF and TH1145WF.

### Fix
- Update __init__.py, climate.py, light.py, switch.py, valve.py and sensor.py to work with coordinator
- Update the statistics at a random time between HH:10 and HH:15.
- Show Sinopé as manufacturer and the SKU as model of the devices, instead of claudegel and the model number.
- Replace the [%key:...%] references in the translations, which only work for integrations included in HA.

### Doc
- Add V2 documentation for new account setting.
- Add V2 documentation for account options management.
- Add V2 documentation for new options in config_flow.
- Update the energy and flow statistics sections of README.md and readme_fr.md for V2.
## [v4.3.7] - 2026-12-17
### Added

### Fix
- Fix attribute current_temperature drop to 0 at HA startup

### Doc

## [v4.3.6] - 2026-12-13
### Added

### Fix
- Fix HP6000WF property that prevent device loading.

### Doc

## [v4.3.5] - 2026-12-11
### Added
- Add Non-blocking startup: don't gate HA boot on the initial Neviweb devices polling.
- Add energy statistic for TH1133CR and TH1134CR.
- Add `cloud` option (`neviweb` or `schluter`, global or per account) to connect to the Schluter DITRA-HEAT cloud.
- Add support for Schluter DITRA-HEAT-E-RS1 Wi-Fi floor thermostat (model 740).
- Add DITRA-HEAT-E-RS1 attributes floorSetpointPwm, floorSetpointPwmMin, floorSetpointPwmMax, floorSensorOffset,
  floorSetpointPwmTimeout and language (model 740 only).
- Add model 740 to HAVE_BEDROOM_BACKLIGHT; the DITRA-HEAT-E-RS1 supports backlightAutoDim bedroom.
- Add services set_floor_setpoint, set_floor_setpoint_max, set_floor_setpoint_min, set_floor_offset and
  set_floor_timeout for the DITRA-HEAT-E-RS1.
- Add frost_protection preset for the DITRA-HEAT-E-RS1 (setpointMode frostProtection).
- Add eco_onOff (drStatus onOff) to all Wi-Fi floor thermostats.
- Add many error message translations.
- Add stats for TH1133CR, TH1134CR, TH1133WF and TH1134WF.

### Fix
- Fix hvac_action for Wi-Fi device slow to report heating demand.
- Block device that do not respond on initial polling.
- Prevent disabled device from blocking neviweb130 startup.
- Use get method for config2ndDisplay in Wi-Fi floor thermostat update; the DITRA-HEAT-E-RS1 does not report it.
- Fix stats counters to avoid overlap on rebuild.
- Refactor second display logic to include display conversion.
- Set minimum HA version to 2026.11.0 to prevent update for older version that break neviweb130.
- Switch disconnected sensor error for TH6xxxWF to follow NOTIFY parameter.

### Doc
- Add `cloud` option and DITRA-HEAT-E-RS1 to readme.md and readme_fr.md.
- Add DITRA-HEAT-E-RS1 attributes to readme.md and readme_fr.md.
- Add DITRA-HEAT-E-RS1 services and frost_protection preset to readme.md and readme_fr.md.
- Add eco_onOff to the Eco Sinope thermostat attributes in readme.md and readme_fr.md.
- Updated startup message with additional instruction, French and English.
- Update readme.md for Marketplace as replacement of HACS, French and English.
- Improve the statistics sections of the readme.md and readme_fr.md doc (EN/FR).

## [v4.3.4] - 2026-11-13
### Added

### Fix
- Fix Wi-Fi valve flow meter statistics.
- Fix Zigbee valve flow meter statistics.

### Doc

## [v4.3.3] - 2026-11-08
### Added
- Add rssi attribute for G2 thermostats.
- Add auto/manual systemMode for Wi-Fi switch.

### Fix
- Fix typo in const.py for FlowModel -> flowModel.
- Fix typo in service.yaml for FlowModel.
- Improve support for RM3250WF.

### Doc

## [v4.3.2] - 2026-10-12
### Added
- Add fan speed number for HP6000WF-MA.and update fan capabilities

### Fix
- Refactor wattage assignment to handle nested structure for some Wi-Fi devices.
- Update error handling in devices update.
- Fix interlock attributes for HP6000WF-MA.
- Update fan capabilities for HP6000WF-MA.

### Doc
- Add DVCERR error message description in readme.md.

## [v4.3.1] - 2026-09-30
### Added
- Add bedroom option in backlight for TH1145WF.

### Fix
- Fix updater for update description that was not correctly synchronized.
- Fix climate.py for TH6xxxWF update that was broken.
- Fix device_model in TH6xxxWF that was set to string instead of int values.
- Fix many attributes update in case of Neviweb not returning data.
- Refactor data retrieval using get method for climate.py, valve.py, light.py, switch.py and sensor.py.

### Doc

## [v4.3.0] - 2026-09-26
### Added
- Refactor valve control logic to add delayed refresh for Wi-Fi valves.
- Refactor valve status handling with valve info for Wi-Fi valves.
- Refactor fetch_latest_version for improved readability in __init__.py.
- Refactor swing mode checks and simplify HVAC mode logic.
- Added heat level protection delay and updated heat level handling based on temperature gap.
- Introduced a new function to determine heat level from temperature gap.
- Refactor temp_to_heat_level function to use if statements instead of match cases and change return type from str to int.
- Add new parameter for TH6250WF-PRO, humiditySetpoint.off.
- Add support for new TH1315WF floor thermostat without energy metering chip.
- Add support for new TH6251WF-PRO.
- Add SilentAttributeIgnoreError exception class in exceptions.py
- Add bedroom backlight thermostat support for devices that support it.
- Add bedroom mode error message to strings.json, en.json and fr.json.
- Send notification if bedroom option is selected for device that don't support it.
- Update thermostat model information and constants for TH1145WF.

### Fix
- Add AUTO heat-cool mode support for HP6000WF.
- Refactor fetch_release_notes handling in helpers.py.
- Replace duplicate swingRegion3 with swingRegion4 in schema.py.
- Refactor Fetch release info to use a single context manager.
- Allow AUTO hvac_mode for temperature setting for HP6000WF.
- Refactor supported_features method to include HVAC mode checks and adjust feature flags accordingly for HP6000WF.
- Allow AUTO mode in set_temperature action for HP6000WF.
- Allow manual mode in set_hvac_action for TH112xWF thermostats.
- Change valve status from 'open' to 'opened'.
- Fix set_preset_mode that was not updating HA immediately when changed.
- Add HVACMode.AUTO to hvac_action to get heating action when heat_level is > 0 for Wi-Fi thermostats.
- Fix string formatting for error reporting in light.py and sensor.py.
- Updated _delayed_refresh method to include wifi parameter for better handling of Wi-Fi devices.
- Refactor valve control logic to use a single wifi check and update delayed refresh method to handle Wi-Fi devices.
- Add missing parameter raw_code to error message translations in climate.py.
- Added wrapper error handling for get_sensor_error_code() and get_weather() to improve robustness.
- Added error handling for Neviweb status retrieval and do_stat() method in climate.py.
- Refactor HP6000WF-xxx support for heat_cool and presets.
- Refactor error handling and logging in various functions. Replace generic exceptions with specific ones for better clarity and control.
- Refactor error code handling for Neviweb devices to improve readability and maintainability in light.py, sensor.py, switch.py and valve.py.
- Refine exception handling in update.py
- Fix SVCUNAUTH error from Neviweb in service device ID for climate, light, sensor, switch and valve by @SBoudrias.
- Add missing attributes for TH6xxxWF thermostats.
- Add missing method set_cool_setpoint_away for HP6000WF thermostats.

### Doc
- Add support for TH6251WF-PRO thermostat.
- Add support for HP6000WF-HA thermostat.
- Add support for TH1315ZB thermostat.
- Add support for TH1145WF thermostat.

## [v4.2.9] - 2026-07-31
### Added

### Fix
- Fix nested IF statement in __init__.py
- Fix blind exception: `Exception` in __init__.py
- Fix date parsing in statistic to comply with timezone DEFAULT_TIME_ZONE for climate.py, light.py, switch.py and valve.py
- Code cleanup for is_em_heat parameter

### Doc

## [v4.2.8] - 2026-07-20
### Added
- Complete support for new RM3250WF at 40A.

### Fix
- Fix HVACAction when TH6xxxWF device are in cooling mode.
- Fix HVACAction when TH6xxxWF device are in heat-cool mode.
- Refactor hvac_action to improve action determination.
- Refactor target_temperature methods to handle None returns for HEAT_COOL and AUTO modes.
- Refactor HVACAction logic for HP6000WF to handle None temperatures and adjust target temperatures based on HVAC modes.
- Refactor target_temperature, target_temperature_high and low for HP6000WF.
- Replaced datetime usage with homeassistant's dt_util for date parsing and logging.

### Doc
- Update specification for RM3250WF to 40A limit

## [v4.2.7] - 2026-06-26
### Added
- Add support for HP6000ZB-GE-RS485 thermostats.
- Add stat data validation in case of None values received from Neviweb.

### Fix
- Change energy stat data format from integer to float for thermostats.
- Change energy stat data format from integer to float for light.
- Change energy stat data format from integer to float for switch.
- Change energy stat data format from integer to float for valve.
- change updater payload to comply with new HA local folder naming.
- Improve HP6000ZB-XX support.
- Fix set_temperature for HVACMode.COOL for HP6000ZB-XX.
- Fix HP6000ZB to convert HVACMode.FAN_ONLY to "fanOnly" when sending command to Neviweb.
- Translate Neviweb systemMode to Ha HVACMode for HP6000ZB thermostats.

### Doc

## [v4.2.6] - 2026-05-04
### Added
- Add safe_number() method to validate statistic data received from Neviweb.

### Fix
- Add protection for bad stat data received from Neviweb for thermostats.
- Add protection for bad stat data received from Neviweb for light.
- Add protection for bad stat data received from Neviweb for switch.
- Add protection for bad stat data received from Neviweb for valves.
- Reformat statistic data to float.

### Doc

## [v4.2.5] - 2026-04-09
### Added

### Fix
- Removed device_class property from climate entity.

### Doc

## [v4.2.4] - 2026-04-28
### Added
- Add support for HP6000WF-TCL for Runtru/Ameristar heat pump.
- Add support for GT4220WF gateway for mesh valves.
- Add support for TH1145WF thermostat two wires color screen.

### Fix
- Fix self._occupancy_mode when Neviweb do not respond for thermostats.

### Doc
- Add description for HP6000WF-TCL, TH1145WF and GT4220WF in readme.

## [v4.2.3] - 2026-04-06
### Added
- Add safety_limit for daily counter.

### Fix
- Add state_class, device_class and unit_of_measurement for daily request sensor.
- Remove duplicated logging in helper.
- Cleanup in attributes list for TH65xxxWF.

### Doc
- Add information about how HA reload translations files.

## [v4.2.3b0] - 2026-04-01
### Added
- Add safe_get_device_attributes function to retrieve device attributes safely,
  handling unsupported attributes and logging warnings.
- Add blacklisted attributes list to avoid polling them at each update.
- Add more English and French error translations.
- Add new SAFE_MODE parameter.
- Added a new function to return a default message if translation cache is not loaded.

### Fix
- Removed interlock-related attributes and references for firmware version above 4.3.6.
- Removed InterstageDelay attributes for TH6500WF and TH6250WF.
- Removed scheduledPeakStatus attribute for TH6500WF.
- Removed missing attributes when detected.
- Refactor error handling with translated messages.

### Doc
- Add safe_mode parameter to configuration options in readme.md.
- Add safe_mode parameter to configuration options in readme_fr.md.

## [v4.2.2] - 2026-03-23
### Added
- Add translation into hass.data.
- Add new attributes for heat output polarity, humidifier type, scheduled peak delay,
  and scheduled peak status.
- Updated methods to handle new device models and firmware versions.
- Add heatAccumulator to Accessory type list.

### Fix
- Refactor translate_error.
- Refactor TH6xxxWF code.
- Fix formatting in update_stopped message for English.
- Refine update_stopped warning message in French.
- Fix formatting in update_stopped message.
- Removed redundant initialization of heat_min_time_off and heat_min_time_on.
- Updated heat/cool logging to include attributes in debug message.

### Doc

## [v4.2.1] - 2026-03-05
### Added
- Add translation for updater messages.
- Add abort section in translation.

### Fix
- Change path to retrieve error messages in translation.
- Fix logging error message.

### Doc

## [v4.2.0] - 2026-02-28
### Added
- Add english and french translation json files.
- Add localisation for all error message, notification, warning etc.
- Add translation helpers for localisation.
- Add translation for updater.
- Add set_switch_temp_alert service for MC3100ZB device.
- Add support for MC3100ZB, RM3250ZB connected directly to Sedna valve.
- Add support for SW2500ZB, DM25x0ZB connected to Sedna valve.
- Add support for SP26x0ZB connected to Sedna valve.

### Fix
- Fix leak sensor icons display.
- Fix wrong self._name in _LOGGER.
- Add better validation of weather data received from Neviweb.

### Doc
- Add documentation on language available.
- Add set_switch_temp_alert service description.
- Add list of supported Zigbee devices connected directly to Sedna valve.
- Add same to french documentation.

## [v4.1.2] - 2026-02-14
### Added
- Add icon file selection based on pi_heating_demand for thermostats.
- Add icon file selection based on leak_status for leak sensors.
- Add icon file selection based on valve status for valves.
- Add battery icon based on battery voltage for leak sensors and tank monitor.
- Add battery icon based on battery voltage for valves.
- Add leak icon for valve flow meeter.
- Add configuration validation before changing em_heat or preset for emergency heating on TH6xxxWF.
- Add icon type for each climate device in extra_states_attributes.
- Add icon_type for valves with flow meter.
- Put all icon files in config/www/neviweb130 directory.
- Add validation that setpoint cannot be lower then roomSetpointMin.
- Add icon_type values for floor devices.
- Add icon values for hvac mode AUTO.
- Add emergency_heating attribute for thermostats.
- Refactor weather icons to fit HA needs.
- Add entity_picture property for climate, valve, sensor devices.
- Add validator for icon availability. Revert to HA icon if neviweb130 icons are not availables.

### Fix
- Add back support for Heat Pump thermostat models.
- Fix Neviweb130WifiHPThermostat class constructor.
- Fix set_time_format_service for missing Neviweb130HPThermostat in isinstance().
- Review icons color for better looking.
- Fix bad setpoint values received from Neviweb during peak period.

### Doc
- Update documentation for customization of icon for thermostats in lovelace.
- Update documentation for customization of icon for sensors in lovelace.
- Update documentation for customization of icon for valves in lovelace.

## [v4.1.1] - 2026-01-31
### Added
- Add method trun_em_heat_on for TH6xxxWF.
- Add method turn_em_heat_off for TH6xxxWF.

### Fix
- Fix set_preset for PRESET.BOOST for TH6xxxWF that was returning off.

### Doc
- Add documentation for set_em_heat service for TH6xxxWF.

## [v4.1.0] - 2026-01-24
### Added
- Add multi-account support with custom entity prefixes by @llaforest.
- Add instructions too disable Hacs update tracking.

### Fix
- Fix bug report template, French and English
- Fix feature request template, French and English

### Doc
- Add documentation for multi account configuration.
- Add better description and a link to French documentation.
- Add French documentation.

## [v4.0.2] - 2026-01-21
### Added
- Add support for runtime stat for TH6xxxWF devices.
- Add Th6xxxwf runtimes modes for statistic.

### Fix
- Fix blocking calls in update.py
- Improve backup system
- Fix monthly, daily and hourly stat for TH6xxxWF devices.
- Improve logging for TH6xxxWF stat devices
- Fix attributes names for TH6xxxWF runtime data
- Fix shutil.copytree parameters error

### Doc
- Add issues templates for bug report and feature request in French and English.

## [v4.0.1] - 2026-01-17
### Added
- Add Neviweb requests counter, sensor.neviweb130_daily_requests
- Add neviweb130 updater. Please read the documentation.
- Add notification methods in helpers.py

### Fix
- Fix update version check.
- remove auto reload of neviweb130.
- Fix notification when Neviweb requests counter reach the limit.
- Refactor update.py to get proper available version from Github.

### Doc
- Documentation for updater.
- Documentation for neviweb requests counter.

## [v4.0.1b3] - 2026-01-10
### Added
- Test for workflows.

### Fix
- Fix release.yml in .github/workflows.
- Code cleaning in update.py.

### Doc

## [v4.0.1b2] - 2026-01-09
### Added
- Add async_reload_integration to reload neviweb130 after update.

### Fix
- Fix update.py to download the wright zip file with sha-256 file.
- Fix .gihub/workflows/release.yml to get the ZIP file and associated SHA-256.
- Remove default values for updater.
- Refactor update.py.

### Doc
- Update documentation for updater.

## [v4.0.1b1] - 2026-01-08
### Added
- Add update platform.
- Activate Update platform.
- Retrieve update version form GitHub.
- Add Neviweb request daily counter.
- Add daily request counter helper.
- Add dummy class NeviwebDailyRequestSensor, to create sensor.neviweb_daily_request.
- Add progress bar in update page.

### Fix
- Updated device statistics methods to include an HC parameter for energy consumption.
- Refactor energy stat to add support for TH6xxxWF energy stat.
- Add functions to extract version notes and build update summary for update platform.
- Update each platform for TH6xxxWF energy stat retrieval.
- Updated default values for update platform in const.py.
- Refactor update method in helpers.py.
- Refactor update.py method for update platform to add many options.
- Fix hass.data[DOMAIN] dictionary for request counter in all platforms.
- Improve updater format for better visibility.

### Doc
- Add documentation for update platform.
- Add documentation for daily request counter.

## [v4.0.1b0] - 2026-01-03
### Added
- Add support for DRStatus and DrSetpoint for TH6250WF and TH6250WF-PRO.
- Add CycleLength attribute to TH6xxxWF.
- Add BackLight attribute to TH6xxxWF.
- Add temperature error detection for TH6xxxWF.
- Add roomTemperature attribute error for HP6000WF.
- Add DrStatus onOff attribute for HP6000WF.
- Add missing STATE_WATER_LEAK attribute for RM3500xx.
- Add HP_FAN_SPEED list for HP6000WF-xx devices.
- Add specific property for HP6000WF-xx.
  - is_on
  - turn_on
  - turn_off
  - hvac_action
  - target_temperature
  - min_temp
  - max_temp
- define a dict for fan mode conversion for HP6000WF-xx.
- Add thermostat model number for Wi-Fi lite
- Add fan_speed_values_5 list for fanSpeed
- Add model number for gateway GT4220WF
- Add model number for RM3510WF
- Add specific set_hvac_mode for HP6000WF
- Add set_temperature for HP6000WF-xx

### Fix
- Fix Readme.md for configuration by @pepsiflat
- Fix TH1400ZB PumpProtectDuration value when status is off.
- Remove Rssi for TH6xxxWF.
- Fix message when sensor probe is disconnected for RM3500xx.
- Change log level to warning for STARTUP_MESSAGE.
- Fix roomTemperatureDisplay value and status for HP6000WF-xx.
- Fix roomTemperature attribute value for HP6000WF-xx.
- Fix fan_modes for HP6000WF-xx devices
- Fix Hvac_modes for HP6000WF-xx devices.
- Fix method set_hvac_mode for HP6000WF.
- Fix set_fan_mode for HP6000WF-xx.
- Fix set_keypad_lock service for thermostats
- Fix room_temp_error
- Fix valve flow meter divisor.
- Fix mapping value for FAN_SPEED_VALUES for HP6000WF.
- Fix value error in set_fan_mode for HP6000WF
- Change fan speed values names to lower()
- Remove extra logging for debug
- Fix set_heat_lockout action for TH112xZB-G2 and other heat-cool devices.
- Fix set_heat_lockout_temperature services schema.
- Change set_heat_lockout_temperature service description.
- Refactor target_temperature logic to handle all HVAC modes and apply temperature limits for HP6000WF-xx.
- Fix translation to HVAC Modes for HP6000WF-xx
- Refactor hvac_mode and hvac_action properties for HP6000WF-xx
- Fix hvac_action to manage source type auxHeating for TH6xxxWF

### Doc
- Review documentation in readme.md
- Update ACCDAYREQMAX error message description.
- Update doc for set_heat_lockout_temperature service.

## [v4.0.0] - 2025-12-09
### Added
- Add log file neviweb130_log.txt to replace the home-assistant.log that was removed.
  The log is limited to 2 meg with a log rotation up to 3 files.
- Add support for TH6250WF-PRO thermostat.
- Add support for Wi-Fi lite thermostat, TH1143WF, TH1144WF.
- Add support for HP6000WF-xx thermostat.
- Add service set_air_ex_min_time_on for TH6500WF.
- Set default name.
- Add missing support for mode with TH1143WF and TH1144WF
- Add Neviweb global occupancy status management.
- Add New services for Wi-Fi and TH6xxxWF devices.

### Fix
- Fix HA warning about device numeric unique_id.
- Fix bug for leak sensor connected directly to sedna valve.
- Fix sensor error code notification that send excessive notification when an error code is received.
- Refactor set_humidity method to accept humidity parameter from climate service.
- Fix slow update when changing hvac mode on card.
- Code cleanup in devices services.
- Fix HA recorder warning.
- Fix accessory/humidity services by @bassdr.
- Fix temperature unit display by @bassdr
- Review and fix services by @bassdr.
- Fix valve support.
- Fix ATTR_FLOW_ALARM1_LENGHT name, ATTR_FLOW_ALARM1_LENGTH.

### Doc
- Add documentation for the TH6xxxWF services

## [v3.0.8] - 2025-08-11
### Added
- Add service set_flow_alarm_timer for valve with flow meter. This set a timer to stop flow alarm action for up to 24 hrs.
  Flow alarm action is automatically reactivated after the timer end.

### Fix
- Fix service description for valve.
- Code reformat for services in valve.
- Fix flow meter water statistic.

### Doc
- Add documentation for set_flow_alarm_timer.

## [v3.0.7] - 2025-07-28
### Added

### Fix
- Reduce logging for energy stat and switch to log level debug instead of warning.
