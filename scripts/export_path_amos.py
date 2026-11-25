"""Workbooks for AMOS / SmartPLS: (1) data, one sheet per site (AMOS multi-group = one sheet per group);
(2) reference results from path_analysis_multisite.py with an Arabic guide."""
import os
import pandas as pd

R = os.path.join(os.path.dirname(__file__), '..', 'results', 'path_multisite')
D = pd.read_csv(os.path.join(R, 'path_dataset.csv'))
cols = ['date', 'site', 'year', 'month', 'season', 'Tmax', 'Tmin', 'Tdew', 'ea', 'VPD', 'Rs', 'u2',
        'ET0_rad', 'ET0_aero', 'ET0', 'Tmax_n', 'Tmin_n', 'Tdew_n', 'VPD_n', 'Rs_n', 'u2_n', 'ET0_n',
        'dTmax', 'dTmin', 'dTdew', 'dVPD', 'dRs', 'du2', 'dET0', 'Rs_measured']
with pd.ExcelWriter(os.path.join(R, 'path_data_for_AMOS.xlsx'), engine='openpyxl') as xw:
    for s, g in D.groupby('site', sort=False):
        g[cols].round(4).to_excel(xw, sheet_name=s[:31], index=False)
guide = [
    ('الهدف', 'إثبات أن الرياح عامل مستقل في ET₀ وأن خطأها ينتقل إلى ET₀ دون أن يمتصه متغير آخر، وأن جزءًا من الخطأ متراكب (تفاعلي) لا جمعي.'),
    ('البيانات', 'ملف path_data_for_AMOS.xlsx: ورقة لكل موقع (للتحليل متعدد المجموعات في AMOS). القيم يومية. اللاحقة _n = ناسا؛ البادئة d = ناسا − المحطة.'),
    ('تنبيه', 'في غازي عنتاب وكلس الإشعاع غير مقاس (Rs_measured = 0): Rs = Rs_n و dRs = 0؛ يُحذف dRs من نماذج هذين الموقعين.'),
    ('تنبيه', 'ET0 = ET0_rad + ET0_aero تمامًا: لا تُدخل الثلاثة معًا في نموذج واحد (مصفوفة مفردة). استخدم إما ET0 وحده أو الحدّين.'),
    ('النموذج 1', 'محركات ET₀: Tmax, Tmin, Tdew, Rs, u2 ← ET0 (المتغيرات الخارجية مترابطة، u2 خارجي). مرجع النتائج: ورقة A.'),
    ('النموذج 2 (وسيط)', 'Tmax, Tmin, Tdew → VPD ؛ Rs, Tmax, Tmin → ET0_rad ؛ u2, VPD → ET0_aero. يبيّن أن الرياح تعمل فقط عبر الحد الهوائي وأن أثرها يتضاعف مع VPD.'),
    ('النموذج 3 (الخطأ)', 'dTmax, dTmin, dTdew, dRs, du2 → dET0، متعدد المجموعات (المواقع الأربعة): اختبر تساوي مسار du2 بين المواقع. مرجع النتائج: ورقة B.'),
    ('الإحصاء', 'n كبير (حتى 12,585 يومًا) فكاي-مربع دال دائمًا: اعتمد RMSEA و CFI. الأيام مترابطة ذاتيًا: Bootstrap بكتل سنوية أفضل من اليومي.'),
    ('المرجع', 'الأوراق A و B و C محسوبة هنا (Python) لمطابقة نتائج AMOS / SmartPLS / تطبيقك.'),
]
A = pd.read_csv(os.path.join(R, 'A_drivers.csv'))
B = pd.read_csv(os.path.join(R, 'B_error_paths.csv'))
Cb = pd.read_csv(os.path.join(R, 'C_error_budget.csv'))
W = pd.read_csv(os.path.join(R, 'wind_correlation_with_inputs.csv'))
with pd.ExcelWriter(os.path.join(R, 'path_reference_results_ar.xlsx'), engine='openpyxl') as xw:
    pd.DataFrame(guide, columns=['البند', 'الشرح']).to_excel(xw, sheet_name='دليل', index=False)
    W.rename(columns={'Unnamed: 0': 'site'}).to_excel(xw, sheet_name='ارتباط الرياح', index=False)
    A.to_excel(xw, sheet_name='A محركات ET0', index=False)
    B.to_excel(xw, sheet_name='B مسارات الخطأ', index=False)
    Cb.to_excel(xw, sheet_name='C ميزانية الخطأ', index=False)
    for ws in xw.book.worksheets:
        ws.sheet_view.rightToLeft = True
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 16
    xw.book['دليل'].column_dimensions['B'].width = 120
print('ok')
