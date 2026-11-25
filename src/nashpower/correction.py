"""Monthly correction factors for NASA POWER and the statistics used to evaluate them."""
import numpy as np
import pandas as pd

from . import config as C
from .qc import rolling_median_days
from .fao56 import angstrom, ea_from_rh, es, extraterrestrial_radiation, tdew_from_ea


# ---------------------------------------------------------------- statistics
def metrics(obs, sim):
    m = obs.notna() & sim.notna()
    o, s = obs[m], sim[m]
    e = s - o
    r = o.corr(s)
    rmse = float(np.sqrt((e ** 2).mean()))
    return {
        'n': int(m.sum()), 'mean_obs': o.mean(), 'mean_sim': s.mean(), 'r': r,
        'MBE': e.mean(), 'MAE': e.abs().mean(), 'RMSE': rmse, 'nRMSE_%': 100 * rmse / o.mean(),
        'd_Willmott': 1 - (e ** 2).sum() / ((np.abs(s - o.mean()) + np.abs(o - o.mean())) ** 2).sum(),
        'NSE': 1 - (e ** 2).sum() / ((o - o.mean()) ** 2).sum(),
        'KGE': 1 - np.sqrt((r - 1) ** 2 + (s.std() / o.std() - 1) ** 2 + (s.mean() / o.mean() - 1) ** 2),
    }


def rain_skill(obs, sim, thr=1.0):
    j = pd.concat([obs, sim], axis=1).dropna()
    o, s = j.iloc[:, 0] >= thr, j.iloc[:, 1] >= thr
    H, M, F = (o & s).sum(), (o & ~s).sum(), (~o & s).sum()
    return {'POD': H / (H + M), 'FAR': F / (H + F), 'CSI': H / (H + M + F), 'FBI': (H + F) / (H + M)}


# ---------------------------------------------------------------- factors
def airport_factors(ap, pw):
    """Additive monthly factors (station - NASA) from Damascus airport 2000-2017."""
    ap = ap[(ap.tmin <= ap.tmax) & (ap.rhmin <= ap.rhmax)].copy()
    ap['tdew'] = tdew_from_ea(ea_from_rh(ap.tmax, ap.tmin, ap.rhmax, ap.rhmin))
    j = ap.join(pw, how='inner')
    g = j.groupby(j.index.month)
    return pd.DataFrame({'Tmax': g.apply(lambda x: (x.tmax - x.T2M_MAX).mean()),
                         'Tmin_airport': g.apply(lambda x: (x.tmin - x.T2M_MIN).mean()),
                         'Tdew': g.apply(lambda x: (x.tdew - x.T2MDEW).mean())})


def paired_ratio(ground, nasa, by=None):
    """Monthly ratio of means, station/NASA, computed on the same days only (both values present)."""
    m = ground.notna() & nasa.notna()
    g, n = ground[m], nasa[m]
    by = g.index.month if by is None else by[m]
    return g.groupby(by).mean() / n.groupby(by).mean()


def manual_station_factors(st, pw, Tmax_factor):
    """Factors from the 2002-2008 manual station.

    Only mean temperature was preserved, so the site-specific Tmin factor is derived as
    Tmin_f = 2*Tmean_f - Tmax_f, with Tmax_f transferred from the airport (regional bias).
    Rs is estimated from Campbell-Stokes sunshine with FAO Angstrom coefficients.
    """
    st = st.copy()
    st.loc[st.tmean > 45, 'tmean'] /= 10                          # dropped decimal point
    Ra, N = extraterrestrial_radiation(st.index.dayofyear.values, C.LAT)
    st.loc[st.sun_h > N + 0.2, 'sun_h'] = np.nan
    st['Rs'] = angstrom(st.sun_h, N, Ra)
    j = st.join(pw, how='inner')
    j['Tm_na'] = (j.T2M_MAX + j.T2M_MIN) / 2
    r = j.tmean - j.Tm_na
    j = j[(r - rolling_median_days(r)).abs() <= 8]   # spike filter
    g = j.groupby(j.index.month)
    f = pd.DataFrame({'Tmean': g.apply(lambda x: (x.tmean - x.Tm_na).mean()),
                      'Rs_ratio': paired_ratio(j.Rs, j.ALLSKY_SFC_SW_DWN),
                      'u2_ratio_2002_2008': paired_ratio(j.u2, j.WS2M)})
    f['Tmin'] = 2 * f.Tmean - Tmax_factor
    return f


def wind_factor_loyo(u2_station, ws2m_nasa):
    """Monthly u2 ratio (station/NASA) with leave-one-year-out; returns daily factor series and the all-years table."""
    d = pd.concat([u2_station.rename('s'), ws2m_nasa.rename('n')], axis=1)
    k = pd.Series(np.nan, index=d.index)
    valid = d.s.notna() & d.n.notna()                  # pair station and NASA on the same days
    for y in d.index.year.unique():
        tr = d[valid & (d.index.year != y)]
        km = paired_ratio(tr.s, tr.n)
        m = d.index.year == y
        k[m] = km.reindex(d.index.month[m]).values
    k_all = paired_ratio(d.s[valid], d.n[valid])
    k = k.fillna(pd.Series(k_all.reindex(d.index.month).values, index=d.index))
    return k, k_all
