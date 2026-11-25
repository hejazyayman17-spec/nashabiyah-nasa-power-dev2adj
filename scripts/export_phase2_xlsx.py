"""Arabic Excel summary of Phase-2 Met-station results (run after phase2_met_stations.py)."""
import os
import pandas as pd

R = os.path.join(os.path.dirname(__file__), '..', 'results', 'phase2')
AR = {'Homs': 'حمص', 'Latakia': 'اللاذقية', 'Quneitra': 'القنيطرة', 'Tartous': 'طرطوس'}
S = pd.read_csv(os.path.join(R, 'stations_summary.csv'))
MO = pd.read_csv(os.path.join(R, 'monthly_errors.csv'))
V = pd.read_csv(os.path.join(R, 'validation.csv'))
CO = pd.read_csv(os.path.join(R, 'harmonic_coefficients.csv'))
ET = pd.read_csv(os.path.join(R, 'et0_effects_monthly.csv'))
for df in (S, MO, V, CO, ET):
    df['station'] = df.station.map(AR)
out = os.path.join(R, 'phase2_met_stations_ar.xlsx')
with pd.ExcelWriter(out, engine='openpyxl') as xw:
    S.rename(columns={'station': 'المحطة', 'elev_station': 'ارتفاع المحطة م', 'elev_cell': 'ارتفاع خلية ناسا م',
                      'dz_cell_minus_station': 'الفرق م', 'elev_corr_T': 'تصحيح الارتفاع للحرارة °م',
                      'elev_corr_Tdew': 'تصحيح الارتفاع لنقطة الندى °م', 'days': 'عدد الأيام',
                      'qc_T_removed': 'حرارة مستبعدة', 'qc_RH_removed': 'رطوبة مستبعدة',
                      'qc_T_outliers': 'قيم شاذة', 'period': 'الفترة'}).to_excel(xw, sheet_name='ملخص المحطات', index=False)
    names = {'tmax': 'العظمى', 'tmin': 'الصغرى', 'tdew': 'نقطة الندى', 'rs_ratio': 'نسبة الإشعاع'}
    for v, nm in names.items():
        t = MO[MO.variable == v].pivot(index='station', columns='month', values='error_total').round(2)
        t.index.name = 'المحطة − ناسا' if v != 'rs_ratio' else 'المحطة ÷ ناسا'
        t.to_excel(xw, sheet_name=f'خطأ شهري - {nm}')
        if v != 'rs_ratio':
            t = MO[MO.variable == v].pivot(index='station', columns='month', values='residual_regional_local').round(2)
            t.index.name = 'المتبقي بعد الارتفاع'
            t.to_excel(xw, sheet_name=f'بعد الارتفاع - {nm}')
    V.round(3).to_excel(xw, sheet_name='التحقق', index=False)
    CO.round(4).to_excel(xw, sheet_name='معاملات معادلة يوم السنة', index=False)
    ET.round(2).to_excel(xw, sheet_name='أثر على ET0', index=False)
    for ws in xw.book.worksheets:
        ws.sheet_view.rightToLeft = True
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 14
print(out)
