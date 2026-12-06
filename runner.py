# -*- coding: utf-8 -*-
"""Main loop: source -> scaling -> Steam wt% -> CSV log + text screen.
Legacy 4-20 mA path of RH-101 (AI1): kept for the Indigo520 future option. The baseline reads the HMP7 over Modbus (see hmp7.py, sequencer.evaluate_modbus, demo.py).
Examples:
    python runner.py --source sim --every 50
    python runner.py --source csv --file run_log.csv
    python runner.py --source snap7 --ip 192.168.0.1 --period 1.0     (needs python-snap7 and a CPU)
"""
import argparse
import csv
import sys
import time
from scaling import CHANNELS, to_eng
from steamwt_core import compute
from sources import SimSource, CsvSource, Snap7Source

sys.stdout.reconfigure(encoding="utf-8")


def process(ma):
    """Returns (engineering values, Result or None, flags list)."""
    vals, faults = [], []
    for (ai, ch), i in zip(CHANNELS.items(), ma):
        v, f = to_eng(ch, i)
        vals.append(v)
        if f:
            faults.append("%s:%s" % (ai, f))
    if faults:
        return vals, None, faults
    r = compute(td_sep_c=vals[1], q_wet_slpm=vals[2], ql_ul_min=vals[3], t_gas_c=vals[0])
    return vals, r, list(r.flags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["sim", "csv", "snap7"], default="sim")
    ap.add_argument("--file")
    ap.add_argument("--ip", default=None)
    ap.add_argument("--period", type=float, default=0.0, help="seconds between reads")
    ap.add_argument("--every", type=int, default=50, help="print every N samples")
    ap.add_argument("--log", default="run_log.csv")
    a = ap.parse_args()
    makers = {"sim": lambda: SimSource(), "csv": lambda: CsvSource(a.file),
              "snap7": lambda: Snap7Source(ip=a.ip)}
    src = makers[a.source]()
    n = 0
    with open(a.log, "w", newline="", encoding="utf-8") as lf:
        w = csv.writer(lf)
        w.writerow(["n", "ai0", "ai1", "ai2", "ai3", "tt_c", "td_c", "qwet_slpm", "ql_ul_min", "steam_wt_pct", "flags"])
        try:
            while True:
                ma = src.read()
                if ma is None:
                    break
                vals, r, flags = process(ma)
                x = r.steam_wt_pct if (r is not None and r.ok) else float("nan")
                w.writerow([n] + ["%.3f" % m for m in ma] + ["%.3f" % v for v in vals] + ["%.3f" % x, " ".join(flags)])
                if n % a.every == 0:
                    print("%5d  Steam wt%% %7.2f  Td %6.2f  flags: %s" % (n, x, vals[1], " ".join(flags) or "-"))
                n += 1
                if a.period:
                    time.sleep(a.period)
        except KeyboardInterrupt:
            pass
        finally:
            src.close()
    print("samples", n, "-> log", a.log)


if __name__ == "__main__":
    main()
