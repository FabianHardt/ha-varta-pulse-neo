from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import ModbusCoordinator, VartaConfigEntry, WebCoordinator


def device_info(entry: VartaConfigEntry) -> DeviceInfo:
    data = entry.runtime_data.modbus.data
    pulse = entry.runtime_data.info.get("pulse", {})
    return DeviceInfo(
        identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
        manufacturer=MANUFACTURER,
        model=MODEL,
        serial_number=data.serial,
        sw_version=pulse.get("emsSwVersion") or data.ems_version,
        configuration_url=f"https://{entry.data['host']}",
    )


class VartaEntity[CoordinatorT: ModbusCoordinator | WebCoordinator](
    CoordinatorEntity[CoordinatorT]
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CoordinatorT,
        entry: VartaConfigEntry,
        description: EntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_device_info = device_info(entry)
