"""Build the platform coefficient file (correction_coefficients.json) from the research results.

One entry per NASA POWER meteorological cell that holds a validated ground station, plus regional
fallbacks, the default wind factors and the limits of use. The C# library (dotnet/GCSAR.ClimateCorrection)
reads this file; scripts/make_parity_cases.py produces reference cases from the same file.

Equation (day of year d, w = 2*pi/365.25):  c(d) = a0 + a1 cos(wd) + b1 sin(wd) + a2 cos(2wd) + b2 sin(2wd)
  type 'add' : ground = NASA + c(d)      (Tmax, Tmin, Tdew, degC)
  type 'mult': ground = NASA * c(d)      (Rs, u2)
Cell centre: lat_c = 0.5 * floor(lat/0.5 + 0.5), lon_c = 0.625 * floor(lon/0.625 + 0.5).
"""
import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C                         # noqa: E402
from nashpower import io                                  # noqa: E402
from nashpower.gsod import read_gsod                      # noqa: E402
from nashpower.harmonic import fit_additive               # noqa: E402

R = C.RESULTS
K = ['a0', 'a1', 'b1', 'a2', 'b2']


def cell(lat, lon):
    return round(0.5 * math.floor(lat / 0.5 + 0.5), 4), round(0.625 * math.floor(lon / 0.625 + 0.5), 4)


def coef(df, key, var, col='station'):
    r = df[(df[col] == key) & (df.variable == var)]
    return [round(float(x), 4) for x in r[K].iloc[0]] if len(r) else None


gh = pd.read_csv(os.path.join(R, 'harmonic_coefficients.csv'))
gh['variable'] = gh.variable.str.split(' ').str[0]
met = pd.read_csv(os.path.join(R, 'phase2', 'harmonic_coefficients.csv'))
coast = pd.read_csv(os.path.join(R, 'phase2', 'coast_pooled_coefficients.csv'))
gs = pd.read_csv(os.path.join(R, 'phase2_gsod', 'harmonic_coefficients.csv'))
et_g = pd.read_csv(os.path.join(R, 'phase2_gsod', 'et0_monthly.csv'))
et_m = pd.read_csv(os.path.join(R, 'phase2', 'et0_effects_monthly.csv'))


def unc_gsod(st, col='TRH_rmse_corr'):
    """Monthly daily-RMSE of ET0 after correction, mm/d (temperature + humidity part; wind added in the engine)."""
    e = et_g[(et_g.station == st) & (et_g.month != 'year')].copy()
    e['month'] = e.month.astype(int)
    return [round(float(r[col]), 3) for _, r in e.sort_values('month').iterrows()]


def unc_met(st):
    e = et_m[(et_m.station == st) & (et_m.month != 'year')].copy()
    e['month'] = e.month.astype(int)
    return [round(float(r.rmse_doy), 3) for _, r in e.sort_values('month').iterrows()]


# Monthly ET0 RMSE after LOYO correction from the StatSuite export (run scripts/statsuite_export.py first)
ss = pd.read_csv(os.path.join(R, 'statsuite', 'monthly_rmse_corrected.csv'))


def unc_statsuite(site, var):
    s = ss[(ss.site == site) & (ss.variable == var)].set_index('month').RMSE.reindex(range(1, 13))
    # months without pairs (Nashabiyah Jun-Jul: no complete Rs/wind days): circular linear interpolation
    s = pd.concat([s, s, s]).reset_index(drop=True).interpolate().iloc[12:24]
    return [round(float(x), 3) for x in s]


# Hama cell: fitted here from GSOD Hama (the Hama-cell script reported but did not store coefficients)
hm = read_gsod('40030099999')[['tmax', 'tmin', 'tdew']].join(io.read_power('power_hama_cell_035d13N_036d66E.csv'), how='inner')
hm.loc[hm.tdew > hm.tmin + 3, 'tdew'] = np.nan
D = hm.index.dayofyear.values
hama = {v: [round(float(x), 4) for x in fit_additive(D, hm[v].values, hm[nv].values)]
        for v, nv in (('tmax', 'T2M_MAX'), ('tmin', 'T2M_MIN'), ('tdew', 'T2MDEW'))}

cells = []


def add_cell(name_ar, name, lat, lon, station, region, eq, wind=None, rs=None, unc=None, site_type='ordinary',
             validated=True, notes=None):
    la, lo = cell(lat, lon)
    cells.append({'id': f'{la}_{lo}', 'name_ar': name_ar, 'name': name, 'cell_lat': la, 'cell_lon': lo,
                  'reference_station': station, 'region': region, 'site_type': site_type,
                  'tmax': eq.get('tmax'), 'tmin': eq.get('tmin'), 'tdew': eq.get('tdew'),
                  'rs': rs, 'u2': wind, 'et0_rmse_mm_monthly': unc,
                  'validated': validated, 'notes_ar': notes or []})


