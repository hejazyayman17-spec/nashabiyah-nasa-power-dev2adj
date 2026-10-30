"""Readable Arabic workbook of results/monthly_agreement.csv -> results/monthly_agreement.xlsx"""
import os
import sys

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower import config as C   # noqa: E402

df = pd.read_csv(os.path.join(C.RESULTS, 'monthly_agreement.csv'))
MONTHS = {'1': 'كانون الثاني', '2': 'شباط', '3': 'آذار', '4': 'نيسان', '5': 'أيار', '6': 'حزيران', '7': 'تموز',
          '8': 'آب', '9': 'أيلول', '10': 'تشرين الأول', '11': 'تشرين الثاني', '12': 'كانون الأول', 'all': 'كل الأشهر'}
NAMES = {'Tmax (°C)': 'الحرارة العظمى °C', 'Tmin (°C)': 'الحرارة الصغرى °C', 'Tdew (°C)': 'نقطة الندى °C',
         'Rs (MJ/m2/d)': 'الإشعاع MJ/m²/يوم', 'u2 (m/s)': 'الرياح على 2 م م/ث', 'ET0 (mm/d)': 'البخر-نتح المرجعي مم/يوم'}
FTYPE = {'add': 'يُضاف إلى قيمة ناسا', 'mult': 'تُضرب به قيمة ناسا', '': 'محسوب من المتغيرات المصححة'}
HEAD = ['الشهر', 'عدد الأيام', 'متوسط المحطة', 'الارتباط r', 'التوافق d (خام)', 'الانحياز MBE (خام)', 'RMSE (خام)',
        'معامل التصحيح', 'الانحياز MBE (مصحح)', 'RMSE (مصحح)', 'التوافق d (مصحح)']
COLS = ['month', 'n_days', 'mean_station', 'r', 'd_raw', 'MBE_raw', 'RMSE_raw', 'factor', 'MBE_corrected', 'RMSE_corrected', 'd_corrected']
F = 'Arial'
hdr_font, hdr_fill = Font(name=F, bold=True, color='FFFFFF'), PatternFill('solid', fgColor='1F4E3D')
tot_fill = PatternFill('solid', fgColor='E2EFDA')

NOTES = [
    'كيف تُقرأ الجداول',
    'بيانات التحقق: محطة النشابية الإلكترونية 2024–2026 بعد ضبط الجودة. تُجمَّع كل الأيام الصالحة للشهر نفسه من السنوات الثلاث.',
    'الارتباط r يقيس تشابه التذبذب اليومي داخل الشهر، ولا يتأثر بالانحياز؛ لذلك لا يتغير بالتصحيح الجمعي أو الضربي.',
    'الارتباط الشهري أخفض طبيعيًا من الارتباط السنوي: داخل الشهر الواحد يكون مدى القيم ضيقًا، فيصعب الارتباط. الحكم يكون على RMSE والانحياز ومؤشر d معًا.',
    'مؤشر Willmott d بين 0 و1: فوق 0.9 توافق ممتاز، 0.8–0.9 جيد، 0.6–0.8 مقبول، دون 0.6 ضعيف.',
    'الانحياز MBE = ناسا − المحطة: السالب يعني أن ناسا أقل من المحطة.',
    'معامل الحرارة ونقطة الندى جمعي (درجات تُضاف). معامل الإشعاع والرياح ضربي (نسبة).',
    'مصدر المعاملات: Tmax ونقطة الندى من مطار دمشق 2000–2017؛ Tmin والإشعاع من محطة النشابية اليدوية 2002–2008؛ الرياح من المحطة الإلكترونية نفسها بإسقاط سنة.',
    'الإشعاع: الأشهر التي كان فيها حساس المحطة متسخًا مستبعدة (حزيران وتموز كليًا). قيم أيار وآب ما زالت متأثرة بالاتساخ، فلا يُعتمد عليها في تقييم ناسا.',
    'البخر-نتح: يُحسب فقط في الأيام التي تكتمل فيها كل المدخلات بإشعاع موثوق؛ لذلك لا تتوفر قيم لحزيران وتموز.',
]

wb = Workbook()
ws0 = wb.active
ws0.title = 'كيف تقرأ الجداول'
ws0.sheet_view.rightToLeft = True
ws0.column_dimensions['A'].width = 130
for i, t in enumerate(NOTES, 1):
    c = ws0.cell(i, 1, t)
    c.font = Font(name=F, bold=(i == 1), size=13 if i == 1 else 11)
    c.alignment = Alignment(wrap_text=True)

for var, g in df.groupby('variable', sort=False):
    ws = wb.create_sheet(NAMES[var].split(' ')[0] + ' ' + NAMES[var].split(' ')[1] if var.startswith('ET0') else NAMES[var].replace('/', '-')[:28])
    ws.sheet_view.rightToLeft = True
    ftype = g.factor_type.fillna('').iloc[0]
    ws.cell(1, 1, f'{NAMES[var]} — معامل التصحيح: {FTYPE[ftype]}').font = Font(name=F, bold=True, size=12)
    for j, h in enumerate(HEAD, 1):
        c = ws.cell(3, j, h)
        c.font, c.fill = hdr_font, hdr_fill
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for i, (_, r) in enumerate(g.iterrows(), 4):
        for j, col in enumerate(COLS, 1):
            v = r[col]
            if col == 'month':
                v = MONTHS[str(v)]
            elif pd.isna(v):
                v = None
            elif col == 'n_days':
                v = int(v)
            else:
                v = round(float(v), 2)
            c = ws.cell(i, j, v)
            c.font = Font(name=F, bold=(str(r['month']) == 'all'))
            if str(r['month']) == 'all':
                c.fill = tot_fill
            if col not in ('month', 'n_days'):
                c.number_format = '0.00'
    last = 3 + len(g) - 1          # exclude the 'all' row from colour scales
    for col_letter in ('D', 'E', 'K'):
        ws.conditional_formatting.add(f'{col_letter}4:{col_letter}{last}', ColorScaleRule(
            start_type='num', start_value=0.4, start_color='F8696B', mid_type='num', mid_value=0.8,
            mid_color='FFEB84', end_type='num', end_value=1, end_color='63BE7B'))
    for k, w in enumerate([14, 9, 11, 10, 11, 12, 10, 12, 12, 10, 11], 1):
        ws.column_dimensions[get_column_letter(k)].width = w
    ws.row_dimensions[3].height = 34
    ws.freeze_panes = 'B4'

out = os.path.join(C.RESULTS, 'monthly_agreement.xlsx')
wb.save(out)
print(out)
