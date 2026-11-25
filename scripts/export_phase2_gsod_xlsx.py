"""Arabic Excel summary of the Badia/Jazira GSOD analysis (run after phase2_gsod_stations.py)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import io                    # noqa: E402
from nashpower.fao56 import wind_to_2m      # noqa: E402
from nashpower.gsod import read_gsod        # noqa: E402

R = os.path.join(os.path.dirname(__file__), '..', 'results', 'phase2_gsod')
S = pd.read_csv(os.path.join(R, 'stations_summary.csv'))
AR = dict(zip(S.name, S.name_ar))
MO = pd.read_csv(os.path.join(R, 'monthly_errors.csv'))
ET = pd.read_csv(os.path.join(R, 'et0_monthly.csv'))
TR = pd.read_csv(os.path.join(R, 'regional_transfer.csv'))
CO = pd.read_csv(os.path.join(R, 'harmonic_coefficients.csv'))

# yearly wind ratio (homogeneity evidence)
wy = {}
for _, r in S.iterrows():
    g = read_gsod(str(r.id))
    n = io.read_power(f"power_gsod_{[c for c in os.listdir(os.path.join(io.RAW, 'nasa_power')) if c.startswith('power_gsod_') and abs(float(c[11:17].replace('d', '.').rstrip('N')) - r.lat) < 0.02][0][11:]}")
    j = pd.concat([wind_to_2m(g.u10, 10), n.WS2M], axis=1, join='inner').dropna()
    wy[AR[r['name']]] = j.iloc[:, 0].groupby(j.index.year).sum() / j.iloc[:, 1].groupby(j.index.year).sum()
WY = pd.DataFrame(wy).T.round(2)

out = os.path.join(R, 'phase2_badia_jazira_ar.xlsx')
with pd.ExcelWriter(out, engine='openpyxl') as xw:
    S.assign(name=S.name_ar).drop(columns=['name_ar']).rename(columns={
        'name': 'المحطة', 'region': 'الإقليم', 'elev': 'ارتفاع المحطة', 'elev_cell': 'ارتفاع خلية ناسا',
        'dz_cell_minus_station': 'الفرق م', 'elev_corr_T': 'تصحيح الارتفاع °م', 'years': 'السنوات',
        'qc_outliers': 'قيم شاذة', 'wind_ratio_year': 'نسبة الرياح (غير موثوقة)'}).round(2).to_excel(xw, sheet_name='ملخص', index=False)
    for v, nm in (('tmax', 'العظمى'), ('tmin', 'الصغرى'), ('tdew', 'نقطة الندى'), ('u2_ratio', 'نسبة الرياح')):
        t = MO[MO.variable == v].pivot_table(index='station', columns='month', values='error_total', sort=False).round(2)
        t.index = t.index.map(AR)
        t.to_excel(xw, sheet_name=f'خطأ شهري - {nm}')
    WY.to_excel(xw, sheet_name='تجانس الرياح سنويًا')
    t = ET.pivot_table(index='station', columns='month', values='TRH_bias%_nasa', sort=False).round(1)
    t.index = t.index.map(AR)
    t.to_excel(xw, sheet_name='انحياز ET0 حرارة ورطوبة %')
    ET[ET.month == 'year'].assign(station=lambda x: x.station.map(AR)).round(2).to_excel(xw, sheet_name='ET0 سنوي', index=False)
    TR.assign(station=TR.station.map(AR)).round(2).to_excel(xw, sheet_name='انتقال المعادلة الإقليمية', index=False)
    CO.round(4).to_excel(xw, sheet_name='معاملات المعادلات', index=False)
    for ws in xw.book.worksheets:
        ws.sheet_view.rightToLeft = True
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 13
print(out)
print(WY.to_string())
