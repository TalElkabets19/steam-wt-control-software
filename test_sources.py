# -*- coding: utf-8 -*-
"""Tests of the connector layer without hardware. Run: python test_sources.py"""
import struct
import sys
from sources import Snap7Source
from runner import process

sys.stdout.reconfigure(encoding="utf-8")


class FakeClient:
    """Mimics python-snap7 Client for a CPU returning raw counts."""
    def __init__(self, raws):
        self.raws = raws
        self.calls = []

    def read_area(self, area, db, start, size):
        self.calls.append(("PE", start, size))
        return bytearray(struct.pack(">4h", *self.raws))

    def db_read(self, db, start, size):
        self.calls.append(("DB", db, start, size))
        return bytearray(struct.pack(">4h", *self.raws))

    def disconnect(self):
        pass


def ma_to_counts(ma):
    return round(ma * 27648 / 20.0)


fails = []
n975_ma = [11.2, 11.2, 7.5347, 5.4795]          # TT, Td, FT, LFT (demo scales, assumed)
raws = [ma_to_counts(m) for m in n975_ma]
src = Snap7Source(client=FakeClient(raws))
ma = src.read()
ok = all(abs(a - b) < 0.002 for a, b in zip(ma, n975_ma))
print("counts -> mA round trip:", "OK" if ok else "FAIL", [round(m, 3) for m in ma])
if not ok:
    fails.append("roundtrip")

vals, r, flags = process(ma)
ok = r is not None and abs(r.steam_wt_pct - 20.0) < 0.05
print("Steam wt%% via fake PLC: %.3f" % r.steam_wt_pct, "OK" if ok else "FAIL")
if not ok:
    fails.append("steam")

src2 = Snap7Source(area="DB", db=5, start=0, client=FakeClient(raws))
ok = all(abs(a - b) < 0.002 for a, b in zip(src2.read(), n975_ma)) and src2.client.calls[0][0] == "DB"
print("DB mode:", "OK" if ok else "FAIL")
if not ok:
    fails.append("db")

bad = Snap7Source(client=FakeClient([ma_to_counts(11.2), -4864, ma_to_counts(8.4), ma_to_counts(5.5)]))
vals, r, flags = process(bad.read())
ok = r is None and any("WIRE_BREAK" in f for f in flags)
print("wire break detected:", "OK" if ok else "FAIL", flags)
if not ok:
    fails.append("wirebreak")

print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
