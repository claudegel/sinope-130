## Home Assistant Neviweb130 Custom Components
[🇫🇷 Version française](doc/readme_fr.md)
> 💛 **Enjoying this integration?**
> If you'd like to support its ongoing development, you can contribute here:
> [![Support via PayPal](https://cdn.rawgit.com/twolfson/paypal-github-button/1.0.0/dist/button.svg)](https://www.paypal.me/phytoressources/) or
> [![Donate via Interac](https://img.shields.io/badge/Interac-Don-orange?style=for-the-badge)](doc/Donations.md)

Custom components to support [Neviweb](https://neviweb.com/) devices in [Home Assistant](http://www.home-assistant.io) (HA).
Neviweb is a platform created by Sinopé Technologies to interact with their smart devices like thermostats, light
switches/dimmers , load controllers, plug, valves and water leak detector etc.

Neviweb130, (Sinope Neviweb130 in Marketplace) will manage the Zigbee devices connected to Neviweb via the GT130 gateway and the new Wi-Fi devices connected
directly to Neviweb. It is presently almost up to date with Neviweb but some information are still missing from Sinopé.
As new devices are launched by Sinopé, they are added to this custom-component. If you have a device that is not supported
yet, please open an issue and I'll add it quickly.

Report a problem or suggest an improvement: [Open an issue](https://github.com/claudegel/sinope-130/issues/new/choose)

## Table of contents

- [Announcement](#announcement)
- [Supported devices](#supported-devices)
- [Prerequisite](#prerequisite)
- [Installation](#installation)
- [Configuration](#legacy-configuration)
- [Multi_accounts configuration](#multi-account-configuration)
- [V2 configuration](#v2-configuration)
- [Sedna valve](#sedna-valve)
- [GT130](#gateway-gt130)
- [Update system](#updater-system)
- [Request counter](#neviweb-daily-request-counter)
- [Multi instance (obsolete)](#running-more-than-one-instance-of-neviweb130-to-manage-different-neviweb-connections)
- [Services / Actions](#custom-services)
- [Services / Actions V2](#custom-services-V2)
- [Debugging](#logging-for-debugging)
- [Eco-Sinopé](#catch-eco-sinope-signal-for-peak-period)
- [Energy statistic](#energy-statistic)
- [Localisation (language)](#localisation)
- [Sedna flow meter](#statistic-for-sedna-flow-meter)
- [Troubleshooting](#troubleshooting)
- [Customization](#customization)
- [Device hard reset](#device-hard-reset)
- [TO DO](#to-do)

## Announcement

### Neviweb130-V2 is almost there

neviweb130 v5.0.0b0 is ready for testing. I just need to add documentation on separate branch V2-doc for those who are interested.

## Supported Devices
Here is a list of currently supported devices. Basically, it's everything that can be added in Neviweb.
- **Zigbee thermostats**:
  - Sinopé TH1123ZB 3000W Line voltage thermostat
  - Sinopé TH1124ZB 4000W Line voltage thermostat
  - Sinopé TH1123ZB 3000W Thermostat for public areas
  - Sinopé TH1124ZB 4000W Thermostat for public areas
  - Sinopé TH1123ZB-G2 3000W Thermostat second generation
  - Sinopé TH1124ZB-G2 4000W Thermostat second generation
  - Sinopé TH1134ZB-HC for control of heating/cooling interlocking
  - Sinopé TH1300ZB 3600W Floor heating thermostat
  - Sinopé TH1320ZB-04 Floor heating thermostat
  - Sinopé TH1400ZB Low voltage thermostat
  - Sinopé TH1500ZB 3600W double pole thermostat
  - Nordik TH1420ZB-01 Nordik low voltage radiant hydroponic floor thermostat
  - Ouellet OTH3600-GA-ZB Ouellet Floor thermostat
  - Ouellet OTH4000-ZB Ouellet 4000W Line voltage thermostat
- **Wi-Fi thermostats** (no need for GT130):
  - Sinopé TH1124WF Wi-Fi 4000W Line voltage thermostat
  - Sinopé TH1123WF Wi-Fi 3000W Line voltage thermostat
  - Sinopé TH1133WF Wi-Fi 3000W Line voltage thermostat lite
  - Sinopé TH1133CR Sinopé Evo 3000w Line voltage thermostat lite
  - Sinopé TH1134WF Wi-Fi 4000W Line voltage thermostat lite
  - Sinopé TH1134CR Sinopé Evo 4000w Line voltage thermostat lite
  - Sinopé TH1143WF Wi-Fi 3000W two wires connection, color screen
  - Sinopé TH1144WF WI-Fi 4000W two wires connection, color screen
  - Sinopé TH1145WF Wi-Fi 4000W two wires connection, color screen
  - Sinopé TH1300WF Wi-Fi 3600W floor thermostat
  - Sinopé TH1310WF Wi-Fi 3600W floor thermostat
  - Sinopé TH1315WF Wi-Fi 3600W floor thermostat, no energy measurement chip only calculated energy
  - Sinopé TH1325WF Wi-Fi 3600W floor thermostat
  - Sinopé TH1400WF Wi-Fi low voltage thermostat
  - Sinopé TH1500WF Wi-Fi 3600W double pole thermostat
  - Sinopé TH6500WF Wi-Fi heat/cool
  - Sinopé TH6510WF Wi-Fi heat/cool
  - Sinopé TH6250WF Wi-Fi heat/cool
  - Sinopé TH6250WF_PRO Wi-Fi heat/cool
  - Sinopé TH6251WF_PRO Wi-Fi heat/cool
  - Sinopé THEWF01 Wi-Fi lite thermostat
  - Flextherm concerto connect FLP55 floor thermostat (sku FLP55 do not provide energy stats in Neviweb)
  - Flextherm True Comfort floor thermostat
  - SRM40 floor thermostat
  - Schluter DITRA-HEAT-E-RS1 Wi-Fi floor thermostat (on the Schluter cloud, needs `cloud: schluter`)
- **Heatpump controller**:
  - Sinopé HP6000ZB-GE for Ouellet heat pump with Gree connector
  - Sinopé HP6000ZB-GE-RS485 for Tosot heat pump with Gree connector
  - Sinopé HP6000ZB-MA for Ouellet Convectair heat pump with Midea connector
  - Sinopé PH6000ZB-HS for Hisense, Haxxair and Zephyr heat pump
- **Wi-Fi Heatpump controller**:
  - Sinopé HP6000WF-MA for Ouellet Convectair heat pump with Midea connector
  - Sinopé HP6000WF-HA for for Hotpoint heat pump
  - Sinopé HP6000WF-TCL for Runtru/Ameristar, Nirvana and TCL heat pump
- **Zigbee lighting**:
  - Sinopé SW2500ZB Light switch
  - Sinopé SW2500ZB-G2 Light switch
  - Sinopé DM2500ZB Dimmer
  - Sinopé DM2500ZB-G2 Dimmer
  - Sinopé DM2550ZB Dimmer
  - Sinopé DM2550ZB-G2 Dimmer
- **Zigbee lighting connected to Sedna valve**:
  - Sinopé SW2500ZB-VA Light switch
  - Sinopé DM2500ZB-VA Dimmer
  - Sinopé DM2550ZB-VA Dimmer
- **Zigbee specialized control**:
  - Sinopé RM3250ZB Load controller 50A
  - Sinopé RM3500ZB Calypso load controller 20,8A for water heater
  - Sinopé SP2610ZB in-wall outlet
  - Sinopé SP2600ZB smart portable plug
  - Sinopé MC3100ZB Sedna valve multi-controller for alarm system
- **Zigbee specialized control connected to Sedna valve**:
  - Sinopé RM3250ZB-VA Load controller 50A
  - Sinopé SP2610ZB-VA in-wall outlet
  - Sinopé SP2600ZB-VA smart portable plug
  - Sinopé MC3100ZB-VA Sedna valve multi-controller for alarm system
- **Wi-Fi specialized control**:
  - Sinopé RM3500WF Load controller for water heater
  - Sinopé RM3510WF Load controller for water heater
  - Sinopé RM3250WF load controller 40A, Wi-Fi
- **Water leak detector and valves**:
  - Sinopé VA4201WZ, VA4221WZ, sedna valve 1 inch
  - Sinopé VA4200WZ, VA4220WZ, sedna valve 3/4 inch Wi-Fi
  - Sinopé VA4200ZB, sedna valve 3/4 inch Zigbee
  - Sinopé VA4220WZ, sedna 2e gen 3/4 inch
  - Sinopé VA4220WF, sedna 2e gen 3/4 inch, Wi-Fi
  - Sinopé VA4220ZB, sedna 2e gen 3/4 inch, Zigbee
  - Sinopé VA4221WZ, sedna 2e gen 1 inch
  - Sinopé VA4221WF, sedna 2e gen 1 inch, Wi-Fi
  - Sinopé VA4221ZB, sedna 2e gen 1 inch, Zigbee
  - Sinopé WL4200,   water leak detector
  - Sinopé WL4200S,  water leak detector with sensor
  - Sinopé WL4200C,  perimeter cable water leak detector
  - Sinopé WL4200ZB, water leak detector
  - Sinopé WL4210,   water leak detector
  - Sinopé WL4210S,  water leak detector with sensor
  - Sinopé WL4210C,  perimeter cable water leak detector
  - Sinopé WL4210ZB, water leak detector
  - Sinopé WL4200ZB, connected to Sedna valve
  - Sinopé ACT4220WF-M, VA4220WF-M, sedna multi-residential master valve 2e gen 3/4 inch, Wi-Fi
  - Sinopé ACT4220ZB-M, VA4220ZB-M, sedna multi-residential slave valve 2e gen 3/4 inch, Zigbee
  - Sinopé ACT4221WF-M, VA4221WF-M, sedna multi-residential master valve 2e gen. 1 inch, Wi-Fi
  - Sinopé ACT4221ZB-M, VA4221ZB-M, sedna multi-residential slave valve 2e gen. 1 inch, Zigbee
- **Flow sensor**: (supported as attribute for the 2e gen Sedna valves)
  - Sinopé FS4220, 3/4 inch flow sensor
  - Sinopé FS4221, 1 inch flow sensor
- **Tank level monitor**:
  - Sinopé LM4110-ZB, Propane tank level monitor
  - Sinopé LM4110-LTE, Propane tank level monitor LTE
- **Gateway**:
  - GT130
  - GT4220WF-M, mesh gateway
- **Power supply**:
  - Sinopé ACUPS-01, battery backup for Sedna valve, GT130 or GT125

## Prerequisite
You need to connect your devices to a GT130 web gateway and add them in your Neviweb portal before being able to
interact with them within Home Assistant. Wi-Fi devices must be connected directly to Neviweb. Some Zigbee devices
can be connected directly to a Sedna valve which is connected to Neviweb directly. Please refer to
the instructions manual of your device or visit [Neviweb support](https://support.sinopetech.com/)

Wi-Fi devices can be connected in the same network (location) then the GT130 Zigbee devices or in a separate network.
**Neviweb130** support up to three networks in neviweb.

There are four custom components giving you the choice to manage your devices via the neviweb portal or directly via local

- [**neviweb**](https://github.com/claudegel/sinope-1) (Marketplace: Sinope Neviweb) custom component to manage your Miwi devices via Neviweb portal.
- [**sinope**](https://github.com/claudegel/sinope-gt125) (Marketplace: Sinope GT125) custom component to manage your Miwi devices directly via
  your GT125 web gateway.
- **Zigbee gateway**:
  - [**neviweb130**](https://github.com/claudegel/sinope-130) (Marketplace: Sinope Neviweb130) this custom component, to manage your Zigbee and Wi-Fi
    devices via neviweb portal.
  - [**sinope-zha**](https://github.com/claudegel/sinope-zha) where I put all new Sinopé devices quirks before they are merged
    into zha-device-handlers. Buy a Zigbee gateway like Dresden ConBee II usb dongle or Home Assistant Sky Connect and manage your
    Zigbee device locally via ZHA component. I'm adding support for Sinopé Zigbee in zha-device-handlers. You can test new Sinopé
    devices quirks in HA by coping the sinope-zha files directly in your HA setup. ZHA will load them in place of the standard Sinopé quirks.

You need to install only one of them but all can be used at the same time on HA. Zigbee devices managed directly via
ConBee II must be removed from Neviweb as they cannot be on two Zigbee networks at the same time.

## Installation
### Neviweb130 custom component to manage your device via Neviweb portal:
There are two methods to install this custom component:
- **Via Home Assistant Marketplace**:
  - This repository is compatible with the Home Assistant Marketplace
  - In Settings → Marketplace, install 'Sinope Neviweb130' (neviweb130), and use the configuration.yaml example below.
- **Manually via direct download**:
  - Download `sinope-130-vX.Y.Z.zip` from the assets of the version you want on the [releases page](https://github.com/claudegel/sinope-130/releases).
    The built-in updater is off by default in the "Source code" archives.
  - Extract the zip file on your computer, then copy the entire `custom_components` folder inside your Home Assistant
    `config` directory (where you can find your `configuration.yaml` file).
  - Your config directory should look like this:

    ```
    config/
      configuration.yaml
      custom_components/
        neviweb130/
          translations/
            en.json
            fr.json
          __init__.py
          climate.py
          const.py
          helpers.py
          light.py
          manifest.json
          schema.py
          sensor.py
          services.yaml
          string.json
          switch.py
          update.py
          valve.py
    ```

- **Neviweb130-V2 installation**
  Version V2 will be installed via a simple update of Neviweb130 to version v5.0.0. You must perform a backup beforehand, as V2
  completely changes the way Neviweb130 operates. The Neviweb130 update module allows you to create a backup prior to
  the update.

  For those wishing to test the new V2 version, you can copy the V2 files from the **Neviweb130-V2** branch. There are significantly
  more files because the operation of Neviweb130-V2 differs completely from that of version V1.
  You can copy all the V2 files into the V1 directory or install them on a separate test machine.

  Your V2 directory will look like this:
  ```
    config/
      configuration.yaml
      custom_components/
        neviweb130/
          icons/
            weather/
          translations/
            en.json
            fr.json
          __init__.py
          binary_sensor.py
          button.py
          climate.py
          config_flow.py
          const.py
          coordinator.py
          devices.py
          helpers.py
          light.py
          manifest.json
          number.py
          schema.py
          select.py
          sensor.py
          services.yaml
          session_manager.py
          strings.json
          switch.py
          update.py
          valve.py
    ```
    Upon the first startup of HA, Neviweb130-V2 will perform the following operations:
    - import the V1 configuration from `configuration.yaml` into the `config_flow` (HA's modern configuration method).
    - convert `unique_id`s to an alphanumeric format (int to str).
    - convert device model numbers to an alphanumeric format (int to str).
  These changes are required by HA. No action is required on the part of users.

## Legacy configuration

To enable Neviweb130 management in your installation, add the following to your `configuration.yaml` file, then restart
Home Assistant.

```yaml
# Example configuration.yaml entry
neviweb130:
  username: '«your Neviweb username»'
  password: '«your Neviweb password»'
  cloud: neviweb   # or schluter for a Schluter DITRA-HEAT account
  network: '«your gt130 location name in Neviweb»'   # gt130 emplacement dans Neviweb
  network2: '«your second location name in Neviweb»' # 2e emplacement
  network3: '«your third location name in Neviweb»'  # 3e emplacement
  scan_interval: 360
  homekit_mode: False
  ignore_miwi: False
  stat_interval: 1800
  notify: "both"
  safe_mode: "-"
```
Networks (Locations) names are the names found on top of first page after logging into Neviweb. If you have more then one network,
just click on icon on top to find all networks names. Select the one used for Zigbee GT130 or Wi-Fi devices. Both devices types
can be on same network to work in neviweb130. If you have two networks for two GT130 or two Wi-Fi groups then you can
add network2 parameter in your configuration.yaml. See below. You can't mix miwi devices and Zigbee/Wi-Fi devices on the
same network. For miwi devices install [Neviweb](https://github.com/claudegel/sinope-1)
custom_component which can run along with this custom_component in HA.

![network](www/network.jpg)

**Configuration options:**

| key               | required | default                                                                                                            | description                                                                                                                                                                                                                  |
|-------------------|----------|--------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **username**      | yes      |                                                                                                                    | Your email address used to log in Neviweb.                                                                                                                                                                                   |
| **password**      | yes      |                                                                                                                    | Your Neviweb password.                                                                                                                                                                                                       |
| **cloud**         | no       | neviweb                                                                                                            | Cloud to log in to: `neviweb` (neviweb.com) or `schluter` (schluterditraheat.com, Schluter DITRA-HEAT Wi-Fi thermostats like the DITRA-HEAT-E-RS1).                                                                          |
| **network**       | no       | if not specified, 1st location found is used. Write the name of the GT130 location in Neviweb you want to control. | Network name is the location name in Neviweb written on top center of first page, where your Wi-Fi or Zigbee devices are registered.                                                                                         |
| **network2**      | no       | 2nd location found                                                                                                 | The name of the second location you want to control (Zigbee and/or Wi-Fi only). Don't add it if you have only one network.                                                                                                   |
| **network3**      | no       | 3rd location found                                                                                                 | The name of the third location you want to control (Zigbee and/or Wi-Fi only). Don't add it if you have only one network.                                                                                                    |
| **scan_interval** | no       | 540                                                                                                                | The number of seconds between each access to Neviweb to update device state. Sinopé asked for a minimum of 5 minutes between polling now so you can reduce scan_interval to 300. Don't go over 600, the session will expire. |
| **homekit_mode**  | no       | False                                                                                                              | Add support for Homekit specific values. Not needed if you don't use homekit.                                                                                                                                                |
| **ignore_miwi**   | no       | False                                                                                                              | Ignore miwi devices if present in same location then Zigbee and/or Wi-Fi devices. Warns if we set wrong Neviweb location.                                                                                                     |
| **stat_interval** | no       | 1800                                                                                                               | The number of seconds between each access to Neviweb for energy statistic update. Scan will start after 5 minutes from HA startup and will be updated at every 300 to 1800 seconds.                                          |
| **notify**        | no       | both                                                                                                               | The method to send notification in case of device error. value option are `nothing`, `logging`, `notification`, `both`.   |
| **safe_mode**     | no       | -                                                                                                                  | Safe mode is used to run device update in a way that won't crash in case of bad or missing parameters. If a device receive DVCATTRNSPTD error, safe_mode will fire automatically for that device to detect faulty attribute and allow device update to complete. Default value is "-". If you want to test device attributes put your device ID in safe_mode value ex. "12345".                                             |

If you have a GT125 also connected to Neviweb the network parameter is mandatory, or it is possible that during the
setup, the GT125 network will be picked up accidentally. If you have only two GT130/Wi-Fi network, you can omit there
names as during setup, the first two network found will be picked up automatically. If you prefer to add networks names
make sure that they are written «exactly» as in Neviweb. (first letter capitalized or not). Avoid also accented letters
as Home Assistant will remove them and location name won't match preventing custom_component loading.

Schluter DITRA-HEAT-E-RS1 thermostats are registered on Schluter's own Neviweb based cloud (schluterditraheat.com), not
on neviweb.com. To use them, put the username and password of your Schluter DITRA-HEAT account (the one used in the
Schluter DITRA-HEAT app or on schluterditraheat.com) and add `cloud: schluter`. Without `cloud`, neviweb130 connects to Neviweb as before.

The DITRA-HEAT-E-RS1 have the same attributes as the other Wi-Fi floor thermostats plus:
- **floor_setpoint_pwm**: floor heating output in %, used only when sensor_mode is regulator (floorSetpointPwm, 0-80 % in 5 % steps). In floor or ambient mode it is not the active setpoint.
- **floor_setpoint_pwm_min**, **floor_setpoint_pwm_max**: limits for floor_setpoint_pwm, in % (floorSetpointPwmMin, floorSetpointPwmMax).
- **floor_sensor_offset**: floor sensor offset in °C, -10 to 10 °C in 0.5 °C steps (floorSensorOffset).
- **floor_setpoint_pwm_timeout**: how long regulator mode runs, in minutes; 0 = off, or 60 to 1380 in 60 minute steps
  (floorSetpointPwmTimeout).
- **language**: display language (language).

The RS1 report drStatus but not drSetpoint, so eco_setpoint_status and eco_setpoint_delta stay at their default values.

The RS1 also has a frost protection mode («Frost safe» in the Schluter app, setpointMode frostProtection). In Home
Assistant it is the preset **frost_protection**. Selecting home, away or none afterwards puts the thermostat back in
the auto, manual or off mode it was in before. If Home Assistant restarts while frost protection is on, that mode
isn't known any more and the thermostat goes back to auto.

## Multi-Account Configuration
(New in v3.1.0)

If you need to control devices from **multiple Neviweb accounts** (e.g., your home and a neighbor's), you can now use the new multi-account configuration format. This eliminates the need to duplicate the custom component folder.

```yaml
# Multi-account configuration example
neviweb130:
  accounts:
    # Account with multiple locations (home + chalet)
    - username: 'your_email@example.com'
      password: 'your_password'
      # location was called network in previous versions.
      #
      # Optional: you can target up to 3 locations for this account:
      #   location / location2 / location3 (or network / network2 / network3)
      #
      # If you omit all locations, the integration will automatically use the first 1–3 locations
      # returned by Neviweb for this account.

    # Separate account for parents (using 'network' - works the same as 'location')
    - username: 'parents_email@example.com'
      password: 'parents_password'
      location: '5678'           # Optional: location id/name (or use 'network')
      prefix: 'parents'          # Optional: account alias (used in entity naming)

    # Schluter DITRA-HEAT account (schluterditraheat.com)
    - username: 'schluter_email@example.com'
      password: 'schluter_password'
      cloud: 'schluter'          # Optional: neviweb (default) or schluter

  # Global settings (apply to all accounts)
  scan_interval: 360
  homekit_mode: False
  ignore_miwi: False
  stat_interval: 1800
  notify: "both"
  safe_mode: "-"
```

> **⚠️ Important: Entity Name Conflicts in Multi-Account Setup**
>
> Entity names are built from the integration domain (`neviweb130`), plus optional `prefix` and/or `location` values.
>
> **Problem:** If you omit both `prefix` and `location` for multiple accounts, and both accounts have devices with similar names (e.g., both have a thermostat called "LivingRoom"), Home Assistant may auto-suffix entity_ids:
> - `climate.neviweb130_livingroom`
> - `climate.neviweb130_livingroom_2`  ← Collision handled by HA
>
> **Solution:** Provide either a unique `prefix` (account alias), or explicit `location` names/ids, to keep entity_ids stable and readable:
> ```yaml
> accounts:
>   - username: 'user1@example.com'
>     password: 'pass1'
>     location: 'Home'
>     prefix: 'me'          # ← account alias
>   - username: 'user2@example.com'
>     password: 'pass2'
>     location: 'Chalet'
>     prefix: 'parents'     # ← different account alias
> ```
> Example: `climate.neviweb130_parents_chalet_climate_livingroom`.

**Multi-account configuration options:**

| key | required | default | description
| --- | --- | --- | ---
| **accounts** | yes (for multi-account) | | List of accounts to connect to
| **username** | yes | | Your email address for this Neviweb account
| **password** | yes | | The password for this Neviweb account
| **location** (or **network**) | no | first location found | Location id/name for this account (network #1).
| **location2** (or **network2**) | no | second location found | Location id/name for this account (network #2).
| **location3** (or **network3**) | no | third location found | Location id/name for this account (network #3).
| **prefix** | no | (empty) | Optional account alias used in entity naming to distinguish accounts.
| **cloud** | no | global `cloud` value (`neviweb`) | Cloud for this account, `neviweb` or `schluter`, so Neviweb and Schluter accounts can be mixed.

**Notes:**
- `prefix` is optional. If omitted, it is not included in the entity name (Home Assistant may auto-suffix entity_ids if collisions occur).
- If your `location` names/ids are already unique across your accounts (e.g., you use an address, site code, or other unique label), you can omit `prefix` entirely and rely on `location` to distinguish entities.
- Each account maintains its own independent connection to Neviweb.
- **Multiple locations per account**:
  - If you omit all locations, the integration will automatically use the first 1–3 locations returned by Neviweb.
  - Or you can explicitly set `location2` and `location3`.
- Both `location*` and `network*` are accepted as aliases in the new format for consistency with the legacy format.
- Global settings (`scan_interval`, `homekit_mode`, etc.) apply to all accounts. A `cloud` set on an account overrides the global `cloud`.
- The legacy single-account configuration format (shown above) remains fully supported for backward compatibility.

**Example entity names:**
- **Legacy single-account config (backward compatible naming)**:
  - 1st location → `climate.neviweb130_climate_bedroom`
  - 2nd location → `climate.neviweb130_climate_2_bedroom`
  - 3rd location → `climate.neviweb130_climate_3_bedroom`
- **Multi-account config (`accounts:`)**:
  - With prefix + location → `climate.neviweb130_parents_chalet_climate_living_room`
  - With location only (no prefix) → `climate.neviweb130_chalet_climate_living_room`

## V2 Configuration
(new since version 5.0.0)

Neviweb130 V2 is version v5.0.0 of the current Neviweb130. An update will be released as soon as the final compatibility
tests for the migration from Neviweb130 to Neviweb130-V2 are complete. Version V2 has been designed to meet the latest
Home Assistant standards. Configuration via **configuration.yaml** is now obsolete.

- **Via the neviweb130 update**:

  The configuration from `configuration.yaml` is migrated to the `config_flow`, which is the modern HA approach. Options in
  `configuration.yaml` can be safely removed or commented out. Device names are preserved, and attributes remain accessible.
  The configuration can be found under Settings > Devices & Services > Neviweb130. All devices are listed there, and each one
  now has a dedicated graphical configuration page. Neviweb130-V2 now supports French or English, depending on your HA
  configuration; error messages, services, entities, and attributes are all automatically translated. many notification are sent
  for error message or important information in French or English.

  The configuration for the Neviweb130-V2 can be found here:

  ![options](www/options.jpg)

  Here, in order, you can:

  - Add a new Neviweb account (gateway). Up to 3 accounts can be managed.
  - Modify certain neviweb130 options (see below).
  - Modify the neviweb130-V2 configuration (see below). Up to three locations can be supported for each
    Neviweb account. Permission must be requested from Sinopé to activate the third location.

  It is no longer necessary to restart HA after changing settings; Neviweb130-V2 reloads automatically.
  A connection manager (Session_manager) handles closing connections to Neviweb and establishing new ones as needed.
  This eliminates the ACCSESSEXC errors received from Neviweb when restarting HA too frequently.

  *Available configuration options*:

  ![configuration options](www/configuration.jpg)

  *Neviweb130-V2 configuration, imported from Neviweb130-V1*:

  ![reconfiguration](www/reconfigurer.jpg)

- **Via a clean installation**:

  For a fresh installation, install Neviweb130-V2 via HACS (Sinopé neviweb130), minimum version v5.0.0. Then go to Settings /
  Devices & Services. At the bottom of the page, click **Add integration** and search for **Sinopé Neviweb130**.
  A configuration window will appear on the screen for entering your Neviweb connection settings.

  ![new configuration](www/nouveau_pont.jpg)

  The settings are:
- Neviweb account name; the first one is named **default**. You can keep it, replace it, or even leave this field blank to
  use the same device names as in Neviweb130-V1.
- Neviweb email
- Neviweb password
- First location
- Second location
- Third location

  These fields are optional if you do not have a Miwi device. Otherwise, you must enter the location name. Unused locations
  can be left blank, or you can enter "_" to instruct Neviweb130-V2 not to search for them.
- Scan_interval, default 360 seconds.
- HomeKit support, optional
- Ignore Miwi devices, optional
- Stat_interval, default 1800 seconds
- Notifications for device disconnections, 4 options:
  - nothing: no notification
  - logging: logs only
  - Notification: receive a notification upon device disconnection
  - Both: "Notification" plus "logging"
- Device ID to update in safe mode. For problematic devices (Wi-Fi?)

Then, Neviweb130-V2 is reloaded and will begin retrieving the Neviweb devices.

The major difference between V1 and V2 is that it is no longer necessary to create sensors to track specific attributes
of your devices. For all devices, neviweb130-V2 automatically creates attribute entities.

- sensor, for numeric attributes to be monitored, such as temperature, voltage, and energy statistics.
- binary_sensor, for binary attributes, such as leak sensors.
- button, to modify or reset the value of an on/off or alarm-type attribute.
- number, to change the numeric value of an attribute (e.g., minimum/maximum temperature, away temperature, etc.).
- switch, to enable or disable an attribute.
- select, for attributes with a choice of options. All options are translated, so it is no longer necessary to enter
  numeric values ​​for intervals like 15 seconds, 15 minutes, etc. Neviweb130-V2 automatically handles the conversion
  when sending values ​​to Neviweb and receiving values ​​from Neviweb.

You can find all these attribute entities on each device's page (Settings > Devices & Services > Neviweb130).
They are updated in real-time by HA. These entities can be used directly in your automations or with the Energy dashboard.
If you install neviweb130-V2 via an update, you will need to re-validate your automations. They will remain functional, but
by using the new attribute entities, you can eliminate your separate sensors and simplify your automations.

A few attribute entities may be missing. They can easily be added once I am notified.

Here is a sample device page:

![Device page](www/device_page.jpg)
![Device page continued](www/device_page_continued.jpg)

## Sedna valve
For Sedna valves there are two ways to connect it to Neviweb:
- Via Wi-Fi direct connection. This way leak sensor are connected directly to the Sedna valve which will close if leak
  is detected.
- via GT130 in Zigbee mode. This  way leak sensor are also connected to the GT130 but on leak detection nothing is
  passed to the valve. You'll need to set some automation rule in Neviweb or HA, to have the Sedna valve close if leak
  is detected by sensor.

Both ways are supported by this custom component.

## Gateway GT130
It is now possible to know if your GT130 is still online of offline with Neviweb via the gateway_status attribute. The
GT130 is detected as sensor.neviweb130_sensor_gt130

## Updater system

Neviweb130 now include a complete update system that include:
- Automatic update check every 6 hours:
  - New update available.
  - Pre-release available.
  - Breaking changes.
  - Version notes.

- SHA-256 validation:
  - Get official SHA-256 from GitHub.
  - Download update zip file.
  - Validate SHA-256.
  - If mismatch, cancel update and notify.

- Auto Rollback if error detected during update:
  - Restore old version automatically.
  - Notify user of the problem.

- Persistent notifications on:
  - Success: "Update successful".
  - Fail: "Update fail, rollback performed".
  - SHA-256 error: "Update aborted for security".

- Breaking changes detection:
  The updator scan version notes from GitHub. If breaking changes are detected:
  - Add special icon in updater card.
  - Add (Breaking changes) in updater title.

- Pre-release detection if version contain, b0, -beta or rc1 etc:
  The updator scan update version from GitHub. If pre-release version is detected:
  - Add special icon in updater card.
  - Add (Pre-release) in updater title.

- Backup option:
  Add a button to allow for system backup before update. All the config directory and database are backuped.

- Version notes can be viewed via link provided on the update card that point to GitHub releases motes.

- Updater have many attributes to help user:
  - check_interval: 6h, (will become an option in futur version)
  - last_check: date/time of last available version check.
  - next_check: date/time of next available version check.
  - last_update_success: Last date/time an update was done.
  - update_status: list all step performed during update.
  - rollback_status: If an update fail, last active version will be rolled back.
  - update_percentage: Show a slider for update process followup.

You will need to deactivate Marketplace update card or you will get two updates notifications with two updates cards.
This can be done in Parameters → Devices and Services → Entities. Search for 'Neviweb130' entities and locate
**update.sinope_neviweb130_update**. Click on the entity → Configuration gear and deactivate `Visible` option.
Don't deactivate this for **update.neviweb130_update** which is the updater of neviweb130.
It will still be possible to do manual update or download neviweb130 via Marketplace.

You can also wait for a new update and select Marketplace update card. Then clic on the configuration button and deactivate the
`Visible` option.

To receive beta / pre-release versions, Sinope Neviweb130 pre-release, **switch.sinope_neviweb130_pre_release**
must be turned on, It is off by default:

- Settings → Devices & Services → Entities
- Show disabled entities and search for Neviweb130.
- Enable the "Pre-release" entity, then turn it ON.

Marketplace will then offer Neviweb130 pre-release versions.

neviweb130 updater will also flag the beta / pre-release version in the update card.

## Neviweb daily request counter
As Sinopé is becoming more picky about request number per day, limit fixed to 30000. If you reach that limit you
will be disconnected until midnight. This is very bad if you have many devices or doing development on neviweb130.
I've added a daily Neviweb request counter that is reset to 0 at midnight and survive HA restart. It create a
sensor sensor.neviweb130_daily_requests that increase at each request: update, stats polling, error status, etc.
The sensor survive HA restart and is set back to 0 at midnight every days.

This way it is possible to improve your scan_interval to get the higher frequency without busting the limit.
When reaching 25000 requests, neviweb130 will send a notification. Eventually this warning limit will be configurable.

## Running more than one instance of neviweb130 to manage different Neviweb connections
> This section is still working but as Neviweb130 now support multi account directly, it become obsolete.
>
>It is possible to run two instance of neviweb130, but you need to use two different username (email) and password to
>connect to Neviweb.
>Steps to achieve this:
>
>- Create another directory in config/custom_components like neviweb131.
>- Copy all files from directory neviweb130 to new directory neviweb131.
>- In neviweb131, edit file manifest.json to change the line #2, "domain": "neviweb130",
>and change it to the same name as the directory you just create. "domain": "neviweb131",
>- Add a second configuration in configuration.yaml like this:
>```yaml
># Example configuration.yaml entry for a second neviweb130 instance named neviweb131.
>neviweb131:
>   username: 'your Neviweb username for second connection'
>   password: 'your Neviweb password for second connection'
>   network: 'your gt130 location name in second Neviweb' (gt130 emplacement dans Neviweb)
>   network2: 'your second location name in second Neviweb' (2e emplacement)
>   network3: 'your third location name in second Neviweb' (3e emplacement)
>   scan_interval: 360
>   homekit_mode: False
>   ignore_miwi: False
>   stat_interval: 1800
>   notify: "both"
>```
>- Restart Home Assistant
>
>All devices on this second instance will have a name like `climate.neviweb131_climate_office_thermostat`.

## Custom services
Automations require services to be able to send command. Ex. light.turn_on. For the Sinopé devices connected via
neviweb130, it is possible to use custom services to send specific information to devices or to change some devices
parameters. Those custom services can be accessed via development tool/services or can be used in automation:
- neviweb130.set_second_display, allow to change setting of the thermostats second display from setpoint temperature to
  outdoor temperature. This needs to be sent only once to each device.
- neviweb130.set_climate_keypad_lock, allow to lock the keypad of the climate device.
- neviweb130.set_light_keypad_lock, allow to lock the keypad of the light device.
- neviweb130.set_switch_keypad_lock, allow to lock the keypad of the switch device.
- neviweb130.set_light_timer, this is used to set a timer in seconds (0 to 10800) to the light devices to turn_off after
  that delay.
- neviweb130.set_switch_timer, this is used to set a timer in seconds (0 to 10800) to the switch devices and multi
  controller device to turn_off after that delay.
- neviweb130.set_switch_timer2, this is used to set the timer2 in seconds (0 to 10800) to the switch multi controller
  device to turn_off after that delay.
- neviweb130.set_led_indicator, this allows to change led indicator color and intensity on light devices for «on» and
  «off» state. you can send any color in the RGB list via the three color parameters red, green and blue, and you can
  set intensity of the LED indicator.
- neviweb130.set_time_format, to display time in 12h or 24h on thermostats.
- neviweb130.set_temperature_format, to display temperature in Celsius or Fahrenheit format on thermostats.
- neviweb130.set_backlight, to set backlight intensity in state «on» or «off» for thermostats.
- neviweb130.set_wattage, to set wattageOverload for light devices.
- neviweb130.set_auxiliary_load, to set status and load of the auxiliary heating.
- neviweb130.set_setpoint_min, to set minimum setpoint temperature for thermostats.
- neviweb130.set_setpoint_max, to set maximum setpoint temperature for thermostats.
- neviweb130.set_cool_setpoint_min, to set minimum cooling setpoint for TH1134ZB-HC.
- neviweb130.set_cool_setpoint_max, to set maximum cooling setpoint for TH1134ZB-HC.
- neviweb130.set_floor_limit_low, to set minimum setpoint temperature for floor thermostats. (5 to 34°C), (0 = off)
- neviweb130.set_floor_limit_high, to set maximum setpoint temperature for floor thermostats. (7 to 36°C), (0 = off)
- neviweb130.set_sensor_alert, to set all alert for water leak sensor, temperature, battery, leak, status and set action
  on valve.
- neviweb130.set_valve_alert, to set low battery alert status.
- neviweb130.set_valve_temp_alert, to set low temperature alert on sedna valve.
- neviweb130.set_early_start, to set early heating on/off for Wi-Fi thermostats.
- neviweb130.set_air_floor_mode, to switch between floor or ambient temperature sensor to control room temperature.
- neviweb130.set_floor_air_limit, to set floor thermostat max air limit temperature.
- neviweb130.set_floor_setpoint, to set the floor output in % used in regulator mode, 0 to 80 % in 5 % steps, for
  DITRA-HEAT-E-RS1.
- neviweb130.set_floor_setpoint_max, to set the maximum regulator floor output, 0 to 80 % in 5 % steps, for
  DITRA-HEAT-E-RS1.
- neviweb130.set_floor_setpoint_min, to set the minimum regulator floor output, 0 to 80 % in 5 % steps, for
  DITRA-HEAT-E-RS1.
- neviweb130.set_floor_offset, to set the floor sensor offset, -10 to 10 °C in 0.5 °C steps, for DITRA-HEAT-E-RS1.
- neviweb130.set_floor_timeout, to set how long regulator mode runs, in minutes: 0 = off, or 60 to 1380 in 60 minute
  steps, for DITRA-HEAT-E-RS1.
- neviweb130.set_phase_control, to set phase control mode for DM2550ZB dimmer (reverse or forward).
- neviweb130.set_hvac_dr_options, to set or reset DR period option in Neviweb for thermostats.
- neviweb130.set_hvac_dr_setpoint, to adjust thermostat setpoint reduction during DR period, 100 to -100 (°C*10). 0 will
  just make the small icon to flash.
- neviweb130.set_load_dr_options, to set or reset DR period options in Neviweb for load controller.
- neviweb130.set_cycle_output, to set main cycle length of low voltage thermostat in minutes.
- neviweb130.set_aux_cycle_output, to set auxiliary cycle length of low voltage thermostats in minutes.
- neviweb130.set_control_onoff, change status of output 1 and 2 on alarm multi-controller for sedna valve.
- neviweb130.set_battery_type, set battery type, alkaline or lithium, for the water leak sensor.
- neviweb130.set_tank_size, to set the water heater tank capacity for Calypso RM3500ZB.
- neviweb130.set_low_temp_protection, to activate or not the water heater protection for water temperature. Below 45°C
  heating is auto restarted.
- neviweb130.set_controlled_device, to change the name of the device controlled by the RM3250ZB load controller.
- neviweb130.set_flow_meter_model, to change the flow meter model connected to sedna valve 2e gen and start/stop leak
  protection from flow meter.
- neviweb130.set_flow_meter_delay, to set the leak delay before the valve close if a leak is detected by the flow meter.
- neviweb130.set_flow_meter_options, to set the flow meter action: close the valve (yes/no) and to send alert message
  (yes/no), or just do nothing.
- neviweb130.set_tank_type, to set tank type for LM4110-ZB, propane or oil.
- neviweb130.set_gauge_type, to set gauge type for LM4110-ZB on propane tank, model 5-95 or 10-80.
- neviweb130.set_low_fuel_alert, to set low fuel level limit for propane tank, 0 (off), 10, 20 or 30%.
- neviweb130.set_tank_height, to set fuel tank height for LM4110-ZB sensor, 0 (off), 23, 24, 35, 38, 47, 48, 50.
- neviweb130.set_fuel_alert, to set fuel alert, on/off for LM4110-ZB.
- neviweb130.set_power_supply, to set power source for Sedna valve between battery, acups-01 or both.
- neviweb130.set_battery_alert, to set battery alert on/off for LM4110-ZB.
- neviweb130.set_input_output_names, to set name for input 1 and 2 and output 1 and 2 of MC3100ZB device.
- neviweb130.set_activation, to activate or block neviweb polling for a device.
- neviweb130.set_sensor_type, to set sensor value 10k or 12k.
- neviweb130.set_remaining_time, to set value for coldLoadPickupRemainingTime attribute.
- neviweb130.set_on_off_input_delay, to set the «on» or «off» delay in seconds for input 1 and 2 of MC3100ZB.
- neviweb130.set_em_heat, to turn on/off aux heat for floor and low voltage thermostats. This is a replacement of
  turn_aux_heat_on or off that was deprecated by HA. It work differently for the TH6xxxWF devices where it change the
  preset mode to PRESET.BOOST or back to previous preset mode when turned off.
- neviweb130.set_display_config, to set on/off display on heatpump.
- neviweb130.set_sound_config, to set on/off sound on heatpump.
- neviweb130.set_heat_pump_operation_limit, to set minimum operation temperature for heatpump.
- neviweb130.set_heat_lockout_temperature, to set maximum outside temperature limit to allow heating device operation.
  Work differently for TH1123ZB-G2, TH1124ZB-G2 and heat/cool devices (TH6xxxWF). Each use different attribute.
- neviweb130.set_cool_lockout_temperature, to set minimum outside temperature limit to allow cooling device operation.
- neviweb130.set_hc_second_display, to set second display of TH1134ZB-HC thermostat.
- neviweb130.set_language, to set display language on TH1134ZB-HC thermostats.
- neviweb130.set_aux_heat_min_time_on, to set auxiliary heating minimum time on.
- neviweb130.set_cool_min_time_on, to set cooling minimum time on.
- neviweb130.set_cool_min_time_off, to set cooling minimum time off.
- neviweb130.set_neviweb_status, to set global Neviweb status, home / away via GT130.
- neviweb130.set_climate_neviweb_status, to set global Neviweb status, home / away via Zigbee or Wi-Fi thermostats.
- neviweb130.set_refuel_alert, to get an alert when the propane tank is refueled,
- neviweb130.set_humidifier_type, to set the type of humidifier device connected to TH6500WF or TH6250WF.
- neviweb130.set_schedule_mode, to set the schedule mode, manual or auto for TH6500WF or TH6250WF.
- neviweb130.set_flow_alarm_disable_timer, to disable abnormal fow alarm for a period from 1 sec. to 24 hrs.
- neviweb130.set_heatcool_setpoint_delta, to set a temperature delta between heating setpoint and cooling setpoint from
  1 to 5°C in auto (heat/cool) mode for TH6xxxWF.
- neviweb130.set_fan_filter_reminder, to set the delay between each fan filter cleaning from 1 to 12 month, for
  TH6xxxWF.
- neviweb130.set_temperature_offset, to adjust temperature sensor from -2 to 2°C with 0.5°C increment, for TH6xxxWF.
- neviweb130.set_aux_heating_source, to select which type of auxiliary heating source is in use for TH6xxxWF.
- neviweb130.set_fan_speed, to set fan speed, on or auto for TH6xxxWF.
- neviweb130.set_switch_temp_alert, to set low temperature alert on / off for MC3100ZB devices.

## Custom services V2
In neviweb130 V2 all custom services still work. Your automations will still work. But now you can use directly the attributes entities
in device page or use directly the attribute entities in your automations like this:
For climate device set_backlight service, V2 have a **select.select.neviweb130_climate_th1124wf_backlight** entity.
you can use it like this:
```yaml
action: select.select_option
data:
  entity_id: select.neviweb130_climate_th1124wf_backlight
  option: "on"
```
To find out the entities name (entity_id) you just need to click on the icon at the left of the attribute entity in device page.
Then click on the configuration gear ⚙️ to see the entity name you can use.

The action you need are specific for each entity type:
- select: select.select_option
- number: number.set_value
- button: button.press
- switch: switch.toggle, switch.turn_on and switch.turn_off

### V2 sensor entities
In V2 you can use the sensor and binary_sensor entities directly. No need to create template sensor for example in energy stat.
All attributes that need to be followed have a dedicated sensor created like this:

ex: Total_kwh_count, **sensor.neviweb130_climate_th1124wf_total_kwh_count**

You can find the entity name the same way as for the above select, number, button, switch.

## Logging for debugging
As the file home-assistant.log is no longer available, we have added a new logger that write all logger data about neviweb130
to a file `neviweb130_log.txt` in your config directory. This file is overwritten each time Ha is restarted. The file is also rotated
each time it reach 2 meg in size. Log rotation have a total of 4 files.

To help debugging, add relevant snippet of this file to any issue you may report.

## Catch Eco Sinope signal for peak period
If you have at least on thermostat or one load controller registered with Éco-Sinopé program, it is now possible to
catch when Neviweb send the signal for pre-heating start period for thermostats or turn_off signal for the load
controller. Seven attributes have been added for thermostats and three for load controller to know that peak period is
coming and how it is managed:

- For thermostats:
  - **eco_status**: set to «off» during normal operation, turn «on» during peak period at the beginning of the
    pre-heating period. this is the attribute to follow to detect a peak start.
  - **eco_setpoint**: set to «off» during normal operation, turn «on» during peak period if device is managed by
    Eco-Sinopé.
  - **eco_optout**: set to «off» during normal operation during peak period, turn «on» if somebody change the setpoint
    during peak period.
  - **eco_power_relative**: set to «off» during normal operation, used to set a minimum temperature compared to setpoint
    where the thermostat will turn on automatically for frost protection.
  - **eco_power_absolute**: set to «off» during normal operation, used to limit the pi_heating_demand level between 1 to
    100% during peak period.
  - **eco_onOff**: set to «off» during normal operation, reported by Wi-Fi thermostats. Usage during peak period
    unknown.
  - **eco_setpoint_status**: set to «off» during normal operation, turn «on» if device setpoint is changed by
    Eco-Sinopé.
  - **eco_setpoint_delta**: set to 0 during normal operation, changed to values between -10 and +10 during peak period.
    For pre-heating the value is positive and for peak period it is a negative value. This is a delta applied to regular
    setpoint. -10 = setpoint reduced by 10°C. +2 = setpoint increased by 2°C.

- For load controller:
  - **eco_status**: set to «off» during normal operation, turn «on» during peak period at the beginning of the
    pre-heating period. this is the attribute to follow to detect a peak start.
  - **eco_onoff**: set to «off» during normal operation, turn «on» during peak period if device is managed by
    Eco-Sinopé. The device is turned off during peak period. Nothing is done during pre-heating period.
  - **eco_optout**: set to «off» during normal operation during peak period, turn «on» if somebody turn on the device
    during peak period.

- For Multi-controller MC3100ZB:
  - **eco_status**: set to «off» during normal operation, turn «on» during peak period at the beginning of the
    pre-heating period. this is the attribute to follow to detect a peak start.
  - **eco_setpoint**: set to «off» during normal operation, no change during peak period if device is managed by
    Eco-Sinopé.
  - **eco_optout**: set to «off» during normal operation, during peak period, turn «on» if somebody change the onoff
    value during peak period.
  - **eco_power_relative**: set to «off» during normal operation, used to set a minimum temperature compared to room
    temperature value where the MC3100ZB will turn on automatically for frost protection.
  - **eco_power_absolute**: set to «off» during normal operation, usage unknown.

It is then possible to make an automation to set all HA devices ready for peak period by following the eco_status
attribute change from «off» to «on».

## Energy statistic
Neviweb returns energy data as three lists of **UTC periods**: the last ~46 hours, the last 31 days and up to the last
24 months. Each record is the energy used in that period so far, and the last daily and monthly records are for the
current (unfinished) day and month. From these lists, the integration adds the following attributes (in kWh):

| Attribute | Meaning |
|---|---|
| `hourly_kwh_count` | Energy used during the current UTC day. Resets at 00:00 UTC (19:00 or 20:00 in Eastern time). |
| `daily_kwh_count` | Energy used during the current UTC month. Resets on the 1st at 00:00 UTC. |
| `monthly_kwh_count` | Energy used during the current UTC year. Resets on January 1 at 00:00 UTC. |
| `total_kwh_count` | Sum of all monthly records returned by Neviweb, so at most the last 24 months. |
| `hourly_kwh` | Energy of the latest hour published by Neviweb. |
| `daily_kwh` | Energy of the current UTC day so far (last daily record). |
| `monthly_kwh` | Energy of the current UTC month so far (last monthly record). |
| `last_energy_stat_update` | Start time (UTC) of the latest hourly record. |

Good to know:
- Statistics are polled from Neviweb about every 30 minutes; the first poll starts about 5 minutes after HA restarts.
  Until then, the attributes above are empty (`None`).
- Neviweb publishes data with a delay of 2 to 3 hours. Check `last_energy_stat_update` to see which hour the data
  covers.
- All periods are in UTC because Neviweb's daily and monthly records are UTC days and months. They can't be converted
  to local days.
- Devices with more than 24 months of data: `total_kwh_count` decreases each month when the oldest month leaves
  Neviweb's window.

### Track energy consumption in HA Energy dashboard
To add a device to the Home Assistant Energy dashboard, create a [Template sensor](https://www.home-assistant.io/integrations/template/)
in configuration.yaml. Use one of the `*_count` attributes with `state_class: total_increasing`; their resets are
handled by Home Assistant. The `availability` line keeps the sensor unavailable until the first poll, so a restart does
not count the whole value again.
```yaml
template:
  - sensor:
      - name: "Basement energy usage"
        unique_id: sensor.basement_energy_usage
        unit_of_measurement: "kWh"
        device_class: energy
        state_class: total_increasing
        availability: >-
          {{ state_attr("climate.neviweb130_th1124zb_basement","hourly_kwh_count") is not none }}
        state: >-
          {{ state_attr("climate.neviweb130_th1124zb_basement","hourly_kwh_count") }}
```
`hourly_kwh_count` is recommended. `total_kwh_count` also works, but on devices with more than 24 months of data its
monthly decrease is counted by Home Assistant as a reset. Don't use `hourly_kwh`, `daily_kwh` or `monthly_kwh` here:
they go up and down, which the Energy dashboard can't use.

Because of Neviweb's delay, the Energy dashboard records consumption when it is polled, so hourly values appear 2 to 3
hours late. Daily totals are correct.

## Localisation
Neviweb130 is now translated in French for the errors and notifications messages. The translation is done automatically based
on your HA configuration for language. Now French and English are supported. Any language can be added by translating
en.json file located in the translations folder into other language.

If you modify translations files you will need to not only reload HA but also restart the HA server to force HA to reload
translations properly.

## Statistic for Sedna flow meter
The same statistics are available for the Sedna valve flow meter, in m³ (cubic metres), which is the unit the Energy
dashboard expects. The periods, polling, delay and limits are the same as for energy above.

| Attribute | Meaning |
|---|---|
| `hourly_flow_count` | Water used during the current UTC day. Resets at 00:00 UTC. |
| `daily_flow_count` | Water used during the current UTC month. Resets on the 1st at 00:00 UTC. |
| `monthly_flow_count` | Water used during the current UTC year. Resets on January 1 at 00:00 UTC. |
| `total_flow_count` | Sum of all monthly records returned by Neviweb, so at most the last 24 months. |
| `hourly_flow` | Water used during the latest hour published by Neviweb. |
| `daily_flow` | Water used during the current UTC day so far. |
| `monthly_flow` | Water used during the current UTC month so far. |
| `last_flow_stat_update` | Start time (UTC) of the latest hourly record. |

### Track water consumption in HA Energy dashboard
Create a [Template sensor](https://www.home-assistant.io/integrations/template/) in configuration.yaml:
```yaml
template:
  - sensor:
      - name: "Sedna Water Flow"
        unique_id: sensor.sedna_water_flow
        unit_of_measurement: "m³"
        device_class: water
        state_class: total_increasing
        availability: >-
          {{ state_attr("valve.neviweb130_valve_water_valve","hourly_flow_count") is not none }}
        state: >-
          {{ state_attr("valve.neviweb130_valve_water_valve","hourly_flow_count") }}
```
As for energy, use a `*_flow_count` attribute, not `hourly_flow`, `daily_flow` or `monthly_flow`.

## Troubleshooting
if you see your device in the log, but it does not appear in entity list you need to add the device model number in the
code. Or you can send the model number to me, so I can add it in the code.

In the log look for lines:
```
[custom_components.neviweb130] Received gateway data: [{'id': 100225, 'identifier': '500b91400001f750', 'name': 'Chargeur auto', 'family': '2506',...
[custom_components.neviweb130] Received signature data: {'signature': {'model': 2506, 'modelCfg': 0, 'softBuildCfg': 0, 'softVersion': {'minor': 9, 'middle': 2, 'major': 1}, 'hardRev': 2, 'protocol': 'sinopcom'}}
```
'family': '2506' and 'model': 2506 is what you need to find the model number of your device. It should be added in
climate.py, light.py, switch.py, sensor.py or valve.py near line 132 to 136 (climate.py) depending on device type. Then restart HA
and your device will be listed in entity list.

If you get a stack trace related to a Neviweb130 component in your home assistant log, you can
[open an issue](https://github.com/claudegel/sinope-130/issues/new/choose)

You can also post in one of those threads to get help:
- https://community.home-assistant.io/t/sinope-line-voltage-thermostats
- https://community.home-assistant.io/t/adding-support-for-sinope-light-switch-and-dimmer

### Turning on Neviweb130 debug messages in `neviweb130_log.txt` file

To have a maximum of information to help you, please provide a snippet of your `neviweb130_log.txt` file. I've added
some debug log messages that could help diagnose the problem.

Add those lines to your `configuration.yaml` file
   ```yaml
   logger:
     default: warning
     logs:
       custom_components.neviweb130: debug
       homeassistant.service: debug
       homeassistant.config_entries: debug
   ```
This will set default log level to warning for all your components, except for Neviweb130 which will display more detailed
messages.

### Turning on Neviweb130-V2 debug log level messages in neviweb130_log.txt file

To change the logging level in V2, go to Settings / Devices & Services. Click on Neviweb130, then select the gear icon, ⚙️ (configuration).
From there, simply choose the desired logging level and clic 'Validate' at the bottom. No restart of HA is required. In the same location,
you also have the option to download your log file (neviweb130_log.txt), should you wish to send it to me to assist with debugging.

### Error messages received from Neviweb
In you log you can get those messages from Neviweb:
- ACCDAYREQMAX: Maximum daily request reached ('daily': 30000)... Reduce polling frequency.
- ACCSESSEXC: To many open session at the same time. This is common if you restart Home Assistant many times and/or you
  also have an open session on Neviweb.
- ACCRATELIMIT: Maximum access rate limit reach when login to Neviweb. Too frequent login. Wait few minute before HA restart.
- DVCACTNSPTD: Device action not supported. Service call is not supported for that specific device.
- DVCATTRNSPTD: Device attribute not supported, The device you have installed have and older firmware and do not support
  some attributes. Wait for firmware update in Neviweb and the error should disappear or file an issue so we can put an
  exception in the code.
- DVCBUSY: Neviweb is performing an update and devices are not available. Try later.
- DVCCOMMTO: Device Communication Timeout: device do not respond fast enough, or you are polling that device too
  frequently.
- DVCERR: Device is rejecting the command. Commande sent contain invalid or undefined attributes.
- DVCNOTSYNC: Device is not in sync with Neviweb. Check your network, router and/or Wi-Fi gateway.
- DVCUNVLB: Device unavailable. Neviweb is unable to connect with specific device, mostly Wi-Fi devices.
- MAINTENANCE: Neviweb access temporary blocked for maintenance... Retry later.
- SVCERR: Service error. Service unavailable. Try later.
- SVCINVREQ: Invalid request sent to Neviweb, service do not exist or malformed request.
- SVCUNAUTH: Bad or malformed service request rejected by Neviweb server.
- USRBADLOGIN: your login and/or password provided in configuration for Neviweb is no good.
- USRSESSEXP: User session expired. Reduce your scan_interval below 10 minutes or your session will be terminated.
- VALINVLD: Invalid value sent to Neviweb.
- ReadTimeout: Request was sent to the device but no answer came back. Network problem.
- TimeoutError: Timeout error detected... Retry later.

If you find other error code, please forward them to me.

### Missing attributes not returned by Neviweb during update

During device update it is possible that some attribute are just dropped by Neviweb even if they are listed as attribute
for a device. During Neviweb130-V2 startup, a notification will be sent to list those missing attributes and there value
will be set to 'not supported'. Please refer to this list and report new missing attributes by opening an issue.

| Devices	| missing attributes |
| --- | --- |
| **TH1123ZB-G2** |	coldLoadPickup, heatLockoutTemp |
| **TH1124ZB-G2** |	coldLoadPickup, heatLockoutTemp |
| **TH6250WF** | backlight |
| **TH1400WF** | auxHeatConfig, pumpProtectDuration |

## Customization

Prerequisites:
- Icons for heat level, battery and leak are now included in the integration and served at `/neviweb130/icons/`.
  There is nothing to copy. Feel free to improve the icons and let me know. (See icon_view2.png)
- Install via HACS the lovelace card: card-mod, mushroom and for stack-in-card.
- Make sure you have at least neviweb130 v4.1.2

Neviweb130 will manage the icon to show depending on heat level for thermostats via the **icon_type** attribute. For
sensors, monitors and valve, battery icon are managed via **battery_icon** attributes based on battery level.
You can retrieve the icon name with template like this example:

Heat level: `{{ state_attr('climate.neviweb130_climate_th1124wf', 'icon_type') }}`

leak detection: `{{ state_attr('sensor.neviweb130_sensor_wl2010', 'icon_type') }}`

battery level: `{{ state_attr('sensor.neviweb130_sensor_wl2010', 'battery_icon') }}`

Those template point directly to `/neviweb130/icons/`

Old style: (Many examples)

![icons](icon_view2.png)

New style based on Mushroom and Tile cards:

![icons](icon_view3.jpg)

(Feel free to improve my icons and let me know.)

Here the code for tile card, mushroom template card and mushroom climate card. Edit your dashboard and add the card.
Then edit the code like this:

- tile card:
```
type: tile
grid_options:
  columns: 12
  rows: 1
entity: climate.neviweb130_climate_th1124wf
name:
  - type: text
    text: Cuisine
  - type: text
    text: Tile card
show_entity_picture: true
vertical: false
features_position: bottom
```
Mushroom template:
```
type: custom:mushroom-template-card
entity: climate.neviweb130_climate_th1124wf
features_position: bottom
primary: |
  Cave (
  {{ state_attr(entity, 'temperature') }}
  °C)
  Mushroom template card
secondary: |
  {{ states(entity) }} – ({{ state_attr(entity, 'hvac_action') }})
  Currently: {{ state_attr(entity, 'current_temperature') }} °C
picture: |
  {{ state_attr(entity, 'icon_type') }}
grid_options:
  columns: 12
  rows: 1
```
- Mushroom Climate:
```
type: custom:mushroom-climate-card
entity: climate.neviweb130_climate_th1124wf
name: th1124wf Mushroom Climate card
hvac_modes: []
fill_container: true
primary_info: name
secondary_info: state
grid_options:
  columns: 12
  rows: 1
tap_action:
  action: more-info
card_mod:
  style:
    mushroom-shape-icon$: |
      .shape {
        background-color: transparent !important;
        background: url("{{ state_attr('climate.neviweb130_climate_th1124wf', 'icon_type') }}");
        background-size: cover;
        background-position: center;
        border-radius: 50%;
      }
    .: |
      ha-state-icon {
        display: none !important;
      }
```
You can group the card in a vertical stack card, stack-in-card.
Since the entity_picture is defined for all thermostats, valve, sensors you can add the devices directly in a vertical stack card.
Icon will be dynamically updated for heat level, battery level etc
```
type: vertical-stack
cards:
  - type: entities
    entities:
      - entity: climate.neviweb130_climate_th1124wf
      - entity: climate.neviweb130_climate_office
      - entity: climate.neviweb130_climate_kitchen
      .....
```

![icons](icon_view4.jpg)

## Customization for leak sensor

Same as above.
For leak detected icon it is the **icon_type** attribute.
For battery level it's the same as above with **battery_icon**.

Icons are available from `neviweb130/icons/`, no need to download. They are installed by HACS at each update.
Copy them in config/www/neviweb130 in your HA.

## Customization for battery level for monitor and valve:

Same as above with attribute **battery_icon**, **leak_icon** and **icon_type**.

# Device hard reset
- Thermostats:
    - Raise the temperature until the display change.
    - Push the two button until CLR appear on the screen.
    - Push once the upper button to get YES on the display.
    - Push both button simultaneously and release immediately. DONE should appear on the screen.
    - The thermostat will restart with factory setup

- thermostats G2:
    - Raise the temperature until the display change.
    - Push and hold the two button until RST appear on the screen.
    - Wait until device restart.

## TO DO
- This custom component will be updated to neviweb130-V2 soon. This imply config_flow, coordinator, attributes entities,
  English/French translation and many more features.
- Improve energy stat polling from Neviweb.
