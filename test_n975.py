# -*- coding: utf-8 -*-
"""Validation against the N975 worked example (book 10.3.7). Run: python -I test_n975.py"""
import sys
from steamwt_core import compute, late_condensation_delta_pp, psat_kpa

sys.stdout.reconfigure(encoding="utf-8")
fails = []


def check(name, got, want, tol):
    ok = abs(got - want) <= tol
    print("%-34s got %-12.5f want %-12.5f %s" % (name, got, want, "OK" if ok else "FAIL"))
    if not ok:
        fails.append(name)


# synthetic readings from the book: Td,sep = Tgas = 45.00 C, QL 92.7186 uL/min, Qwet 0.5523023 SLPM
r = compute(td_sep_c=45.0, q_wet_slpm=0.5523023, ql_ul_min=92.7186, t_gas_c=45.0)
check("psat(45 C) [kPa]", psat_kpa(45.0), 9.59534, 1e-4)
check("Qdry,ref [SLPM]", r.q_dry_slpm, 0.500000, 1e-5)
check("m_dry [g/h]", r.m_dry_g_h, 32.1228, 5e-4)
check("m_res [g/h]", r.m_res_g_h, 2.5223, 5e-4)
check("m_cond [g/h]", r.m_cond_g_h, 5.5084, 5e-4)
check("Steam wt% [%]", r.steam_wt_pct, 20.00, 5e-3)
check("condensate only [%]", r.steam_from_condensate_only_pct, 14.64, 5e-3)
check("RHgas [%]", r.rh_gas_pct, 100.0, 1e-6)
check("late cond. 45->40 C [pp]", late_condensation_delta_pp(45.0, 0.5523023, 92.7186, 45.0, 40.0), -1.27, 5e-3)

# sensitivities from the book (one input at a time, others fixed; Qwet,ref, QL, P, Mdry constant)
for dt, lo, hi in ((1.0, 19.66, 20.35), (2.0, 19.34, 20.72)):
    a = compute(45.0 - dt, 0.5523023, 92.7186, 45.0).steam_wt_pct
    b = compute(45.0 + dt, 0.5523023, 92.7186, 45.0).steam_wt_pct
    check("Td -%gK" % dt, a, lo, 6e-3)
    check("Td +%gK" % dt, b, hi, 6e-3)
check("QL -5%", compute(45.0, 0.5523023, 92.7186 * 0.95, 45.0).steam_wt_pct, 19.45, 6e-3)
check("QL +5%", compute(45.0, 0.5523023, 92.7186 * 1.05, 45.0).steam_wt_pct, 20.55, 6e-3)
check("Mdry 22", compute(45.0, 0.5523023, 92.7186, 45.0, m_dry_g_mol=22.0).steam_wt_pct, 21.43, 6e-3)
check("Mdry 26", compute(45.0, 0.5523023, 92.7186, 45.0, m_dry_g_mol=26.0).steam_wt_pct, 18.75, 6e-3)
check("Td = Tgas = 50 C", compute(50.0, 0.5523023, 92.7186, 50.0, t_liquid_c=45.0).steam_wt_pct, 21.94, 6e-3)

print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
