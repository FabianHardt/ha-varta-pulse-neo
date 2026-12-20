"""Sensors read from the web API (`cgi/data`, `cgi/error`)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)

PULSE = ("data", "pulse")
COUNTERS = (*PULSE, "procImg", "counters")


def _get(data: dict[str, Any] | None, path: tuple[str, ...]) -> Any:
    value: Any = data
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


@dataclass(frozen=True, kw_only=True)
class VartaWebSensorDescription(SensorEntityDescription):
    path: tuple[str, ...] = ()
    divisor: float = 1
    value_override: Callable[[dict[str, Any]], Any] | None = None
    attributes_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    exists_fn: Callable[[dict[str, Any] | None], bool] = field(default=None)  # type: ignore[assignment]
    value_fn: Callable[[dict[str, Any] | None], Any] = field(default=None)  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.value_fn is None:
            object.__setattr__(self, "value_fn", self._value)
        if self.exists_fn is None:
            object.__setattr__(
                self,
                "exists_fn",
                lambda data: self.value_override is not None or _get(data, self.path) is not None,
            )

    def _value(self, data: dict[str, Any] | None) -> Any:
        if self.value_override is not None:
            return self.value_override(data or {})
        raw = _get(data, self.path)
        if raw is None or not isinstance(raw, (int, float)):
            return raw
        return raw / self.divisor if self.divisor != 1 else raw


def _temp(key: str, path: tuple[str, ...], **kwargs: Any) -> VartaWebSensorDescription:
    return VartaWebSensorDescription(
        key=key,
        translation_key=key,
        path=path,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        **kwargs,
    )


def _energy(key: str, counter: str, **kwargs: Any) -> VartaWebSensorDescription:
    return VartaWebSensorDescription(
        key=key,
        translation_key=key,
        path=(*COUNTERS, counter),
        divisor=3600,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        **kwargs,
    )


def _voltage(
    key: str, path: tuple[str, ...], divisor: float, **kwargs: Any
) -> VartaWebSensorDescription:
    return VartaWebSensorDescription(
        key=key,
        translation_key=key,
        path=path,
        divisor=divisor,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        **kwargs,
    )


def _current(
    key: str, path: tuple[str, ...], divisor: float, **kwargs: Any
) -> VartaWebSensorDescription:
    return VartaWebSensorDescription(
        key=key,
        translation_key=key,
        path=path,
        divisor=divisor,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        **kwargs,
    )


def _error_attributes(data: dict[str, Any]) -> dict[str, Any]:
    errors = _get(data, ("errors", "active_errors"))
    if not isinstance(errors, list):
        return {}
    return {
        "errors": [
            {"code": e.get("ERRENUM"), "description": e.get("DESCREN"), "since": e.get("LastSeen")}
            for e in errors
            if isinstance(e, dict)
        ]
    }


def _active_errors(data: dict[str, Any]) -> int:
    errors = _get(data, ("errors", "active_errors"))
    if isinstance(errors, (list, dict)):
        return len(errors)
    return 0


DIAG = {"entity_category": EntityCategory.DIAGNOSTIC}
DIAG_OFF = {"entity_category": EntityCategory.DIAGNOSTIC, "entity_registry_enabled_default": False}

WEB_SENSORS: tuple[VartaWebSensorDescription, ...] = (
    VartaWebSensorDescription(
        key="soh",
        translation_key="soh",
        path=(*PULSE, "procImg", "soh_pct"),
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
    ),
    VartaWebSensorDescription(
        key="cycles",
        translation_key="cycles",
        path=(*PULSE, "procImg", "cycles"),
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    VartaWebSensorDescription(
        key="target_power",
        translation_key="target_power",
        path=(*PULSE, "procImg", "pTarget_W"),
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        **DIAG_OFF,
    ),
    VartaWebSensorDescription(
        key="active_time",
        translation_key="active_time",
        path=(*COUNTERS, "countActiveMinutes_m"),
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        **DIAG,
    ),
    # AC side, i.e. what the house delivered to / received from the battery.
    _energy("charged_energy", "energyCounterAcIn_Ws"),
    _energy("discharged_energy", "energyCounterAcOut_Ws"),
    _energy("battery_charged_energy", "energyCounterBattIn_Ws", **DIAG_OFF),
    _energy("battery_discharged_energy", "energyCounterBattOut_Ws", **DIAG_OFF),
    _energy("grid_import_energy", "energyCounterHouseIn_Ws"),
    _energy("grid_export_energy", "energyCounterHouseOut_Ws"),
    _energy("pv_energy", "energyCounterPvOut_Ws", entity_registry_enabled_default=False),
    _voltage("grid_voltage", (*PULSE, "procImg", "gridVoltage_V"), 1),
    _current("grid_current_l1", (*PULSE, "emeterAct", "iL1ActiveGrid_cA"), 100, **DIAG_OFF),
    _current("grid_current_l2", (*PULSE, "emeterAct", "iL2ActiveGrid_cA"), 100, **DIAG_OFF),
    _current("grid_current_l3", (*PULSE, "emeterAct", "iL3ActiveGrid_cA"), 100, **DIAG_OFF),
    _voltage("battery_voltage", (*PULSE, "bmAct", "batteryVoltage_cV"), 100, **DIAG),
    _current("battery_current", (*PULSE, "bmAct", "batteryCurrent_dA"), 10, **DIAG),
    _voltage(
        "cell_voltage_min",
        (*PULSE, "bmAct", "minCellVoltage_mV"),
        1000,
        suggested_display_precision=3,
        **DIAG,
    ),
    _voltage(
        "cell_voltage_max",
        (*PULSE, "bmAct", "maxCellVoltage_mV"),
        1000,
        suggested_display_precision=3,
        **DIAG,
    ),
    _voltage(
        "cell_voltage_avg",
        (*PULSE, "bmAct", "avgCellVoltage_mV"),
        1000,
        suggested_display_precision=3,
        **DIAG_OFF,
    ),
    _current("max_charge_current", (*PULSE, "bmAct", "maxChargeCurrent_A"), 1, **DIAG_OFF),
    _current("max_discharge_current", (*PULSE, "bmAct", "maxDischargeCurrent_A"), 1, **DIAG_OFF),
    _temp("module_temperature", (*PULSE, "bmAct", "modTempAvg_C")),
    _temp("module_temperature_1", (*PULSE, "bmAct", "modTemp1_C"), **DIAG_OFF),
    _temp("module_temperature_2", (*PULSE, "bmAct", "modTemp2_C"), **DIAG_OFF),
    _temp("ambient_temperature", (*PULSE, "invAct", "tempAmbient_C"), **DIAG),
    _temp("inverter_temperature", (*PULSE, "invAct", "tempIgbtHb_C"), **DIAG),
    _temp("charger_temperature", (*PULSE, "dcdcAct", "tempElectronic_C"), **DIAG_OFF),
    VartaWebSensorDescription(
        key="ems_temperature",
        translation_key="ems_temperature",
        path=(*PULSE, "tempEms_dC"),
        divisor=10,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        **DIAG_OFF,
    ),
    VartaWebSensorDescription(
        key="max_charge_power",
        translation_key="max_charge_power",
        path=(*PULSE, "procImg", "maxChargePower_W"),
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        **DIAG_OFF,
    ),
    VartaWebSensorDescription(
        key="max_discharge_power",
        translation_key="max_discharge_power",
        path=(*PULSE, "procImg", "maxDischargePower_W"),
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        **DIAG_OFF,
    ),
    VartaWebSensorDescription(
        key="fan_speed",
        translation_key="fan_speed",
        path=(*PULSE, "invAct", "fanSpd_dPct"),
        divisor=10,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        **DIAG,
    ),
    VartaWebSensorDescription(
        key="active_errors",
        translation_key="active_errors",
        value_override=_active_errors,
        attributes_fn=_error_attributes,
        state_class=SensorStateClass.MEASUREMENT,
        **DIAG,
    ),
)
