# -*- coding: utf-8 -*-
"""Synthetic process run -> raw 4-20 mA values of AI0..AI3 (stand-in for the real controller).
Legacy 4-20 mA path of RH-101 (AI1): kept for the Indigo520 future option. The baseline reads the HMP7 over Modbus (see hmp7.py, sequencer.evaluate_modbus, demo.py).
Truth model = saturated gas at Tout leaving CT-101 (book step 5). Noise levels are ASSUMED screening values.
A real source (S7-1200 via snap7 / Modbus TCP) only has to provide the same read() -> (ai0, ai1, ai2, ai3) in mA."""
import random
from steamwt_core import psat_kpa, rho_water_g_ml, R, P_REF, T_REF, MW_WATER, M_DRY_DEFAULT, P_DEFAULT_KPA
from scaling import TT_101, RH_101, FT_101, LFT_101, to_ma


def truth(q_dry_slpm, w_pct, tout_c, p=P_DEFAULT_KPA, m_dry=M_DRY_DEFAULT):
    """Readings of an ideal system: returns (Td, Tgas, Qwet [SLPM], QL [uL/min], true steam wt%)."""
    nd = P_REF * q_dry_slpm * 1e-3 / 60.0 / (R * T_REF)                     # mol/s
    md = nd * m_dry * 3600.0                                                # g/h
    mw = md * (w_pct / 100.0) / (1.0 - w_pct / 100.0)                        # total water g/h
    pw = psat_kpa(tout_c)
    res = min(nd * MW_WATER * 3600.0 * pw / (p - pw), mw)
    cond = mw - res
    ql = cond / rho_water_g_ml(tout_c) / 60.0 * 1000.0
    qwet = q_dry_slpm / (1.0 - pw / p)
    return tout_c, tout_c, qwet, ql, w_pct


def scenario(duration_s=600, seed=7):
    """Yields dict per second: t, ai (4 currents), events (text) and the true Steam wt%."""
    rnd = random.Random(seed)
    for t in range(duration_s):
        w = 20.0 if t < 200 else (25.0 if t < 400 else 20.0)           # steam content steps up and back
        tout = 45.0 if t < 300 else 49.0                                # cooling gets weaker at t=300
        td, tg, qwet, ql, true = truth(0.5, w, tout)
        td_m = td + rnd.gauss(0, 0.25)                                  # RH-101 +-0.5 K (k=2)
        tg_m = tg + rnd.gauss(0, 0.15)                                  # TT-101
        qwet_m = qwet * (1 + rnd.gauss(0, 0.01))                        # FT-101 1 %
        ql_m = ql * (1 + rnd.gauss(0, 0.025))                           # LFT-101 5 % (k=2)
        ai = [to_ma(TT_101, tg_m), to_ma(RH_101, td_m), to_ma(FT_101, qwet_m), to_ma(LFT_101, ql_m)]
        ev = ""
        if 500 <= t < 520:
            ai[1] = 2.0
            ev = "RH-101 wire break (injected)"
        if t == 200:
            ev = "water content 20 -> 25 %"
        if t == 300:
            ev = "Tout 45 -> 49 C (weaker cooling)"
        if t == 400:
            ev = "water content 25 -> 20 %"
        yield dict(t=t, ai=ai, true=true, event=ev)
