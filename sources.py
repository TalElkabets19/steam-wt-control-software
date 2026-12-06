# -*- coding: utf-8 -*-
"""Signal sources: every source returns the four raw currents [mA] of AI0..AI3 (SM1231 4AI).

    SimSource      synthetic run (simulator.py)
    CsvSource      replay of a logged run (columns ai0..ai3 in mA)
    Snap7Source    Siemens S7-1200 over S7 communication (python-snap7: pip install python-snap7)

S7-1200 settings required for Snap7Source (TIA Portal): CPU properties > Protection & Security >
Connection mechanisms > "Permit access with PUT/GET communication from remote partner"; for DB mode the
data block needs "Optimized block access" switched OFF. Rack 0, slot 1.
UNVERIFIED on real hardware: the input address of the signal module and the 4-20 mA count mapping (CONFIG).
"""
import csv
import struct
from abc import ABC, abstractmethod
from typing import List, Optional

COUNTS_FULL_SCALE = 27648       # SM1231: 27648 counts = 20 mA, about 5530 = 4 mA (linear: mA = raw * 20 / 27648)


def counts_to_ma(raw: int) -> float:
    return raw * 20.0 / COUNTS_FULL_SCALE


class Source(ABC):
    @abstractmethod
    def read(self) -> Optional[List[float]]:
        """Returns [ai0, ai1, ai2, ai3] in mA, or None at the end of a finite source."""

    def close(self) -> None:
        pass


class SimSource(Source):
    def __init__(self, duration_s: int = 600, seed: int = 7):
        from simulator import scenario
        self._it = scenario(duration_s, seed)

    def read(self):
        try:
            return list(next(self._it)["ai"])
        except StopIteration:
            return None


class CsvSource(Source):
    def __init__(self, path: str):
        self._f = open(path, newline="", encoding="utf-8")
        self._rd = csv.DictReader(self._f)

    def read(self):
        try:
            r = next(self._rd)
        except StopIteration:
            return None
        return [float(r["ai%d" % i]) for i in range(4)]

    def close(self):
        self._f.close()


class Snap7Source(Source):
    """Reads four analog input words (default IW96..IW102, first signal-module slot of a CPU 1212C)
    or the same four INT words from a data block (area='DB')."""

    CONFIG = dict(ip="192.168.0.1", rack=0, slot=1, area="PE", start=96, db=1)   # ASSUMED, check in TIA Portal

    def __init__(self, ip=None, rack=None, slot=None, area=None, start=None, db=None, client=None):
        c = dict(self.CONFIG)
        given = dict(ip=ip, rack=rack, slot=slot, area=area, start=start, db=db)
        c.update({k: v for k, v in given.items() if v is not None})
        self.cfg = c
        if client is None:
            import snap7                     # lazy: optional dependency
            client = snap7.client.Client()
            client.connect(c["ip"], c["rack"], c["slot"])
        self.client = client

    def _area(self):
        try:
            from snap7.type import Areas as A
        except ImportError:
            try:
                from snap7.type import Area as A      # python-snap7 2.x
            except ImportError:
                return "PE"                           # library absent: only a fake client can be used
        return A.PE

    def read(self):
        if self.cfg["area"] == "PE":
            data = self.client.read_area(self._area(), 0, self.cfg["start"], 8)
        else:
            data = self.client.db_read(self.cfg["db"], self.cfg["start"], 8)
        raws = struct.unpack(">4h", bytes(data))                   # S7: big-endian signed INT
        return [counts_to_ma(r) for r in raws]

    def close(self):
        try:
            self.client.disconnect()
        except Exception:
            pass
