from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfApparentPower,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfReactivePower,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from pyvartapulseneo import ModbusData, State

from .coordinator import ModbusCoordinator, VartaConfigEntry, WebCoordinator
from .entity import VartaEntity
from .web_sensors import WEB_SENSORS, VartaWebSensorDescription


@dataclass(frozen=True, kw_only=True)
class VartaModbusSensorDescription(SensorEntityDescription):
    value_fn: Callable[[ModbusData], Any]


POWER = {
    "device_class": SensorDeviceClass.POWER,
    "state_class": SensorStateClass.MEASUREMENT,
    "native_unit_of_measurement": UnitOfPower.WATT,
}

MODBUS_SENSORS: tuple[VartaModbusSensorDescription, ...] = (
    VartaModbusSensorDescription(
        key="soc",
        translation_key="soc",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda d: d.soc,
    ),
    VartaModbusSensorDescription(
        key="battery_power",
        translation_key="battery_power",
        **POWER,
        value_fn=lambda d: d.active_power,
    ),
    VartaModbusSensorDescription(
        key="charge_power",
        translation_key="charge_power",
        **POWER,
        value_fn=lambda d: d.charge_power,
    ),
    VartaModbusSensorDescription(
        key="discharge_power",
        translation_key="discharge_power",
        **POWER,
        value_fn=lambda d: d.discharge_power,
    ),
    VartaModbusSensorDescription(
        key="grid_power",
        translation_key="grid_power",
        **POWER,
        value_fn=lambda d: d.grid_power,
    ),
    VartaModbusSensorDescription(
        key="pv_power",
        translation_key="pv_power",
        **POWER,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.pv_power,
    ),
    VartaModbusSensorDescription(
        key="apparent_power",
        translation_key="apparent_power",
        device_class=SensorDeviceClass.APPARENT_POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.apparent_power,
    ),
    VartaModbusSensorDescription(
        key="state",
        translation_key="state",
        device_class=SensorDeviceClass.ENUM,
        options=[state.value for state in State],
        value_fn=lambda d: d.state,
    ),
    VartaModbusSensorDescription(
        key="charged_energy_total",
        translation_key="charged_energy_total",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda d: d.charged_energy,
    ),
    VartaModbusSensorDescription(
        key="usable_discharge_energy",
        translation_key="usable_discharge_energy",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda d: d.usable_discharge_energy,
    ),
    VartaModbusSensorDescription(
        key="usable_charge_energy",
        translation_key="usable_charge_energy",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda d: d.usable_charge_energy,
    ),
    VartaModbusSensorDescription(
        key="available_charge_power",
        translation_key="available_charge_power",
        **POWER,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.available_charge_power,
    ),
    VartaModbusSensorDescription(
        key="available_discharge_power",
        translation_key="available_discharge_power",
        **POWER,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.available_discharge_power,
    ),
    VartaModbusSensorDescription(
        key="reactive_power",
        translation_key="reactive_power",
        device_class=SensorDeviceClass.REACTIVE_POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfReactivePower.VOLT_AMPERE_REACTIVE,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.reactive_power,
    ),
    VartaModbusSensorDescription(
        key="capacity",
        translation_key="capacity",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.capacity,
    ),
    VartaModbusSensorDescription(
        key="grid_frequency",
        translation_key="grid_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.grid_frequency,
    ),
    VartaModbusSensorDescription(
        key="battery_modules",
        translation_key="battery_modules",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.battery_modules,
    ),
    VartaModbusSensorDescription(
        key="error_code",
        translation_key="error_code",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.error_code,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VartaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    async_add_entities(
        VartaModbusSensor(runtime.modbus, entry, description) for description in MODBUS_SENSORS
    )
    if (web := runtime.web) is None:
        return

    added = False

    @callback
    def add_web_sensors() -> None:
        nonlocal added
        if added or web.data is None:
            return
        added = True
        async_add_entities(
            VartaWebSensor(web, entry, description)
            for description in WEB_SENSORS
            if description.exists_fn(web.data)
        )

    entry.async_on_unload(web.async_add_listener(add_web_sensors))
    add_web_sensors()


class VartaModbusSensor(VartaEntity[ModbusCoordinator], SensorEntity):
    entity_description: VartaModbusSensorDescription

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)


class VartaWebSensor(VartaEntity[WebCoordinator], SensorEntity):
    entity_description: VartaWebSensorDescription

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)
