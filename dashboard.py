# -*- coding: utf-8 -*-
"""Runs the simulated process through the algorithm and writes dashboard.html (self-contained).
Legacy 4-20 mA path of RH-101 (AI1): kept for the Indigo520 future option. The baseline reads the HMP7 over Modbus (see hmp7.py, sequencer.evaluate_modbus, demo.py).
Run: python dashboard.py"""
import json, sys, os
from scaling import CHANNELS, to_eng
from steamwt_core import compute
from simulator import scenario

sys.stdout.reconfigure(encoding="utf-8")
rows = []
for s in scenario():
    vals, faults = [], []
    for (ai, ch), i in zip(CHANNELS.items(), s["ai"]):
        v, f = to_eng(ch, i)
        vals.append(v)
        if f:
            faults.append("%s %s" % (ai, f))
    row = dict(t=s["t"], ma=[round(x, 3) for x in s["ai"]], true=s["true"], event=s["event"], faults=faults)
    if not faults:
        r = compute(td_sep_c=vals[1], q_wet_slpm=vals[2], ql_ul_min=vals[3], t_gas_c=vals[0])
        row.update(tt=vals[0], td=vals[1], qwet=vals[2], ql=vals[3], ok=r.ok, flags=r.flags)
        if r.ok:
            row.update(x=r.steam_wt_pct, xc=r.steam_from_condensate_only_pct, mdry=r.m_dry_g_h,
                       mres=r.m_res_g_h, mcond=r.m_cond_g_h, rh=r.rh_gas_pct)
    rows.append(row)

HTML = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard_template.html"), encoding="utf-8").read()
out = HTML.replace("__DATA__", json.dumps(rows))
with open("dashboard.html", "w", encoding="utf-8") as f:
    f.write(out)
bad = [r for r in rows if "x" not in r]
print("rows", len(rows), "without result", len(bad), "-> dashboard.html")
