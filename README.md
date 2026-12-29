# VARTA pulse neo for Home Assistant

Unofficial Home Assistant integration for the **VARTA pulse neo** home battery. It reads the battery
locally over Modbus TCP and, optionally, over the JSON API of its web interface. Everything is read-only:
the integration never writes to the battery.

> This project is not affiliated with, endorsed by or supported by VARTA AG or VARTA Storage GmbH.
> "VARTA" and "pulse neo" are trademarks of their respective owners and are used here only to
> describe which device the integration works with.

## Features

- Set up from the UI, one device per battery (identified by its serial number)
- Fast Modbus values (default every 10 s): state of charge, battery power, charge and discharge power,
  grid power, state, grid frequency, installed capacity, usable energy and free capacity, available
  charge and discharge power, charged energy counter
- With web interface credentials (every 60 s): state of health, charge cycles, operating time,
  energy counters (charged / discharged on the AC side and at the battery, grid import / export),
  grid voltage and currents, battery voltage and current, cell voltages, module, ambient, inverter
  and EMS temperatures, fan speed, power limits, active errors (with details as attributes)
- The web interface is optional at runtime: if it is down or rejects the login when Home Assistant
  starts, the Modbus sensors run anyway; the web sensors are added once it answers, and a rejected
  login asks for new credentials
- Energy-dashboard ready: power and energy sensors carry the right device and state classes
- Energy counters are guarded: a reading that goes backwards (the EMS briefly reports 0 while it
  restarts) or jumps by more than 10 kW worth of energy is ignored, so it does not show up as a meter
  reset in the statistics. A new baseline is accepted after 10 plausible readings in a row.
- Settings → Devices & services → VARTA pulse neo → ⋮ → *Reconfigure* changes host, port, unit ID
  or login, for example after the battery got a new IP address; the serial number is checked
- Diagnostics download (credentials redacted)

## Installation

### HACS

1. Open HACS, search for **VARTA pulse neo** and download it.
2. Restart Home Assistant.

If it does not show up yet, add `https://github.com/FabianHardt/ha-varta-pulse-neo` under
HACS → ⋮ → Custom repositories, type *Integration*.

### Manual

Copy `custom_components/varta_pulse_neo_local` into your `config/custom_components/` folder and restart.

## Setup

Settings → Devices & services → Add integration → **VARTA pulse neo**.

| Field | Default | Notes |
|---|---|---|
| Host | | IP address of the battery (give it a fixed address in your router) |
| Port | 502 | Modbus TCP |
| Modbus unit ID | 1 | |
| Username / password | empty | Optional: the customer login of the battery's web interface (`https://<ip>`). Enables the extra sensors. |

Modbus is polled every 10 s, the web interface every 60 s. Since 0.4.0 the interval is fixed, as Home
Assistant requires for its integrations; a value set in the options of an older version is ignored.

### Upgrading from 0.1.x

0.2.0 renamed the integration domain from `varta_pulse_neo` to `varta_pulse_neo_local` to avoid a clash
with another community integration of the same name. Update via HACS, restart, delete the old
*VARTA pulse neo* entry (it shows as not loaded) and add the integration again. Entity IDs can be
renamed back to the old ones afterwards to keep dashboards and history.

## Data sources

### Modbus TCP (holding registers, unit 1)

| Register | Type | Meaning |
|---|---|---|
| 1000 / 1017 / 1034 | string (17) | EMS / ENS / software version |
| 1051 | uint16 | Register table version |
| 1052 | uint32, low word first | Device time (Unix timestamp) |
| 1054 | string (10) | Serial number |
| 1064 | uint16 | Number of battery modules |
| 1065 | uint16 | State: 0 busy, 1 run, 2 charge, 3 discharge, 4 standby, 5 error, 6 passive, 7 island, 8 deep sleep, 99 shutdown, 100 off |
| 1066 | int16 | Battery active power in W (positive = charging) |
| 1067 | int16 | Apparent power in VA |
| 1068 | uint16 | State of charge in % |
| 1069 | uint32, low word first | Charged energy counter (AC side) in Wh |
| 1071 | uint16 | Installed capacity in 10 Wh |
| 1072 | uint16 | Error code |
| 1078 | int16 | Grid power in W (negative = import) |
| 1082 | uint16 | Grid frequency in 0.01 Hz |
| 1083 / 1084 | uint16 | Available AC charge / discharge power in W |
| 1085 / 1086 | uint16 | Usable energy for charging / discharging in Wh |
| 1087 | int16 | Reactive power in var |
| 1102 | uint16 | PV power in W (only with an external PV sensor) |

Register addresses follow VARTA's public Modbus TCP documentation (table version 13) plus the
community-known error code register 1072, and were verified against a real device. The VARTA
specification itself is not part of this repository. The scale factor registers 2066–2086 read 0 on
the pulse neo and are not applied. The integration never writes to the device.

### Web interface

`cgi/info` (no login) provides firmware versions; `cgi/data` and `cgi/error` (login) provide the
extended values. The device uses a self-signed certificate, so certificate verification is disabled
for this connection only.

## Development

Since 0.3.0 the device communication lives in the separate library
[pyvartapulseneo](https://github.com/FabianHardt/pyvartapulseneo) (on PyPI); Home Assistant installs it
automatically.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

## License

MIT, see [LICENSE](LICENSE). The integration icon is an original drawing and also MIT licensed.
