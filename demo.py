# -*- coding: utf-8 -*-
"""Text 'screen': raw mA from the four channels -> Steam wt%. Run: python demo.py [AI0 AI1 AI2 AI3]
Default input = the synthetic N975 readings of the book example (should give 20.00 %)."""
import sys
from scaling import CHANNELS, to_eng, to_ma, TT_101, RH_101, FT_101, LFT_101
from steamwt_core import compute, late_condensation_delta_pp

sys.stdout.reconfigure(encoding="utf-8")


def screen(ma):
    vals, faults = {}, []
    for (ai, ch), i in zip(CHANNELS.items(), ma):
        v, f = to_eng(ch, i)
        vals[ai] = v
        if f:
            faults.append("%s %s" % (ai, f))
    print("=" * 52)
    print(" AI0 TT-101  %6.2f mA  %8s C" % (ma[0], "%.2f" % vals["AI0"]))
    print(" AI1 RH-101  %6.2f mA  %8s C   (Td,sep)" % (ma[1], "%.2f" % vals["AI1"]))
    print(" AI2 FT-101  %6.2f mA  %8s SLPM" % (ma[2], "%.4f" % vals["AI2"]))
    print(" AI3 LFT-101 %6.2f mA  %8s uL/min" % (ma[3], "%.2f" % vals["AI3"]))
    print("-" * 52)
    if faults:
        print(" SENSOR FAULT:", ", ".join(faults), " -> no result")
        return
    r = compute(vals["AI1"], vals["AI2"], vals["AI3"], vals["AI0"])
    if not r.ok:
        print(" NO RESULT, flags:", ", ".join(r.flags))
        return
    print(" Steam wt%%            : %6.2f %%" % r.steam_wt_pct)
    print(" (condensate only     : %6.2f %%)" % r.steam_from_condensate_only_pct)
    print(" dry gas / residual / condensate [g/h]: %.2f / %.2f / %.2f" % (r.m_dry_g_h, r.m_res_g_h, r.m_cond_g_h))
    print(" RH gas at manifold   : %6.1f %%" % r.rh_gas_pct)
    d = late_condensation_delta_pp(vals["AI1"], vals["AI2"], vals["AI3"], vals["AI0"], vals["AI0"] - 5.0)
    print(" late condensation -5 K: %+.2f pp (screening)" % d)
    print(" FLAGS:", ", ".join(r.flags) if r.flags else "none")
    print(" Screening only. Simulated signals, no hardware. Not a syngas-test readiness result.")


if __name__ == "__main__":
    if len(sys.argv) == 5:
        ma = [float(a) for a in sys.argv[1:]]
    else:
        ma = [to_ma(TT_101, 45.0), to_ma(RH_101, 45.0), to_ma(FT_101, 0.5523023), to_ma(LFT_101, 92.7186)]
    screen(ma)
