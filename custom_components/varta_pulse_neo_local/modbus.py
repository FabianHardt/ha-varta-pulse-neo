"""Minimal async Modbus TCP client and register decoding for the VARTA pulse neo."""

from __future__ import annotations

import asyncio
import struct
from dataclasses import dataclass

READ_HOLDING_REGISTERS = 3

BLOCK_START = 1000
BLOCK_COUNT = 92  # 1000..1091
PV_REGISTER = 1102

STATES = {
    0: "busy",
    1: "run",
    2: "charge",
    3: "discharge",
    4: "standby",
    5: "error",
    6: "passive",
    7: "islanding",
    8: "deep_sleep",
    99: "shutdown",
    100: "off",
}


class ModbusError(Exception):
    """Raised when the device cannot be read."""


class ModbusClient:
    """Reads holding registers over one persistent TCP connection."""

    def __init__(self, host: str, port: int, unit_id: int, timeout: float = 5) -> None:
        self._host = host
        self._port = port
        self._unit_id = unit_id
        self._timeout = timeout
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._tid = 0
        self._lock = asyncio.Lock()

    async def close(self) -> None:
        if self._writer is not None:
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except OSError:
                pass
        self._reader = self._writer = None

    async def read_registers(self, address: int, count: int) -> list[int]:
        async with self._lock:
            try:
                return await asyncio.wait_for(self._read(address, count), self._timeout)
            except (TimeoutError, OSError, asyncio.IncompleteReadError) as err:
                await self.close()
                raise ModbusError(f"Reading {address}+{count} failed: {err!r}") from err

    async def _read(self, address: int, count: int) -> list[int]:
        if self._writer is None:
            self._reader, self._writer = await asyncio.open_connection(self._host, self._port)
        assert self._reader is not None
        self._tid = (self._tid + 1) % 0x10000
        self._writer.write(
            struct.pack(
                ">HHHBBHH",
                self._tid,
                0,
                6,
                self._unit_id,
                READ_HOLDING_REGISTERS,
                address,
                count,
            )
        )
        await self._writer.drain()
        tid, _, length, _ = struct.unpack(">HHHB", await self._reader.readexactly(7))
        pdu = await self._reader.readexactly(length - 1)
        if tid != self._tid:
            # A late answer to a timed-out request: the stream is out of sync, reconnect.
            await self.close()
            raise ModbusError(f"Unexpected transaction id {tid}")
        if pdu[0] & 0x80:
            raise ModbusError(f"Device returned exception code {pdu[1]}")
        values = struct.unpack(f">{pdu[1] // 2}H", pdu[2 : 2 + pdu[1]])
        return list(values)


def _int16(value: int) -> int:
    return value - 0x10000 if value & 0x8000 else value


def _uint32_low_first(low: int, high: int) -> int:
    return (high << 16) | low


def _string(registers: list[int]) -> str:
    # The pulse neo stores one ASCII character per register.
    chars = []
    for reg in registers:
        for byte in (reg >> 8, reg & 0xFF):
            if 32 <= byte < 127:
                chars.append(chr(byte))
    return "".join(chars).strip()


@dataclass(frozen=True, slots=True)
class ModbusData:
    """Decoded values of one polling cycle."""

    ems_version: str
    ens_version: str
    software_version: str
    table_version: int
    timestamp: int
    serial: str
    battery_modules: int
    state: str | None
    active_power: int
    apparent_power: int
    soc: int
    charged_energy: int
    capacity: int
    error_code: int
    grid_power: int
    grid_frequency: float
    available_charge_power: int
    available_discharge_power: int
    usable_charge_energy: int
    usable_discharge_energy: int
    reactive_power: int
    pv_power: int | None

    @property
    def charge_power(self) -> int:
        return max(self.active_power, 0)

    @property
    def discharge_power(self) -> int:
        return max(-self.active_power, 0)


def decode(block: list[int], pv: int | None) -> ModbusData:
    """Decode registers BLOCK_START.. of one read."""

    def r(address: int) -> int:
        return block[address - BLOCK_START]

    def regs(address: int, count: int) -> list[int]:
        return block[address - BLOCK_START : address - BLOCK_START + count]

    return ModbusData(
        ems_version=_string(regs(1000, 17)),
        ens_version=_string(regs(1017, 17)),
        software_version=_string(regs(1034, 17)),
        table_version=r(1051),
        timestamp=_uint32_low_first(r(1052), r(1053)),
        serial=_string(regs(1054, 10)),
        battery_modules=r(1064),
        state=STATES.get(r(1065)),
        active_power=_int16(r(1066)),
        apparent_power=_int16(r(1067)),
        soc=r(1068),
        charged_energy=_uint32_low_first(r(1069), r(1070)),
        capacity=r(1071) * 10,
        error_code=r(1072),
        grid_power=_int16(r(1078)),
        grid_frequency=r(1082) / 100,
        available_charge_power=r(1083),
        available_discharge_power=r(1084),
        usable_charge_energy=r(1085),
        usable_discharge_energy=r(1086),
        reactive_power=_int16(r(1087)),
        pv_power=pv,
    )


async def read_all(client: ModbusClient) -> ModbusData:
    block = await client.read_registers(BLOCK_START, BLOCK_COUNT)
    try:
        pv = (await client.read_registers(PV_REGISTER, 1))[0]
    except ModbusError:
        pv = None
    return decode(block, pv)
