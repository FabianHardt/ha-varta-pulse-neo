from custom_components.varta_pulse_neo_local.modbus import decode

from .conftest import REAL_BLOCK, block_with


def test_decode_real_registers():
    data = decode(REAL_BLOCK, 0)
    assert data.ems_version == "2.60.6"
    assert data.software_version == "1.5.4"
    assert data.serial == "123456789"
    assert data.battery_modules == 1
    assert data.state == "standby"
    assert data.capacity == 5860
    assert data.charged_energy == 2_097_018
    assert data.grid_power == -1277
    assert data.grid_frequency == 50.0
    assert data.timestamp == 1_797_796_073
    assert data.available_charge_power == 2500
    assert data.available_discharge_power == 0
    assert data.usable_charge_energy == 5867
    assert data.usable_discharge_energy == 0
    assert data.reactive_power == 0


def test_reactive_power_is_signed():
    assert decode(block_with(r1087=-120), None).reactive_power == -120


def test_charge_and_discharge_split():
    discharging = decode(block_with(r1066=-1500), None)
    assert discharging.active_power == -1500
    assert discharging.charge_power == 0
    assert discharging.discharge_power == 1500

    charging = decode(block_with(r1066=800), None)
    assert charging.charge_power == 800
    assert charging.discharge_power == 0


def test_unknown_state():
    assert decode(block_with(r1065=42), None).state is None
