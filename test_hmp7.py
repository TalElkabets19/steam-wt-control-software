# -*- coding: utf-8 -*-
"""Tests of the Modbus (HMP7 via CM 1241) humidity path. Run: python test_hmp7.py   (from this folder)
Logic only: no Modbus frames and no hardware. Register map and timing values are PLACEHOLDERS (see hmp7.py)."""
import sys
from scaling import CHANNELS, to_ma
from sequencer import evaluate_modbus, Quality
from hmp7 import Hmp7Reading, Hmp7Params

sys.stdout.reconfigure(encoding="utf-8")
fails = []


def check(name, cond):
    print("%-62s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        fails.append(name)


c = CHANNELS


def mA(tt=45.0):
    return to_ma(c["AI0"], tt), to_ma(c["AI2"], 0.5523023), to_ma(c["AI3"], 92.7186)


tt, ft, lft = mA()
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0))
check("N975, live Td -> GOOD, 20.00 %", e.quality == Quality.GOOD and abs(e.steam_wt_pct - 20.0) < 0.01)
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0, comm_ok=False, age_s=2.0))
check("one missed poll (2 s < 5 s): last value kept, GOOD", e.quality == Quality.GOOD)
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0, comm_ok=False, age_s=6.0))
check("no reply for 6 s -> COMM_LOSS -> DEGRADED, method B, 20.00 %", e.quality == Quality.DEGRADED and "COMM_LOSS" in e.reason and abs(e.steam_wt_pct - 20.0) < 0.01)
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0, sensor_fault=True))
check("sensor fault -> DEGRADED (SENSOR_FAULT)", e.quality == Quality.DEGRADED and "SENSOR_FAULT" in e.reason)
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=float("nan")))
check("no value -> DEGRADED (NO_VALUE)", e.quality == Quality.DEGRADED and "NO_VALUE" in e.reason)
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0, purge=True, purge_s=30.0))
check("purge: last Td held -> DEGRADED, HELD, value 20.00 %", e.quality == Quality.DEGRADED and "HELD" in e.reason and abs(e.steam_wt_pct - 20.0) < 0.01)
tt2, ft2, lft2 = mA(tt=45.0)
e = evaluate_modbus(tt2, ft2, lft2, Hmp7Reading(td_c=50.0, purge=True, purge_s=10.0))
check("purge: held Td above TT -> no TD_ABOVE_TGAS flag (not compared)", "TD_ABOVE_TGAS" not in e.reason)
e = evaluate_modbus(tt2, ft2, lft2, Hmp7Reading(td_c=50.0))
check("live Td above TT -> flag kept (as steamwt_core)", e.quality == Quality.GOOD and "TD_ABOVE_TGAS" in e.reason)
e = evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0, purge=True, purge_s=700.0))
check("purge longer than the limit -> PURGE_TIMEOUT -> method B", e.quality == Quality.DEGRADED and "PURGE_TIMEOUT" in e.reason)
check("flow channel fault -> INVALID", evaluate_modbus(tt, 21.5, lft, Hmp7Reading(td_c=45.0)).quality == Quality.INVALID)
check("TT fault -> INVALID", evaluate_modbus(3.0, ft, lft, Hmp7Reading(td_c=45.0)).quality == Quality.INVALID)
check("limits are parameters (stale 10 s keeps 6 s old value)", evaluate_modbus(tt, ft, lft, Hmp7Reading(td_c=45.0, age_s=6.0), Hmp7Params(stale_s=10.0)).quality == Quality.GOOD)
print("FAILS:", fails if fails else "none")
sys.exit(1 if fails else 0)
