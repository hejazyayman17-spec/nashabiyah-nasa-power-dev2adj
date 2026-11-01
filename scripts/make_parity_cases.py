"""Reference cases for the C# library (dotnet/GCSAR.ClimateCorrection.Tests).

An independent Python implementation of the same rules (cell -> region -> raw; wind: measured > cell
equation of the same site type > default factor), using nashpower.fao56 and nashpower.harmonic.
The C# port must reproduce every number to 1e-9 (relative)."""
import json
import math
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import io                                                    # noqa: E402
from nashpower.fao56 import clear_sky_radiation, es, extraterrestrial_radiation, psychrometric_constant  # noqa: E402
from nashpower.harmonic import evaluate                                     # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), '..')
M = json.load(open(os.path.join(ROOT, 'dotnet', 'GCSAR.ClimateCorrection', 'Data', 'correction_coefficients.json'), encoding='utf-8'))


def centre(lat, lon):
    return round(0.5 * math.floor(lat / 0.5 + 0.5), 4), round(0.625 * math.floor(lon / 0.625 + 0.5), 4)


def pm_terms(tmax, tmin, ea, rs, u2, rso, z):
    g = psychrometric_constant(z)
    T = (tmax + tmin) / 2
    esd = (es(tmax) + es(tmin)) / 2
    dl = 4098 * es(T) / (T + 237.3) ** 2
    rnl = 4.903e-9 * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2 * (0.34 - 0.14 * math.sqrt(ea)) \
        * (1.35 * min(max(rs / rso, 0.25), 1.0) - 0.35)
    den = dl + g * (1 + 0.34 * u2)
    return 0.408 * dl * (0.77 * rs - rnl) / den, g * 900 / (T + 273) * u2 * (esd - ea) / den


def resolve(lat, lon, site_type, measured=None):
    c0 = centre(lat, lon)
    cell = next((c for c in M['cells'] if abs(c['cell_lat'] - c0[0]) < 1e-6 and abs(c['cell_lon'] - c0[1]) < 1e-6), None)
    reg = None
    if cell is None:
        reg = next((r for r in M['regions'] if r['bbox'][0] <= lat <= r['bbox'][2] and r['bbox'][1] <= lon <= r['bbox'][3]), None)
    level = 3 if cell else 2 if reg else 1
    if measured is not None:
        ws, wf, wu = 'measured', measured, 0.0
    elif cell and cell['u2'] and cell['site_type'] == site_type:
        ws, wf, wu = 'cell', 1.0, 0.0
    else:
        d = M['wind_defaults'][site_type]
        ws, wf, wu = 'default', d['factor'], d['uncertainty_pct']
    nwarn = sum(l['lat'][0] <= lat <= l['lat'][1] and l['lon'][0] <= lon <= l['lon'][1] for l in M['limits'])
    nwarn += len(cell['notes_ar']) if cell else 0
    nwarn += 1 if (cell and cell['u2'] and ws == 'default') else 0
    nwarn += 1 if level == 1 else 0
    nwarn += 1 if ws == 'default' else 0
    return dict(level=level, cell=cell, reg=reg, ws=ws, wf=wf, wu=wu, nwarn=nwarn)


