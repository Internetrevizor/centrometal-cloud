# Centrometal Cloud for Home Assistant

![Version](https://img.shields.io/badge/version-1.3.7-blue.svg)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.11%2B-blue.svg)
![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)

A Home Assistant integration for Centrometal boilers connected to the Centrometal web portal ([web-boiler.com](https://www.web-boiler.com)) through the CM WiFi-Box or the controller's built-in WiFi. It reads the boiler over the portal's HTTP API and realtime channel, and turns the boiler, its heating circuits and its settings on, off or to a new value.

To run a PelTec II Lambda without the cloud, see the companion project [Centrometal Local MQTT Protocol](https://github.com/Internetrevizor/centrometal-local-mqtt).

**Tested on:** PelTec II Lambda, firmware v3.03dL, hydraulic scheme 43 (buffer + K1 DHW), and PelTec-lambda 36, firmware v2.87_30L, configuration 4 (buffer).

## Supported boilers

| Boiler | Portal type | Boiler on/off | Heating circuits on/off | Editable settings | Tested by the maintainer |
|---|---|---|---|---|---|
| PelTec II (Lambda) | `peltec2` | yes | yes | yes | **yes** |
| PelTec | `peltec` | yes | yes | yes | **yes**: readings, on/off, a setting |
| PelTec Compact | `compact` | yes (since 1.0.4) | yes | yes | no |
| CM Pelet-set | `cmpelet` | yes | yes | yes | no |
| BioTec (incl. BioTec-L) | `biotec` | no | yes | yes | no |
| BioTec-Plus / Morvan GMX EASY | `biopl` | yes, plus Pellet Mode | yes | yes | no |

Editable settings are the temperature rows the portal lets the account change. A boiler of a type not listed here still gets every parameter the portal sends, as a disabled diagnostic sensor. Reports from owners of untested boilers are welcome.

## PelTec II

PelTec II entities are created from a strict allowlist verified against an authenticated portal HTTP and WebSocket capture. Raw, hidden, duplicated, or unverified controller fields are not created as Home Assistant entities.

Editable settings are written with the portal's own command, and Home Assistant refuses a value outside the range the controller reports for that setting. Each setting keeps the resolution the portal gives it: whole degrees for the boiler and buffer rows, tenths for the DHW rows. The portal does not always send every setting, so the integration asks the controller for any setting the portal left out, with the portal's own read command, at startup and then at most once an hour while one is still missing. Until the answer arrives a setting shows the last value Home Assistant saw before a restart, with a `Restored: true` attribute. A setting whose range has not been reported yet is shown but cannot be changed.

A change made from Home Assistant is finished only when the controller reports the new value (it waits up to 15 seconds). A value the controller already reports is not written again, and one setting accepts at most six changes in ten minutes, so an automation stuck in a loop cannot wear out the controller's memory.

**Boiler schedule (read-only calendar).** The controller holds three weekly tables of boiler operating times (Table 1–3, up to five windows a day) and a "Boiler schedule" selector (Off or one of the tables). The integration reads them the way the portal does, after setup and then every six hours, and shows them as a calendar entity, **Boiler Schedule**: its events are the windows of the active table, and with the selector on Off it has none. The attributes give the active table and every table day by day. The tables are changed on the boiler or on the portal; the calendar does not change them.

The integration does not create weather or notification entities. The portal's weather forecast is the portal's, for the installation's location, not a reading of the boiler; weather groups from the parameter-list response are discarded.

Exposed PelTec II data includes:

- Boiler power and operating state
- Portal-visible temperatures with invalid-value filtering
- Heating-circuit enabled state, pump demand, pump state, target temperatures, and measured temperatures
- Pump, fan, heater, flame, vacuum, fuel-level, lambda, and Wi-Fi states where the portal meaning is confirmed. Fan speed itself is not exposed: this controller does not publish it to the portal, and an entity for it could only show a frozen zero. A pump reported both by the boiler and by its heating circuit produces one entity, not two.
- Photocell resistance, 4-way mixing-valve position, feeder-screw activity, turbulator-cleaner activity, and burner-grate position
- The hydraulic configuration by its scheme number and contents, as in the boiler manual; the pump relays P1–P4 are named after what they drive in that scheme, and buffer and DHW entities exist only where the scheme has them
- Operation stage texts that follow the controller manual's stage table (see [PARAMETERS.md](PARAMETERS.md#boiler-state) for the exact strings)
- Descriptive attributes for temporary shutdown marks and operation-stage groups
- Working counters, including corrected total/active boiler runtime labels
- Portal temperature settings, editable from Home Assistant when the account may change them, bounded by the controller's own minimum and maximum; read-only rows keep a plain sensor. Plus the K1 circuit switch
- Controller configuration, product, software version, active file, and event history
- Cloud/WebSocket connectivity and the decoded external-start input

The Lambda Probe entity is created even when the controller omits the reading while the boiler is not firing. Any finite numeric value supplied by the controller, including idle values such as `25.5`, is displayed; a later live combustion value updates normally without reloading the integration. The Wi-Fi signal entity follows the controller display: nonzero values are shown in dB, while portal value `0` represents the unavailable `---dB` state and recovers automatically when RSSI is reported.

The other families use the mappings of the original project; see [Supported boilers](#supported-boilers).

## PelTec and PelTec-lambda (first generation)

From the controller manual ("Technical instructions using of REGULATION hot water boiler PelTec / PelTec-lambda"), checked against the diagnostics of a PelTec-lambda 36 (v2.87_30L):

- **Confirmed on that boiler**, over three days and eight burns: the readings follow the boiler through every stage; switched on from Home Assistant, the boiler reported the command in under two seconds, and it was switched off from Home Assistant as well; the buffer tank temperature set from Home Assistant was reported back by the controller in 1.3 seconds and kept. The heating circuit switches were not tried: the boiler has none.
- **Boiler State** with the texts of the PelTec II: the manual's table of operation phases (13.4, page 72) lists the same stages, see [PARAMETERS.md](PARAMETERS.md#boiler-state). A stage that table does not list (`S3-1`, `S7-3`, …) gets the PelTec II text as well.
- A temperature of **-55** is shown as unknown, also on a PelTec Compact: the boiler reports it for a sensor that is not connected.
- The burner grate and the mixing valve are named after what three days of that boiler's history show: **Burner Grate Opening**, **Closing** and **At Rest** (`B_REO`, `B_REC`, `B_bup`) and **Mixing Valve Opening** and **Closing** (`B_MPO`, `B_MPC`). On a PelTec II the first three are the DHW recirculation and the buffer's heat request, and they carried those names here too.
- **Mixing Valve** is the valve's position in %; the 200.1 the boiler sends for forty seconds at each start is unknown. **Output Bitmask** (`B_Out1`) shows the hexadecimal mask the boiler sends.
- **Pellet Level** is unavailable while it reads 0 and the boiler does not have the fuel level option: that 0 is not an empty tank.
- The settings are numbered one lower than on a PelTec II (the buffer tank temperature is 66, not 67), so their icons follow the titles.
- The boiler schedule is not shown: this controller keeps three on and three off times a day, not the layout of the PelTec II.
- The error and warning codes the boiler reports (`E36`, …) are named after the manual ("E36 Communication error with WiFi", pages 46–49). They stay disabled diagnostic sensors, as on a BioTec-L.

## BioTec-L

From the controller manual ("Technical instructions REGULATION BioTec-L"), checked against the diagnostics of a BioTec-L (v2.47aL):

- **Boiler State** with the BioTec-L operation phases (pages 60–62), which are not the PelTec II stages: see [PARAMETERS.md](PARAMETERS.md#boiler-state-biotec-l).
- A temperature of **-55** is shown as unknown: the portal sends it for a sensor the controller does not read, and the controller's own screen shows "-" there.
- `B_Tpov1` is the **Return Temperature** (sensor S7, "Return flow sensor", boiler manual page 32); up to 1.2.0 it was named "Mixer Temperature", here and on the BioTec-Plus.
- The error, warning and information codes the boiler reports (`W11`, `W12`, …) are named after the manual ("W11 Out of fuel"). They stay disabled diagnostic sensors until it is known what their value says.

## Cm Pelet-set

From the controller manual "Technical instructions CONTROLLER - CPREG-Touch":

- **Boiler State** with the burner working stages (page 49): see [PARAMETERS.md](PARAMETERS.md#boiler-state-cm-pelet-set). A stage the manual does not list in that form ("M-1") is shown as "Unknown (M-1)" rather than guessed.
- **Setup** keeps the configuration marking ("A.7.2") and spells it out in its attributes (pages 50–51): how the boiler is connected, the DHW and the heating circuits with a mixing valve.
- A temperature of **-55** is unknown, and the error and warning codes are named after the manual (pages 95–105), as on a BioTec-L.

## BioTec-Plus

Besides the common mappings, a BioTec-Plus (also sold as Morvan GMX EASY) gets:

- **Tank Level** (`B_razina`: Empty / Reserve / Full) and **Fuel Level** (`B_razP`, %). The controller can report them only after setup; until it does, both entities are unavailable rather than showing a made-up value.
- A **Pellet Mode** button that switches the boiler from wood to pellets. There is no remote command back to wood.
- A temperature of **-55** is unknown, as on a BioTec-L: the boiler reports it for a sensor it does not read.

All three come from the AndroFlo BioTec-Plus fork, where they were confirmed on a real boiler. They are not tested by the maintainer here.

## Installation

### HACS (recommended)

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Internetrevizor&repository=centrometal-cloud&category=integration)

1. In Home Assistant, open **HACS**, search for **Centrometal Cloud** and **Download** it (or use the button above).
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration** and select **Centrometal Cloud**.

### Manual installation

1. Download the latest release from the [releases page](https://github.com/Internetrevizor/centrometal-cloud/releases) (*Source code (zip)*).
2. Copy the `custom_components/centrometal_cloud` folder from the archive into `config/custom_components/`.
3. Restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and select **Centrometal Cloud**.

### Coming from hass-centrometal-boiler

This integration replaces [Internetrevizor/hass-centrometal-boiler](https://github.com/Internetrevizor/hass-centrometal-boiler). Entity names are the same, so the entity IDs and their history carry over if the old integration is removed first (the connection sensor is the exception: it is now `binary_sensor.<device>_system_connection`):

1. Remove the old integration (**Settings → Devices & services → Centrometal Boiler System → Delete**), then its `custom_components/centrometal_boiler` folder, and restart.
2. Install this one and add it with the same account.

Areas, renamed entities and other customisations made on the old entities have to be set again.

## Updating

- **HACS:** open **HACS**, select **Centrometal Cloud** and install the update (if it does not show yet, **⋮ → Update information**), then restart Home Assistant.
- **Manual:** replace the `config/custom_components/centrometal_cloud` folder with the one from the new release, then restart Home Assistant.

Read the [changelog](CHANGELOG.md) first: when a release changes a state text, automations comparing that text need the new one.

## Configuration

Configuration is through the Home Assistant UI. Enter the Centrometal account e-mail, password, and optional name prefix.

Each boiler is a device named after its product ("PelTec II Lambda"), after the optional prefix and, on an account with several boilers, the serial number. Home Assistant puts the device name in front of every entity name ("PelTec II Lambda Boiler Temperature") and builds the entity IDs from both (`sensor.peltec_ii_lambda_boiler_temperature`). To shorten or change the names, rename the device: Home Assistant offers to rename its entities with it.

The integration options (**Configure**) control the HTTP refresh and reconnect timing.

How often a value changes in Home Assistant depends on the boiler. Between two refreshes (240 s by default) the portal passes on only what the boiler sends by itself, which on a PelTec II is a step of 1 °C in the boiler temperature, 2 °C in the return, 3 °C in the flue gas, about 1 % in the lambda probe, and every change of the stage, pumps, fan and feeder. The lower buffer sensor, the DHW tank and the outside temperature come only with a refresh, and a change smaller than the step shows only at the next refresh: the return can go from 47 °C to 45 °C. These steps were measured on one PelTec II Lambda through its WiFi module; a refresh more often than every 60 s gives nothing, as the integration checks once a minute.

There are no weather switches. The setup and options screens are available in English, French, German and Romanian; entity names stay in English.

When the integration stops creating an entity, its registry entry is removed on the next start. The cleanup is skipped for any boiler whose parameter snapshot looks incomplete, so an outage on the Centrometal side cannot delete working entities.

## "Last updated"

The `Last updated` attribute is the time the reading itself last changed, not the time of the last poll. The portal re-reports every parameter on every poll with a fresh timestamp even when the value is identical, so using that would show the same number on every entity and say nothing.

## Diagnostics

The Home Assistant diagnostics download includes the current parsed boiler data with credentials and location fields redacted, the integration options, plus the connection health used to decide entity availability (websocket state, age of the last realtime message, time since the last successful HTTP refresh).

## Debug logging

```yaml
logger:
  default: info
  logs:
    custom_components.centrometal_cloud: debug
```

## TLS

HTTPS and WebSocket certificate verification is always enabled and cannot be turned off.

Under Home Assistant the integration reuses core's own shared SSL context, which is built from `certifi` (or from `REQUESTS_CA_BUNDLE` when one is configured) once per process. Outside Home Assistant the client falls back to its own `certifi`-based context, and to the interpreter's default trust store if `certifi` is not installed.

## Credits

Based on [9a4gl/hass-centrometal-boiler](https://github.com/9a4gl/hass-centrometal-boiler) by Tihomir Heidelberg and contributors (Apache License 2.0), rewritten since: portal client, PelTec II decoding, hydraulic schemes, editable settings and the test suite. See [NOTICE](NOTICE).

Also from the community: the BioTec-Plus Pellet Mode button, tank level handling and the idea of testing against a fake Centrometal cloud from [AndroFlo/hass-centrometal-boiler](https://github.com/AndroFlo/hass-centrometal-boiler); the estimated pellet percentage from ULazdins; the product-name prefix option from TheCarpetMerchant and mgcd-jed.

## License

Apache License 2.0. This is an independent community project and is not affiliated with Centrometal d.o.o.
