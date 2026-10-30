"""FAO-56 reference evapotranspiration (Allen et al., 1998) — daily time step.

Equation numbers refer to FAO Irrigation and Drainage Paper 56.
"""
import numpy as np


def es(T):
    """Saturation vapour pressure, kPa (Eq. 11). T in degC."""
    return 0.6108 * np.exp(17.27 * T / (T + 237.3))


def tdew_from_ea(ea):
    """Dew point from actual vapour pressure (inverse of Eq. 11)."""
    x = np.log(ea / 0.6108)
    return 237.3 * x / (17.27 - x)


def ea_from_rh(tmax, tmin, rhmax, rhmin):
    """Actual vapour pressure from RHmax/RHmin (Eq. 17) — preferred when both are measured."""
    return (es(tmin) * rhmax / 100 + es(tmax) * rhmin / 100) / 2


def psychrometric_constant(z):
    """gamma, kPa/degC (Eqs. 7-8); z = station elevation, m."""
    P = 101.3 * ((293 - 0.0065 * z) / 293) ** 5.26
    return 0.000665 * P


def extraterrestrial_radiation(doy, lat_deg):
    """Ra (MJ m-2 d-1, Eq. 21) and daylight hours N (Eq. 34)."""
    lat = np.radians(lat_deg)
    dr = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
    dec = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    ws = np.arccos(-np.tan(lat) * np.tan(dec))
    Ra = 24 * 60 / np.pi * 0.0820 * dr * (ws * np.sin(lat) * np.sin(dec) + np.cos(lat) * np.cos(dec) * np.sin(ws))
    N = 24 / np.pi * ws
    return Ra, N


def clear_sky_radiation(Ra, z):
    """Rso (Eq. 37)."""
    return (0.75 + 2e-5 * z) * Ra


def angstrom(n, N, Ra, a=0.25, b=0.50):
    """Rs from sunshine duration (Eq. 35) with FAO default coefficients."""
    return (a + b * n / N) * Ra


def wind_to_2m(u_z, z_m):
    """Log-profile conversion to 2 m (Eq. 47). For 10 m the factor is 0.748."""
    return u_z * 4.87 / np.log(67.8 * z_m - 5.42)


def penman_monteith(tmax, tmin, ea, Rs, u2, Rso, z):
    """Daily ET0, mm/d (Eq. 6). Soil heat flux G = 0 at daily step; albedo 0.23."""
    gamma = psychrometric_constant(z)
    T = (tmax + tmin) / 2
    es_d = (es(tmax) + es(tmin)) / 2          # Eq. 12: mean of e°(Tmax), e°(Tmin)
    delta = 4098 * es(T) / (T + 237.3) ** 2   # Eq. 13
    sigma = 4.903e-9
    Rnl = sigma * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2 \
        * (0.34 - 0.14 * np.sqrt(ea)) * (1.35 * np.clip(Rs / Rso, 0.25, 1.0) - 0.35)   # Eq. 39
    Rn = 0.77 * Rs - Rnl
    return (0.408 * delta * Rn + gamma * 900 / (T + 273) * u2 * (es_d - ea)) / (delta + gamma * (1 + 0.34 * u2))


def hargreaves_samani(tmax, tmin, Ra):
    """Temperature-only ET0 (Hargreaves & Samani 1985; FAO-56 Eq. 52)."""
    return 0.0023 * 0.408 * Ra * ((tmax + tmin) / 2 + 17.8) * np.sqrt(np.clip(tmax - tmin, 0, None))