def correct(site, day):
    r = resolve(site['lat'], site['lon'], site['site_type'], site.get('measured'))
    doy = pd.Timestamp(day['date']).dayofyear
    src = r['cell'] or r['reg'] or {}
    add = lambda k, x: x + float(evaluate(src[k], [doy])[0]) if src.get(k) else x            # noqa: E731
    tmax, tmin = add('tmax', day['tmax']), add('tmin', day['tmin'])
    tdew = min(add('tdew', day['tdew']), tmin)
    rs = day['rs'] * float(evaluate(r['cell']['rs'], [doy])[0]) if (r['cell'] and r['cell']['rs']) else day['rs']
    u2 = day['ws2m'] * float(evaluate(r['cell']['u2'], [doy])[0]) if r['ws'] == 'cell' else day['ws2m'] * r['wf']
    Ra, _ = extraterrestrial_radiation(doy, site['lat'])
    rso = clear_sky_radiation(Ra, site['elev'])
    raw = sum(pm_terms(day['tmax'], day['tmin'], es(min(day['tdew'], day['tmin'])), day['rs'], day['ws2m'], rso, site['elev']))
    rad, aero = pm_terms(tmax, tmin, es(tdew), rs, u2, rso, site['elev'])
    month = pd.Timestamp(day['date']).month
    if r['level'] == 3 and r['cell']['et0_rmse_mm_monthly'] and len(r['cell']['et0_rmse_mm_monthly']) == 12:
        base = r['cell']['et0_rmse_mm_monthly'][month - 1]
    elif r['level'] == 2:
        base = M['uncertainty_defaults']['regional_mm']
    else:
        base = M['uncertainty_defaults']['raw_t_rh_mm']
    unc = math.sqrt(base ** 2 + (r['wu'] / 100 * aero) ** 2)
    return dict(tmax=tmax, tmin=tmin, tdew=tdew, rs=rs, u2=u2, et0_raw=raw, et0=rad + aero, unc=unc,
                level=r['level'], wind_source=r['ws'], n_warnings=r['nwarn'])


SITES = [  # name, lat, lon, elevation, site type, measured wind factor, NASA file supplying the input days
    ('Al-Nashabiyah', 33.5097, 36.4831, 618, 'protected', None, 'power_nashabiyah_2024-01_2026-04.csv'),
    ('Damascus airport (exposed, same cell)', 33.4115, 36.5156, 616, 'exposed', None, 'power_nashabiyah_2024-01_2026-04.csv'),
    ('Mafraq (cell wind equation)', 32.356, 36.259, 683, 'ordinary', None, 'power_gsod_032d37N_036d25E.csv'),
    ('Latakia coast', 35.52, 35.78, 7, 'ordinary', None, 'power_latakia_1995_2026.csv'),
    ('Palmyra', 34.557, 38.317, 403, 'ordinary', None, 'power_gsod_034d56N_038d32E.csv'),
    ('Badia, no station (regional)', 33.9, 38.9, 650, 'ordinary', None, 'power_gsod_034d56N_038d32E.csv'),
    ('Suwayda (no cell, warning)', 32.709, 36.566, 1000, 'ordinary', None, 'power_gsod_032d37N_036d25E.csv'),
    ('Ghab (warnings)', 35.5, 36.35, 180, 'ordinary', None, 'power_hama_cell_035d13N_036d66E.csv'),
    ('Hama, measured wind 0.80', 35.12, 36.70, 300, 'ordinary', 0.80, 'power_hama_cell_035d13N_036d66E.csv'),
    ('Golan', 33.125, 35.8222, 941, 'ordinary', None, 'power_quneitra_1995_2026.csv'),
]
DATES = ['2024-01-15', '2024-04-10', '2024-07-20', '2024-10-05', '2025-12-31']
cases = []
for name, lat, lon, z, st, meas, fn in SITES:
    nasa = io.read_power(fn)
    site = dict(name=name, lat=lat, lon=lon, elev=z, site_type=st, measured=meas)
    for dt in DATES:
        row = nasa.loc[dt]
        day = dict(date=dt, tmax=float(row.T2M_MAX), tmin=float(row.T2M_MIN), tdew=float(row.T2MDEW),
                   rs=float(row.ALLSKY_SFC_SW_DWN), ws2m=float(row.WS2M))
        cases.append(dict(site=site, day=day, expected=correct(site, day)))
out = os.path.join(ROOT, 'dotnet', 'GCSAR.ClimateCorrection.Tests', 'parity_cases.json')
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(cases, open(out, 'w'), indent=1)
print(out, len(cases))
for c in cases[::5]:
    e = c['expected']
    print(f"{c['site']['name']:40s} L{e['level']} {e['wind_source']:8s} ET0 raw {e['et0_raw']:.3f} -> {e['et0']:.3f} ±{e['unc']:.3f}  warnings {e['n_warnings']}")
