# -*- coding: utf-8 -*-
"""Run: python test_sequencer.py   (from this folder)"""
import sys
from scaling import CHANNELS, to_ma
from sequencer import evaluate, Quality, Sequencer, Params, State

sys.stdout.reconfigure(encoding="utf-8")
fails = []


def check(name, cond):
    print("%-58s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        fails.append(name)


def n975(td=45.0, tt=45.0):
    c = list(CHANNELS.values())
    return [to_ma(c[0], tt), to_ma(c[1], td), to_ma(c[2], 0.5523023), to_ma(c[3], 92.7186)]


# --- quality levels
e = evaluate(n975())
check("N975 -> GOOD, 20.00 %", e.quality == Quality.GOOD and abs(e.steam_wt_pct - 20.0) < 0.01)
m = n975(); m[1] = 3.0                                   # wire break on the humidity channel
e = evaluate(m)
check("humidity wire break -> DEGRADED (method B), 20.00 %", e.quality == Quality.DEGRADED and abs(e.steam_wt_pct - 20.0) < 0.01)
m = n975(); m[2] = 21.5                                  # FT over-range
check("FT fault -> INVALID, no value", evaluate(m).quality == Quality.INVALID and evaluate(m).steam_wt_pct != evaluate(m).steam_wt_pct)
m = n975(); m[3] = 3.0
check("LFT fault -> INVALID", evaluate(m).quality == Quality.INVALID)
m = n975(); m[0] = 3.0
check("TT fault -> INVALID", evaluate(m).quality == Quality.INVALID)
e = evaluate(n975(td=50.0, tt=45.0))
check("Td above TT: value kept, flag in reason (as steamwt_core)", e.quality == Quality.GOOD and "TD_ABOVE_TGAS" in e.reason)


def scan(s, sec, dt=1.0, **kw):
    t = 0.0
    while t < sec:
        s.step(dt, **kw); t += dt


# --- sequence
p = Params(settle_s=60, stop_fan_run_on_s=30)
s = Sequencer(p)
scan(s, 5, sw_on=False, tt_c=30.0)
check("idle: everything off", s.state == State.IDLE and not s.out.k1_fan and not s.out.k2_pump)
scan(s, 5, sw_on=True, tt_c=30.0)
check("start: fan and pump on, value hidden", s.state == State.STARTING and s.out.k1_fan and s.out.k2_pump and not s.show_value)
scan(s, 70, sw_on=True, tt_c=45.0)
check("after settle time: RUNNING, value shown", s.state == State.RUNNING and s.show_value)
scan(s, 3, sw_on=False, tt_c=45.0)
check("stop: pump off, fan runs on", s.state == State.STOPPING and s.out.k1_fan and not s.out.k2_pump)
scan(s, 40, sw_on=False, tt_c=40.0)
check("stop: all off after run-on", s.state == State.IDLE and not s.out.k1_fan)

s = Sequencer(Params(settle_s=10))
scan(s, 20, sw_on=True, tt_c=45.0)
scan(s, 2, sw_on=True, tt_c=80.0)
check("cooling failure: FAULT, pump off, fan on", s.state == State.FAULT and s.out.k1_fan and not s.out.k2_pump and not s.show_value)
scan(s, 5, sw_on=True, tt_c=45.0)
check("fault is not cleared while SW-101 stays on", s.state == State.FAULT)
scan(s, 2, sw_on=False, tt_c=45.0)
check("fault cleared only by SW-101 off", s.state == State.IDLE)

s = Sequencer(Params(settle_s=10))
scan(s, 20, sw_on=True, tt_c=45.0)
scan(s, 1, sw_on=True, tt_c=None)
check("TT-101 channel fault while running -> FAULT", s.state == State.FAULT)

s = Sequencer(Params(settle_s=10))
scan(s, 20, sw_on=True, tt_c=45.0)
s.step(1.0, sw_on=True, tt_c=45.0, power_restored=True)
check("power return: outputs off, IDLE", s.state == State.IDLE and not s.out.k2_pump and not s.out.k1_fan)
scan(s, 30, sw_on=True, tt_c=45.0)
check("switch left ON through outage: no automatic restart", s.state == State.IDLE)
scan(s, 3, sw_on=False, tt_c=45.0); scan(s, 3, sw_on=True, tt_c=45.0)
check("restart only after SW-101 off then on", s.state == State.STARTING)

# LFT-101 slightly below 4 mA (3.9 mA, above the 3.8 mA wire-break limit) at zero condensate: still evaluated
e = evaluate([11.2, 11.2, 7.5347, 3.9])
check("LFT-101 3.9 mA treated as zero flow, value GOOD", e.quality == Quality.GOOD)
e = evaluate([11.2, 11.2, 7.5347, 3.7])
check("LFT-101 3.7 mA is a wire break, INVALID", e.quality == Quality.INVALID)

print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
