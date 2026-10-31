"""Readers for Phase-2 station files (coastal, interior, Quneitra).

Formats:
  * Met Directorate "statistics" export: station block headed by 'رمز المحطة: CODE',
    columns elev, lat d/m/s, lon d/m/s, name, date, RHmin, RHmax, Tmin, Tmax, rain.
  * GCSAR research-station yearly sheets: header row 0 in Arabic, column order differs
    between sheets (some sheets carry an extra RHmean or class-A column) -> read by header name.
"""
import os

import numpy as np
import pandas as pd

from . import config as C

P2 = os.path.join(C.RAW, 'phase2')

# Met Directorate stations in the 1995-2022 file (decimal degrees from the file's d/m/s)
MET_STATIONS = {
    'HOMS0055': dict(name='Homs', name_ar='حمص', lat=34.7292, lon=36.7250, elev=483),
    'LATA0440': dict(name='Latakia', name_ar='اللاذقية', lat=35.5236, lon=35.7792, elev=7),
    'QUNE0076': dict(name='Quneitra', name_ar='القنيطرة', lat=33.1250, lon=35.8222, elev=941),
    'TART0050': dict(name='Tartous', name_ar='طرطوس', lat=34.8711, lon=35.8825, elev=5),
}


def read_met_multi(path=None):
    """Met Directorate 4-station daily file -> long DataFrame indexed by (code, date)."""
    path = path or os.path.join(P2, 'met_directorate', 'met_4stations_homs_latakia_quneitra_tartous_1995_2022.xlsx')
    raw = pd.read_excel(path, header=None)
    code = raw[0].astype(str).str.extract(r'رمز المحطة:\s*(\w+)')[0].ffill()
    dt = pd.to_datetime(raw[9], errors='coerce')
    m = dt.notna()
    num = lambda c: pd.to_numeric(raw.loc[m, c], errors='coerce').values          # noqa: E731
    out = pd.DataFrame({'code': code[m].values, 'date': dt[m].values,
                        'rhmin': num(10), 'rhmax': num(12), 'tmin': num(13), 'tmax': num(14), 'rain': num(15)})
    return out.set_index(['code', 'date']).sort_index()


# header text -> variable (matched with 'startswith' after stripping)
_RS_MAP = [('الرطبة', 'twet'), ('الجافة', 'tdry'), ('نقطة الندى', 'tdew_obs'), ('ضغط بخار', 'ea_obs'),
           ('الرطوبة النسبية', 'rh_obs'), ('الحرارة العظمى', 'tmax'), ('الحرارة الصغرى', 'tmin'),
           ('النسبة المئوية للرطوبة النسبية الصغرى', 'rhmin'), ('النسبة المئوية للرطوبة االمتوسطة', 'rhmean'),
           ('النسبة المئوية للرطوبة النسبية الكبرى', 'rhmax'), ('السطوع', 'sun_h'), ('سرعة الرياح', 'u'),
           ('تبخر كلاس', 'pan_a'), ('التبخرa', 'pan_a'), ('الهطول الفعال', 'rain_eff'), ('الهطول', 'rain'),
           ('تبخر بلاني', 'ev_blaney'), ('تبخر إيفانوف', 'ev_ivanov'), ('تبخر بنمان', 'ev_penman')]


def _var(h):
    h = str(h).strip()
    for k, v in _RS_MAP:
        if h.startswith(k):
            return v
    return None


def read_research_station(path):
    """GCSAR research-station workbook (one sheet per year or block of years) -> daily DataFrame."""
    parts = []
    for s, q in pd.read_excel(path, sheet_name=None, header=None).items():
        names = [_var(h) for h in q.iloc[0]]
        dcol = [i for i, h in enumerate(q.iloc[0]) if str(h).strip() == 'التاريخ'][0]
        dt = pd.to_datetime(q.iloc[1:, dcol], errors='coerce')
        df = pd.DataFrame(index=dt)
        for i, n in enumerate(names):
            if n and n not in df:
                df[n] = pd.to_numeric(q.iloc[1:, i], errors='coerce').values
        df['sheet'] = s
        parts.append(df[df.index.notna() & (df.index.year >= 2000)])
    d = pd.concat(parts).sort_index()
    d = d[~d.index.duplicated(keep='first')]
    d.index.name = 'date'
    return d


def basic_qc(d):
    """Physical-range flags only (station-specific QC follows the Phase-1 procedure)."""
    f = pd.DataFrame(index=d.index)
    f['t_order'] = d.tmin > d.tmax
    f['t_range'] = (d.tmax > 50) | (d.tmin < -20)
    if {'rhmin', 'rhmax'} <= set(d):
        f['rh_order'] = d.rhmin > d.rhmax
        f['rh_range'] = (d.rhmin < 1) | (d.rhmax > 100)
    if 'sun_h' in d:
        from .fao56 import extraterrestrial_radiation
        _, N = extraterrestrial_radiation(d.index.dayofyear.values, 34.5)
        f['sun_gt_N'] = d.sun_h > N + 0.3
    return f
