<div dir="rtl">

# تقييم بيانات NASA POWER وتصحيحها بالرصد الأرضي في سورية

مشروع بحثي في الهيئة العامة للبحوث العلمية الزراعية (GCSAR) – إدارة بحوث الموارد الطبيعية.
يقيّم دقة بيانات NASA POWER المناخية اليومية، ويشتق معاملات تصحيحها من محطات أرضية، ويختبر أثرها على البخر-نتح المرجعي (ET₀) بطريقة FAO-56 Penman-Monteith.

- **المرحلة الأولى (جارية):** محطة النشابية – ريف دمشق (33.503°ش، 36.487°ق، 618 م).
- **المرحلة الثانية (مخطط لها):** محطات الهيئة في بقية المحافظات بالمنهجية نفسها.

## تصميم المرحلة الأولى

| الدور | المصدر | الفترة |
|---|---|---|
| معايرة معاملات Tmax وTdew | مطار دمشق الدولي | 2000–2017 |
| معايرة معاملات Tmin والإشعاع | محطة النشابية اليدوية | 2002–2008 |
| تحقق مستقل | محطة النشابية الإلكترونية (بعد ضبط الجودة) | 2024–2026 |
| المنتج المُقيَّم | NASA POWER (خلية MERRA-2 ارتفاعها 1072 م) | 2000–2026 |

## النتائج الحالية (تتحدث مع تقدم العمل)

ET₀ من ناسا مقابل ET₀ المحطة الإلكترونية، 590 يومًا بإشعاع موثوق:

| السيناريو | الانحياز | RMSE مم/يوم | خطأ أسبوعي | خطأ شهري |
|---|---|---|---|---|
| ناسا الخام | 0.0% (تعويض خطأين) | 0.65 | 13.8% | 12.3% |
| تصحيح الحرارة والإشعاع ونقطة الندى | +9.1% | 0.64 | 13.8% | 11.6% |
| تصحيح كامل مع الرياح | −1.0% | 0.46 | 7.7% | 5.1% |

التفاصيل في `results/` وفي `docs/`. طريقة استخدام تطبيق الويب ومنهجية التصحيح خطوة بخطوة في `docs/operating_guide_ar.md`.

## تشغيل التحليل

```bash
pip install -r requirements.txt
python scripts/run_phase1.py      # يعيد بناء كل المخرجات من data/raw
python -m pytest tests            # يتحقق من تطبيق FAO-56 على المثال 18
```

## بنية المستودع

```
data/raw/          البيانات الأصلية كما وردت (انظر data/README.md)
data/processed/    السلسلة اليومية المصححة للمحطة الإلكترونية
src/nashpower/     الوحدات: fao56 · io · station · correction · config
scripts/           خط المعالجة
results/           المعاملات وجداول التحقق
docs/              المنهجية وتقرير ضبط جودة المحطة وسجل العمل
app/               تطبيق الويب لحساب ET₀ المصحح (انظر docs/operating_guide_ar.md)
tests/             اختبارات
```

## ملاحظة على البيانات

البيانات الأرضية ملك للهيئة العامة للبحوث العلمية الزراعية ومطار دمشق، والمستودع خاص. لا تُنشر البيانات أو يُفتح المستودع للعموم دون موافقة الجهات المالكة.

</div>

---

**English summary.** Evaluation and bias correction of NASA POWER daily data against ground stations in Syria (GCSAR). Phase 1: Al-Nashabiyah (Rural Damascus). Correction factors are derived from Damascus Airport (2000–2017) and the manual station (2002–2008) and validated independently on the QC'd electronic station (2024–2026). Full correction (temperature, radiation, dew point, wind) brings FAO-56 ET₀ bias to −1% (daily RMSE 0.46 mm/d; 5% monthly error). Run `python scripts/run_phase1.py` to reproduce all outputs.
