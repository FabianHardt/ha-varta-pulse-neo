"""Sensors read from the web API (`cgi/data`, `cgi/error`)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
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
from pyvartapulseneo import WebData


@dataclass(frozen=True, kw_only=True)
class VartaWebSensorDescription(SensorEntityDescription):
    value_fn: Callable[[WebData], Any]
    attributes_fn: Callable[[WebData], dict[str, Any]] | None = None
    always: bool = False

    def exists_fn(self, data: WebData) -> bool:
        return self.always or self.value_fn(data) is not None


def _field(key: str) -> Callable[[WebData], Any]:
    return lambda data: getattr(data, key)


def _desc(key: str, **kwargs: Any) -> VartaWebSensorDescription:
    return VartaWebSensorDescription(key=key, translation_key=key, value_fn=_field(key), **kwargs)


def _temp(key: str, **kwargs: Any) -> VartaWebSensorDescription:
    return _desc(
        key,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        **kwargs,
    )


def _energy(key: str, **kwargs: Any) -> VartaWebSensorDescription:
    return _desc(
        key,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        **kwargs,
    )


def _voltage(key: str, **kwargs: Any) -> VartaWebSensorDescription:
    return _desc(
        key,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        **kwargs,
    )


def _current(key: str, **kwargs: Any) -> VartaWebSensorDescription:
    return _desc(
        key,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        **kwargs,
    )


def _power(key: str, **kwargs: Any) -> VartaWebSensorDescription:
    return _desc(
        key,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        **kwargs,
    )


def _error_attributes(data: WebData) -> dict[str, Any]:
    return {
        "errors": [
            {"code": e.code, "description": e.description, "since": e.last_seen}
            for e in data.active_errors
        ]
    }


DIAG = {"entity_category": EntityCategory.DIAGNOSTIC}
DIAG_OFF = {"entity_category": EntityCategory.DIAGNOSTIC, "entity_registry_enabled_default": False}

WEB_SENSORS: tuple[VartaWebSensorDescription, ...] = (
    _desc("soh", state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE),
    _desc("cycles", state_class=SensorStateClass.TOTAL_INCREASING),
    _power("target_power", **DIAG_OFF),
    VartaWebSensorDescription(
        key="active_time",
        translation_key="active_time",
        value_fn=_field("active_minutes"),
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        **DIAG,
    ),
    # AC side, i.e. what the house delivered to / received from the battery.
    _energy("charged_energy"),
    _energy("discharged_energy"),
    _energy("battery_charged_energy", **DIAG_OFF),
    _energy("battery_discharged_energy", **DIAG_OFF),
    _energy("grid_import_energy"),
    _energy("grid_export_energy"),
    _energy("pv_energy", entity_registry_enabled_default=False),
    _voltage("grid_voltage"),
    _current("grid_current_l1", **DIAG_OFF),
    _current("grid_current_l2", **DIAG_OFF),
    _current("grid_current_l3", **DIAG_OFF),
    _voltage("battery_voltage", **DIAG),
    _current("battery_current", **DIAG),
    _voltage("cell_voltage_min", suggested_display_precision=3, **DIAG),
    _voltage("cell_voltage_max", suggested_display_precision=3, **DIAG),
    _voltage("cell_voltage_avg", suggested_display_precision=3, **DIAG_OFF),
    _current("max_charge_current", **DIAG_OFF),
    _current("max_discharge_current", **DIAG_OFF),
    _temp("module_temperature"),
    _temp("module_temperature_1", **DIAG_OFF),
    _temp("module_temperature_2", **DIAG_OFF),
    _temp("ambient_temperature", **DIAG),
    _temp("inverter_temperature", **DIAG),
    _temp("charger_temperature", **DIAG_OFF),
    _temp("ems_temperature", **DIAG_OFF),
    _power("max_charge_power", **DIAG_OFF),
    _power("max_discharge_power", **DIAG_OFF),
    _desc(
        "fan_speed",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        **DIAG,
    ),
    VartaWebSensorDescription(
        key="active_errors",
        translation_key="active_errors",
        value_fn=lambda data: len(data.active_errors),
        attributes_fn=_error_attributes,
        state_class=SensorStateClass.MEASUREMENT,
        always=True,
        **DIAG,
    ),
)
