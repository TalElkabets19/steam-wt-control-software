# -*- coding: utf-8 -*-
"""Operating sequence and result quality for CTRL-101 (reference model, PROPOSED behaviour).

Adds to steamwt_core.py / scaling.py (not a replacement):
  - evaluate(): result with a quality level. GOOD = measured Td (method A); DEGRADED = humidity channel
    faulty, saturation at TT-101 used instead (method B); INVALID = no result. The HMI must show the
    quality next to the value; a DEGRADED value must never be shown as if it were GOOD.
  - Sequencer: start / run / stop / fault / power-return logic and the commands for K1 (FAN-101),
    K2 (P-101) and the pump speed command (AQ, range OPEN).
Status: Screening, proposed. Every number marked PLACEHOLDER is not in any source. Nothing here implies
readiness for a syngas test (RH-101 selected for the design, hardware verification open; syngas-test gate HOLD).
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

NAN = float("nan")
from scaling import CHANNELS, to_eng
from steamwt_core import compute, Result
from hmp7 import Hmp7Reading, Hmp7Params, humidity_status


class Quality(Enum):
    GOOD = "GOOD"
    DEGRADED = "DEGRADED"
    INVALID = "INVALID"


@dataclass
class Evaluation:
    quality: Quality
    steam_wt_pct: float
    reason: str
    values: List[float]
    result: Optional[Result] = None


def evaluate(ma: List[float]) -> Evaluation:
    """ma = [AI0 TT, AI1 RH (Td), AI2 FT, AI3 LFT] in mA."""
    vals, faults = [], {}
    for (ai, ch), i in zip(CHANNELS.items(), ma):
        v, f = to_eng(ch, i)
        vals.append(v)
        if f:
            faults[ai] = f
    # LFT-101 near zero flow can read slightly below 4 mA (above the 3.8 mA wire-break limit): treat as zero
    if "AI3" not in faults and -0.02 * CHANNELS["AI3"].hi <= vals[3] < 0.0:
        vals[3] = 0.0
    nan = float("nan")
    if "AI2" in faults or "AI3" in faults:
        return Evaluation(Quality.INVALID, nan, "FLOW_CHANNEL_FAULT " + str(faults), vals)
    if "AI0" in faults:
        # no gas temperature: no method B, and the liquid density / validity check lose their reference
        return Evaluation(Quality.INVALID, nan, "TT101_FAULT " + str(faults), vals)
    if "AI1" in faults:
        r = compute(td_sep_c=vals[0], q_wet_slpm=vals[2], ql_ul_min=vals[3], t_gas_c=vals[0])
        if not r.ok:
            return Evaluation(Quality.INVALID, nan, "B_FAILED " + " ".join(r.flags), vals, r)
        return Evaluation(Quality.DEGRADED, r.steam_wt_pct, "B_SATURATION_AT_TT (humidity channel %s)" % faults["AI1"], vals, r)
    r = compute(td_sep_c=vals[1], q_wet_slpm=vals[2], ql_ul_min=vals[3], t_gas_c=vals[0])
    if not r.ok:
        return Evaluation(Quality.INVALID, nan, "A_FAILED " + " ".join(r.flags), vals, r)
    # TD_ABOVE_TGAS is a flag, not a rejection (possible mist / unsaturated gas), as in steamwt_core
    return Evaluation(Quality.GOOD, r.steam_wt_pct, "A_MEASURED_TD" + ((" " + " ".join(r.flags)) if r.flags else ""), vals, r)


def evaluate_modbus(ma_tt: float, ma_ft: float, ma_lft: float, hmp: Hmp7Reading, hp: Hmp7Params = Hmp7Params()) -> Evaluation:
    """RH-101 (HMP7) read over Modbus RTU via CM-101 (decision 30.11.2026), instead of AI1.
    ma_tt = AI0 TT-101, ma_ft = AI2 FT-101, ma_lft = AI3 LFT-101 [mA]; hmp = poll result of the CM 1241.
    GOOD = live Td (method A). DEGRADED = Td unavailable (COMM_LOSS, SENSOR_FAULT, NO_VALUE, PURGE_TIMEOUT): saturation at TT-101
    (method B); also DEGRADED while the HMP7 purges: the LAST Td is shown, flagged HELD, and is not used for the Td-vs-TT comparison.
    INVALID = flow or TT-101 channel fault (as in evaluate())."""
    names = {"AI0": ma_tt, "AI2": ma_ft, "AI3": ma_lft}
    vals, faults = {}, {}
    for ai, i in names.items():
        v, f = to_eng(CHANNELS[ai], i)
        vals[ai] = v
        if f:
            faults[ai] = f
    out_vals = [vals["AI0"], NAN, vals["AI2"], vals["AI3"]]
    if "AI3" not in faults and -0.02 * CHANNELS["AI3"].hi <= vals["AI3"] < 0.0:
        vals["AI3"] = 0.0
        out_vals[3] = 0.0
    nan = float("nan")
    if "AI2" in faults or "AI3" in faults:
        return Evaluation(Quality.INVALID, nan, "FLOW_CHANNEL_FAULT " + str(faults), out_vals)
    if "AI0" in faults:
        return Evaluation(Quality.INVALID, nan, "TT101_FAULT " + str(faults), out_vals)
    td, fault, held = humidity_status(hmp, hp)
    out_vals[1] = td
    if fault:
        r = compute(td_sep_c=vals["AI0"], q_wet_slpm=vals["AI2"], ql_ul_min=vals["AI3"], t_gas_c=vals["AI0"])
        if not r.ok:
            return Evaluation(Quality.INVALID, nan, "B_FAILED " + " ".join(r.flags), out_vals, r)
        return Evaluation(Quality.DEGRADED, r.steam_wt_pct, "B_SATURATION_AT_TT (humidity %s)" % fault, out_vals, r)
    r = compute(td_sep_c=td, q_wet_slpm=vals["AI2"], ql_ul_min=vals["AI3"], t_gas_c=vals["AI0"])
    if not r.ok:
        return Evaluation(Quality.INVALID, nan, "A_FAILED " + " ".join(r.flags), out_vals, r)
    if held:
        flags = [f for f in r.flags if f != "TD_ABOVE_TGAS"]      # a held value is not compared with TT-101
        return Evaluation(Quality.DEGRADED, r.steam_wt_pct, "A_HELD_TD_DURING_PURGE" + ((" " + " ".join(flags)) if flags else ""), out_vals, r)
    return Evaluation(Quality.GOOD, r.steam_wt_pct, "A_MEASURED_TD" + ((" " + " ".join(r.flags)) if r.flags else ""), out_vals, r)


class State(Enum):
    IDLE = "IDLE"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    FAULT = "FAULT"


@dataclass
class Params:
    settle_s: float = 600.0          # PLACEHOLDER: wait after start before a value is shown
    stop_fan_run_on_s: float = 60.0  # PLACEHOLDER: fan keeps running after the pump stops
    tt_high_alarm_c: float = 70.0    # PLACEHOLDER: TT-101 high alarm = cooling failure (no fan tach is wired)
    pump_speed_set: float = 0.5      # PLACEHOLDER: 0..1 operator set-point (AQ range OPEN)


@dataclass
class Outputs:
    k1_fan: bool = False
    k2_pump: bool = False
    pump_speed: float = 0.0


@dataclass
class Sequencer:
    p: Params = field(default_factory=Params)
    state: State = State.IDLE
    t_in_state: float = 0.0
    reason: str = ""
    out: Outputs = field(default_factory=Outputs)
    _sw_prev: bool = False
    show_value: bool = False

    def _go(self, s: State):
        self.state, self.t_in_state = s, 0.0

    def step(self, dt: float, sw_on: bool, tt_c: Optional[float], power_restored: bool = False) -> State:
        """One scan. sw_on = SW-101. tt_c = TT-101 in degC or None when its channel is faulty."""
        self.t_in_state += dt
        if power_restored:                         # no automatic restart after a power loss
            self._go(State.IDLE); self.out = Outputs(); self.show_value = False
            self.reason = "POWER_RESTORED: cycle SW-101 off then on"
            self._sw_prev = sw_on
            return self.state
        if self.state in (State.STARTING, State.RUNNING):
            if tt_c is None:
                self.reason = "TT101_FAULT"; self._go(State.FAULT)
            elif tt_c > self.p.tt_high_alarm_c:
                self.reason = "COOLING_FAILURE: TT-101 above alarm"; self._go(State.FAULT)
        if self.state == State.FAULT:              # pump off, fan stays on to cool; reset only by SW-101 off
            self.out = Outputs(k1_fan=True)
            self.show_value = False
            if not sw_on:
                self._go(State.IDLE); self.out = Outputs(); self.reason = ""
        elif self.state == State.IDLE:
            self.out = Outputs(); self.show_value = False
            if sw_on and not self._sw_prev:        # edge-triggered start
                self.reason = ""; self._go(State.STARTING)
        elif self.state == State.STARTING:
            self.out = Outputs(True, True, self.p.pump_speed_set); self.show_value = False
            if not sw_on:
                self._go(State.STOPPING)
            elif self.t_in_state >= self.p.settle_s:
                self._go(State.RUNNING)
        elif self.state == State.RUNNING:
            self.out = Outputs(True, True, self.p.pump_speed_set); self.show_value = True
            if not sw_on:
                self._go(State.STOPPING)
        elif self.state == State.STOPPING:
            self.out = Outputs(k1_fan=True); self.show_value = False
            if self.t_in_state >= self.p.stop_fan_run_on_s:
                self._go(State.IDLE); self.out = Outputs()
        self._sw_prev = sw_on
        return self.state