add_cell('الغوطة (النشابية)', 'Ghouta', 33.5097, 36.4831, 'Al-Nashabiyah electronic 2024-26 + airport + manual', 'Barada-Awaj',
         {'tmax': coef(gh, 'Tmax', 'Tmax', 'variable'), 'tmin': coef(gh, 'Tmin', 'Tmin', 'variable'), 'tdew': coef(gh, 'Tdew', 'Tdew', 'variable')},
         wind=coef(gh, 'u2', 'u2', 'variable'), rs=coef(gh, 'Rs', 'Rs', 'variable'), unc=unc_statsuite('Nashabiyah', 'ET0'), site_type='protected',
         notes=['معامل الرياح من موقع محمي بالأشجار؛ لموقع مكشوف (مثل المطار) أدخل معامل رياح مقاسًا أو اختر نوع موقع مكشوف'])
add_cell('الجولان (القنيطرة)', 'Golan', 33.125, 35.8222, 'Quneitra Met 1995-2022 (+Har-Knaan, station A)', 'Yarmouk',
         {v: coef(met, 'Quneitra', v) for v in ('tmax', 'tmin', 'tdew')}, unc=unc_met('Quneitra'),
         notes=['العظمى خاصية الخلية؛ الصغرى تختلف حتى 3°م حسب الموضع (هضبة/قمة)'])
add_cell('حمص', 'Homs', 34.7292, 36.725, 'Homs Met 1995-2022', 'Orontes',
         {v: coef(met, 'Homs', v) for v in ('tmax', 'tmin', 'tdew')}, unc=unc_met('Homs'))
add_cell('حماة (تيزين، حماة)', 'Hama', 35.117, 36.75, 'Hama GSOD 1990-2024 (Tizin agrees)', 'Orontes', hama,
         unc=unc_statsuite('Hama', 'ET0_TRH'),
         notes=['لا تشمل الغاب ومصياف (الخلية الغربية)'])
for nm_ar, nm, lat, lon in (('اللاذقية', 'Latakia', 35.5236, 35.7792), ('طرطوس', 'Tartous', 34.8711, 35.8825)):
    add_cell(f'الساحل ({nm_ar})', f'Coast-{nm}', lat, lon, 'Latakia + Tartous Met 1995-2022 (pooled)', 'Coast',
             {v: coef(coast, 'coast (Latakia+Tartous)', v, 'region') for v in ('tmax', 'tmin', 'tdew')},
             rs=coef(met, 'Latakia', 'rs'), unc=unc_met(nm),
             notes=['السهل الساحلي غرب 35.9375° ق فقط؛ لا تُطبَّق على الجبال الساحلية'])
GS = [  # station, Arabic, lat, lon, region, own wind coefficients valid?
    ('Palmyra', 'تدمر', 34.557, 38.317, 'Badia', False), ('Deir ez-Zor', 'دير الزور', 35.285, 40.176, 'Badia', False),
    ('Abu Kamal', 'البوكمال', 34.417, 40.917, 'Badia', False), ('Raqqa', 'الرقة', 35.933, 39.017, 'Euphrates', False),
    ('Hasakah', 'الحسكة', 36.5, 40.75, 'Khabur', False), ('Qamishli', 'القامشلي', 37.021, 41.191, 'Khabur', False),
    ('Aleppo', 'حلب', 36.181, 37.224, 'Euphrates', False), ('Mafraq (JO)', 'حوران (المفرق)', 32.356, 36.259, 'Yarmouk', True),
    ('Irbid (JO)', 'وادي اليرموك الأدنى (إربد)', 32.55, 35.85, 'Yarmouk', False),
]
# Deir ez-Zor cell wind: GCSAR Al-Muraiyah research station 2002–2011 (scripts/gcsar_stations/fit_deir_wind.py, LOYO)
DEIR_W = json.load(open(os.path.join(R, 'gcsar_stations', 'deir_wind_equation.json'))) if os.path.exists(os.path.join(R, 'gcsar_stations', 'deir_wind_equation.json')) else None
for st, ar, lat, lon, reg, wind_ok in GS:
    notes = []
    if st == 'Irbid (JO)':
        notes.append('الخلية تضم وادي الأردن (متوسط ارتفاعها 149 م)؛ الصغرى على المرتفعات أدفأ')
    if st == 'Hasakah':
        notes.append('موقع مروي (الخابور): الرطوبة أعلى من ناسا حتى 6.5°م صيفًا')
    wind, unc, ref = (coef(gs, st, 'u2') if wind_ok else None), unc_gsod(st, 'rmse_corr_all' if wind_ok else 'TRH_rmse_corr'), f'{st} GSOD'
    if st == 'Deir ez-Zor' and DEIR_W:
        wind, unc, ref = DEIR_W['u2'], DEIR_W['et0_rmse_mm_monthly'], f'{st} GSOD (T, Tdew) + GCSAR Al-Muraiyah 2002-2011 (wind)'
        notes.append('الرياح من محطة المريعية البحثية (مزرعة، مترين، 2002–2011): نحو 0.47 من رياح ناسا صيفاً و0.6 شتاءً؛ تحقق بترك سنة خارجاً: انحياز ET₀ السنوي +4.5% مقابل +15.5% بالمعامل الافتراضي')
    add_cell(ar, st, lat, lon, ref, reg, {v: coef(gs, st, v) for v in ('tmax', 'tmin', 'tdew')},
             wind=wind, unc=unc, notes=notes)

