# -*- coding: utf-8 -*-
"""4-20 mA scaling for the four analog channels of SM1231 4AI. ALL RANGES ARE ASSUMPTIONS.

Source of the channel map: book 11.2.7 (AI0 TT-101 via TX-101, AI1 RH-101, AI2 FT-101, AI3 LFT-101 via SCC1).
Source of the 0-100 C scale for TT and Td: demonstration assumption in book step 8.
FT-101 full scale, SCC1 scale and the Indigo analog range are NOT defined in any source: set them
here when the manufacturer data is known. RH-101 (HMP7) is read over Modbus RTU since 30.11.2026 (see hmp7.py, sequencer.evaluate_modbus);
the AI1 channel below is the legacy path for the Indigo520 option only.
"""
from dataclasses import dataclass

I_MIN, I_MAX = 4.0, 20.0
I_WIRE_BREAK = 3.8        # below: open loop / sensor fault (NAMUR-style limit)
I_OVER = 20.5             # above: over-range


@dataclass(frozen=True)
class Channel:
    name: str
    unit: str
    lo: float             # engineering value at 4 mA
    hi: float             # engineering value at 20 mA
    assumed: bool = True  # True = range not confirmed by a source


TT_101 = Channel("TT-101 gas temperature", "C", 0.0, 100.0)        # TX-101 range: assumption
RH_101 = Channel("RH-101 dew point Td,sep", "C", 0.0, 100.0)       # book step 8 demo scale
FT_101 = Channel("FT-101 wet gas flow", "SLPM", 0.0, 2.5)          # candidate FS 2.5 (decision 20.11.2026); order code not frozen
LFT_101 = Channel("LFT-101 condensate flow", "uL/min", 0.0, 1000.0)  # SLI-1000 FS 1000 uL/min; SCC1 scale open

CHANNELS = {"AI0": TT_101, "AI1": RH_101, "AI2": FT_101, "AI3": LFT_101}


def to_eng(ch: Channel, current_ma: float):
    """Returns (value, fault) where fault is None or 'WIRE_BREAK' / 'OVER_RANGE'."""
    if current_ma < I_WIRE_BREAK:
        return float("nan"), "WIRE_BREAK"
    if current_ma > I_OVER:
        return float("nan"), "OVER_RANGE"
    frac = (current_ma - I_MIN) / (I_MAX - I_MIN)
    return ch.lo + frac * (ch.hi - ch.lo), None


def to_ma(ch: Channel, value: float) -> float:
    return I_MIN + (value - ch.lo) / (ch.hi - ch.lo) * (I_MAX - I_MIN)
