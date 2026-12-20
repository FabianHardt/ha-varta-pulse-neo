from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from custom_components.varta_pulse_neo_local.modbus import decode

# Registers 1000..1091 as read from a real pulse neo (SoC 0, standby).
REAL_BLOCK = [
    50,
    46,
    54,
    48,
    46,
    54,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    48,
    46,
    48,
    46,
    48,
    46,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    49,
    46,
    53,
    46,
    52,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    13,
    12521,
    27432,
    49,
    50,
    51,
    52,
    53,
    54,
    55,
    56,
    57,
    0,
    1,
    4,
    0,
    0,
    0,
    65402,
    31,
    586,
    0,
    0,
    32768,
    65535,
    6869,
    0,
    64259,
    35974,
    3214,
    42965,
    5000,
    2500,
    0,
    5867,
    0,
    0,
    257,
    1001,
    2500,
    2500,
]

WEB_DATA = {
    "pulse": {
        "procImg": {
            "soh_pct": 97,
            "cycles": 358,
            "pTarget_W": 0,
            "gridVoltage_V": 231,
            "counters": {
                "countActiveMinutes_m": 600,
                "energyCounterAcIn_Ws": 7_200_000,
                "energyCounterHouseIn_Ws": 36_000_000,
            },
        },
        "bmAct": {"modTempAvg_C": 21, "minCellVoltage_mV": 3301},
        "invAct": {"fanSpd_dPct": 125},
    }
}
WEB_ERRORS = {
    "active_errors": [
        {"ERRENUM": "ERR_TEST", "DESCREN": "Test error", "LastSeen": "2026-12-20 12:00:00"}
    ],
    "na_errors": [],
}


def block_with(**overrides: int) -> list[int]:
    block = list(REAL_BLOCK)
    for address, value in overrides.items():
        block[int(address.removeprefix("r")) - 1000] = value & 0xFFFF
    return block


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def mock_modbus():
    data = decode(block_with(r1066=-1500, r1068=55), 0)
    with (
        patch(
            "custom_components.varta_pulse_neo_local.coordinator.read_all",
            AsyncMock(return_value=data),
        ) as coordinator_read,
        patch(
            "custom_components.varta_pulse_neo_local.config_flow.read_all",
            AsyncMock(return_value=data),
        ),
    ):
        yield coordinator_read


@pytest.fixture
def mock_web():
    with (
        patch("custom_components.varta_pulse_neo_local.api.WebApiClient.login", AsyncMock()),
        patch(
            "custom_components.varta_pulse_neo_local.api.WebApiClient.info",
            AsyncMock(return_value={"pulse": {"emsSwVersion": "2.60.6"}}),
        ),
        patch(
            "custom_components.varta_pulse_neo_local.api.WebApiClient.data",
            AsyncMock(return_value=WEB_DATA),
        ),
        patch(
            "custom_components.varta_pulse_neo_local.api.WebApiClient.errors",
            AsyncMock(return_value=WEB_ERRORS),
        ),
    ):
        yield
