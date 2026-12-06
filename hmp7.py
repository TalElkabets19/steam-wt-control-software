# -*- coding: utf-8 -*-
"""RH-101 = Vaisala HMP7 read over Modbus RTU through the CM 1241 (CM-101) of the S7-1200 (decision 30.11.2026).
SCREENING reference model of the humidity channel; nothing here is validated on hardware.

Why a separate module: since 30.11.2026 the dew point is a DIGITAL value (Modbus RTU, RS-485), not a 4-20 mA channel.
AI1 of the SM1231 stays free for the Indigo520 option (future expansion, not in the baseline). The legacy 4-20 mA path
(scaling.RH_101, sequencer.evaluate) is kept unchanged for that option.

What the sources fix:   protocol Modbus RTU over RS-485 (DS-026), slave address 240 and 19200 baud (Technomad quote 261922),
                        HMP7 RS-485 is NOT galvanically isolated (DS-026), CM 1241 is the Modbus master (DS-060).
What the sources do NOT fix (all PLACEHOLDER below, to be taken from the Vaisala HMP7 Modbus register table):
                        register addresses and data format of Td and T, the purge flag, 8N2 vs 8N1 in Modbus RTU under the CM 1241,
                        polling period, behaviour of the output during purge and probe heating.
"""
from dataclasses import dataclass
import math

NAN = float("nan")

# ---- link settings (book 11.2.5). Stop bits: the CM 1241 datasheet lists 1 or 2 stop bits only for Freeport / 3964: OPEN.
SLAVE_ADDRESS = 240
BAUD = 19200
FORMAT = "8N2"

# ---- register map: PLACEHOLDER, NOT from a source. Replace with the Vaisala HMP7 Modbus register list.
REGISTERS = {
    "td_c": {"address": None, "type": "float32", "note": "dew point / frost point [degC]: PLACEHOLDER"},
    "t_c": {"address": None, "type": "float32", "note": "probe temperature [degC]: PLACEHOLDER"},
    "status": {"address": None, "type": "uint16", "note": "device status, sensor fault, purge active: PLACEHOLDER"},
}


@dataclass
class Hmp7Params:
    stale_s: float = 5.0            # PLACEHOLDER: no good reply for this long -> COMM_LOSS (poll period assumed 1 s)
    purge_max_s: float = 600.0      # PLACEHOLDER: longest time a held value may be shown during purge


@dataclass
class Hmp7Reading:
    """What the PLC hands to the evaluation each scan (the CM 1241 poll result)."""
    td_c: float = NAN               # dew point [degC]; last valid value when held
    t_c: float = NAN                # probe temperature [degC] (information only)
    comm_ok: bool = True            # last Modbus transaction was answered with a valid CRC
    age_s: float = 0.0              # seconds since the last good reply
    purge: bool = False             # sensor purge active: the value is HELD (last value shown, not used for comparison)
    purge_s: float = 0.0            # how long the purge has lasted
    sensor_fault: bool = False      # device reports a sensor fault


def humidity_status(h: Hmp7Reading, p: Hmp7Params = Hmp7Params()):
    """Returns (td_c, fault, held). fault is None or one of COMM_LOSS, SENSOR_FAULT, NO_VALUE, PURGE_TIMEOUT."""
    if h.age_s > p.stale_s:                   # no good reply for too long (a single bad frame inside the limit keeps the last value)
        return NAN, "COMM_LOSS", False
    if h.sensor_fault:
        return NAN, "SENSOR_FAULT", False
    if h.purge:
        if h.purge_s > p.purge_max_s:
            return NAN, "PURGE_TIMEOUT", False
        if math.isnan(h.td_c):
            return NAN, "NO_VALUE", False
        return h.td_c, None, True
    if math.isnan(h.td_c):
        return NAN, "NO_VALUE", False
    return h.td_c, None, False
