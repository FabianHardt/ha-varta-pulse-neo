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
  grid power, state, grid frequency, installed capacity, charged energy counter
- With web interface credentials (every 60 s): state of health, charge cycles, operating time,
  energy counters (charged / discharged on the AC side and at the battery, grid import / export),
  grid voltage and currents, battery voltage and current, cell voltages, module, ambient, inverter
  and EMS temperatures, fan speed, power limits, active errors (with details as attributes)
- Energy-dashboard ready: power and energy sensors carry the right device and state classes
- Diagnostics download (credentials redacted)

## Installation

### HACS

1. HACS → ⋮ → Custom repositories → add `https://github.com/FabianHardt/ha-varta-pulse-neo`, type *Integration*.
2. Install **VARTA pulse neo** and restart Home Assistant.

### Manual

Copy `custom_components/varta_pulse_neo` into your `config/custom_components/` folder and restart.

## Setup

Settings → Devices & services → Add integration → **VARTA pulse neo**.

| Field | Default | Notes |
|---|---|---|
| Host | | IP address of the battery (give it a fixed address in your router) |
| Port | 502 | Modbus TCP |
| Modbus unit ID | 1 | |
| Username / password | empty | Optional: the customer login of the battery's web interface (`https://<ip>`). Enables the extra sensors. |

The Modbus polling interval can be changed in the integration's options.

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
| 1102 | uint16 | PV power in W (only with an external PV sensor) |

Register addresses were collected from community sources and verified against a real device.
The VARTA Modbus specification itself is not part of this repository.

### Web interface

`cgi/info` (no login) provides firmware versions; `cgi/data` and `cgi/error` (login) provide the
extended values. The device uses a self-signed certificate, so certificate verification is disabled
for this connection only.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

## License

MIT, see [LICENSE](LICENSE). The integration icon is an original drawing and also MIT licensed.