regions = [
    {'id': 'Badia', 'name_ar': 'البادية (سوريا، الأردن، العراق)', 'bbox': [32.0, 36.9, 35.2, 41.5],
     'tmax': coef(gs, 'REGION Badia', 'tmax'), 'tmin': coef(gs, 'REGION Badia', 'tmin'), 'tdew': coef(gs, 'REGION Badia', 'tdew'),
     'evidence_ar': 'تنتقل إلى البادية الأردنية (+2.3%)؛ أربع محطات من ست ضمن ±4%'},
    {'id': 'Jazira', 'name_ar': 'الجزيرة', 'bbox': [35.6, 38.5, 37.4, 42.4],
     'tmax': coef(gs, 'REGION Jazira', 'tmax'), 'tmin': coef(gs, 'REGION Jazira', 'tmin'), 'tdew': coef(gs, 'REGION Jazira', 'tdew'),
     'evidence_ar': 'الانحياز السنوي −4.6% إلى +2.5% بترك محطة خارجًا؛ المواقع المروية تحتاج تعديلًا'},
]

wind_defaults = {
    'protected': {'factor': 0.72, 'uncertainty_pct': 15, 'evidence_ar': 'النشابية (محمي بالأشجار)'},
    'ordinary': {'factor': 0.67, 'uncertainty_pct': 15, 'evidence_ar': 'غازي عنتاب 0.67، كلس 0.63، المفرق 0.65، النشابية 0.72'},
    'exposed': {'factor': 1.10, 'uncertainty_pct': 20, 'evidence_ar': 'مطار حلب 0.96، مطار دمشق 1.25'},
}

limits = [
    {'id': 'coastal_mountains', 'lat': [34.75, 35.75], 'lon': [35.9375, 36.5625],
     'message_ar': 'جبال ساحلية: المعادلة الساحلية لا تنطبق؛ لا محطة مرجعية في هذه الخلايا'},
    {'id': 'ghab_masyaf', 'lat': [35.0, 35.9], 'lon': [36.2, 36.5],
     'message_ar': 'الغاب/مصياف: وادٍ منخفض عن خليته نحو 300 م — غير مختبر؛ يُتوقع أن تكون الصغرى أبرد من المصحَّحة'},
    {'id': 'suwayda', 'lat': [32.25, 33.0], 'lon': [36.5625, 37.1875],
     'message_ar': 'السويداء وجبل العرب: لا محطة أرضية في الخلية'},
]

out = {
    'schema_version': 1,
    'generated': date.today().isoformat(),
    'source': 'GCSAR — NASA POWER evaluation for Syria (nashabiyah-nasa-power)',
    'grid': {'meteorology': {'dlat': 0.5, 'dlon': 0.625}, 'radiation': {'dlat': 1.0, 'dlon': 1.0}},
    'equation': 'c(d)=a0+a1*cos(w*d)+b1*sin(w*d)+a2*cos(2*w*d)+b2*sin(2*w*d), w=2*pi/365.25; add: ground=NASA+c; mult: ground=NASA*c',
    'levels_ar': {'3': 'معادلة خلية فيها محطة مرجعية', '2': 'معادلة إقليمية', '1': 'ناسا خام + معامل رياح افتراضي', '0': 'ناسا خام'},
    # residual daily ET0 error (temperature + humidity part) when no cell equation applies, mm/d:
    # regional equation ~0.5 (Badia/Jazira leave-one-station-out RMSE 0.3-0.6); raw NASA ~0.8 (0.4-1.0 across stations)
    'uncertainty_defaults': {'regional_mm': 0.5, 'raw_t_rh_mm': 0.8, 'raw_wind_pct': 35},
    'cells': cells, 'regions': regions, 'wind_defaults': wind_defaults, 'limits': limits,
    'fao56': {'albedo': 0.23, 'angstrom_a': 0.25, 'angstrom_b': 0.5, 'G': 0.0, 'wind_height_nasa_m': 2},
}
p = os.path.join(os.path.dirname(__file__), '..', 'dotnet', 'GCSAR.ClimateCorrection', 'Data', 'correction_coefficients.json')
os.makedirs(os.path.dirname(p), exist_ok=True)
json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
missing = [(c['id'], k) for c in cells for k in ('tmax', 'tmin', 'tdew') if c[k] is None]
print(p, '| cells', len(cells), '| regions', len(regions), '| missing', missing)
print([c['id'] for c in cells])
