# -*- coding: utf-8 -*-
"""Steam wt% reconstruction from the four measured signals (reference implementation).

Status: SCREENING. Algorithm follows book section 10.3.7 (steps 6-11) for the N975 example.
RH-101 (HMP7) is selected for the design and read over Modbus RTU (hmp7.py); any 4-20 mA / Td scale below
belongs to the Indigo520 expansion option only. Nothing here implies readiness for a syngas test.

Inputs (physical values, after scaling):
    td_sep_c   dew point of the cold gas at SM-101 [C]            (RH-101)
    q_wet_slpm wet gas flow, referenced to 273.15 K / 101.325 kPa [SLPM]  (FT-101)
    ql_ul_min  condensate liquid flow [uL/min]                    (LFT-101)
    t_gas_c    gas temperature at the manifold [C]                (TT-101)
    p_kpa      process pressure [kPa abs]  (no PT-101: near-atmospheric assumption)
"""
from dataclasses import dataclass, field
from typing import List
import math

R = 8.314462618          # J/(mol K)
P_REF = 101325.0         # Pa
T_REF = 273.15           # K
MW_WATER = 18.0153       # g/mol
M_DRY_DEFAULT = 24.0     # g/mol, temporary Model Input (22-26 g/mol range in the book)
P_DEFAULT_KPA = 101.325
U_TT_K = 0.3             # TT-101 uncertainty (book step 11)
U_TD_K = 0.5             # RH-101 Td uncertainty, ASSUMED (k=2, screening; no manufacturer answer yet)
TD_MARGIN_K = (U_TT_K ** 2 + U_TD_K ** 2) ** 0.5   # validity margin for Td,sep <= Tgas + margin

# Wagner equation constants for psat(T) (IAPWS form), as in book step 4
_TC = 647.096
_PC = 22064.0            # kPa
_A = (-7.85951783, 1.84408259, -11.7866497, 22.6807411, -15.9618719, 1.80122502)


def psat_kpa(t_c: float) -> float:
    """Saturation pressure of water [kPa] from temperature [C] (0-150 C range of use)."""
    t = t_c + 273.15
    tau = 1.0 - t / _TC
    s = (_A[0] * tau + _A[1] * tau ** 1.5 + _A[2] * tau ** 3 + _A[3] * tau ** 3.5
         + _A[4] * tau ** 4 + _A[5] * tau ** 7.5)
    return _PC * math.exp(_TC / t * s)


def dew_point_c(pv_kpa: float) -> float:
    """Inverse of psat_kpa by bisection [C]."""
    lo, hi = -20.0, 150.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if psat_kpa(mid) < pv_kpa:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def rho_water_g_ml(t_c: float) -> float:
    """Liquid water density, Kell formula [g/mL]."""
    t = t_c
    rho = (999.83952 + 16.945176 * t - 7.9870401e-3 * t ** 2 - 46.170461e-6 * t ** 3
           + 105.56302e-9 * t ** 4 - 280.54253e-12 * t ** 5) / (1 + 16.879850e-3 * t)
    return rho / 1000.0


@dataclass
class Result:
    ok: bool
    steam_wt_pct: float = float("nan")
    steam_from_condensate_only_pct: float = float("nan")
    m_dry_g_h: float = float("nan")
    m_res_g_h: float = float("nan")
    m_cond_g_h: float = float("nan")
    q_dry_slpm: float = float("nan")
    pw_kpa: float = float("nan")
    rh_gas_pct: float = float("nan")
    flags: List[str] = field(default_factory=list)


def compute(td_sep_c: float, q_wet_slpm: float, ql_ul_min: float, t_gas_c: float,
            p_kpa: float = P_DEFAULT_KPA, m_dry_g_mol: float = M_DRY_DEFAULT,
            t_liquid_c: float = None) -> Result:
    """Book steps 8-11. t_liquid_c defaults to t_gas_c (density of the condensate)."""
    res = Result(ok=True)
    if t_liquid_c is None:
        t_liquid_c = t_gas_c

    # --- input sanity (quality flags)
    if not (0.0 < q_wet_slpm < 10.0):
        res.flags.append("FT_RANGE")
    if ql_ul_min < 0.0 or ql_ul_min > 1000.0:
        res.flags.append("LFT_RANGE")
    if not (-20.0 < td_sep_c < 120.0):
        res.flags.append("TD_RANGE")
    if res.flags:
        res.ok = False
        return res

    # step 8: dew point -> partial pressure of water
    pw = psat_kpa(td_sep_c)
    if pw >= p_kpa:
        res.flags.append("PW_GE_P")
        res.ok = False
        return res
    res.pw_kpa = pw

    # step 9: dry flow and residual water (mole balance, no min() of formula 10.9)
    q_dry = q_wet_slpm * (1.0 - pw / p_kpa)
    n_dry = P_REF * (q_dry * 1e-3) / 60.0 / (R * T_REF)          # mol/s
    m_dry = n_dry * m_dry_g_mol * 3600.0                          # g/h
    m_res = n_dry * MW_WATER * 3600.0 * pw / (p_kpa - pw)         # g/h

    # step 10: condensate and steam fraction
    m_cond = ql_ul_min * 60.0 * rho_water_g_ml(t_liquid_c) / 1000.0   # g/h
    x = (m_cond + m_res) / (m_dry + m_cond + m_res)
    res.q_dry_slpm, res.m_dry_g_h, res.m_res_g_h, res.m_cond_g_h = q_dry, m_dry, m_res, m_cond
    res.steam_wt_pct = 100.0 * x
    res.steam_from_condensate_only_pct = 100.0 * m_cond / (m_dry + m_cond)

    # step 11: validity. RHgas = psat(Td,sep) / psat(Tgas)
    res.rh_gas_pct = 100.0 * pw / psat_kpa(t_gas_c)
    if td_sep_c > t_gas_c + TD_MARGIN_K:
        res.flags.append("TD_ABOVE_TGAS")       # flagged, not rejected (possible mist / unsaturated gas)
    return res


def late_condensation_delta_pp(td_sep_c: float, q_wet_slpm: float, ql_ul_min: float,
                               t_gas_c: float, t_cold_c: float, p_kpa: float = P_DEFAULT_KPA,
                               m_dry_g_mol: float = M_DRY_DEFAULT) -> float:
    """Change of Steam wt% [pp] if the gas cools to t_cold_c in the unmeasured cold line.
    The dry flow and the measured condensate stay as they are; the water that condenses after the
    measurement is not counted (book step 11, N975: 45 -> 40 C gives -1.27 pp)."""
    base = compute(td_sep_c, q_wet_slpm, ql_ul_min, t_gas_c, p_kpa, m_dry_g_mol)
    pc = psat_kpa(t_cold_c)
    n_dry = P_REF * (base.q_dry_slpm * 1e-3) / 60.0 / (R * T_REF)
    m_res_cold = n_dry * MW_WATER * 3600.0 * pc / (p_kpa - pc)
    x = (base.m_cond_g_h + m_res_cold) / (base.m_dry_g_h + base.m_cond_g_h + m_res_cold)
    return 100.0 * x - base.steam_wt_pct
