<div dir="rtl">

# GCSAR.ClimateCorrection — مكتبة تصحيح بيانات ناسا للمنصة وGCSAR.CropModel

مكتبة C# واحدة (.NET 8، بلا أي حزمة خارجية) تأخذ يوم ناسا POWER وموقع الحقل، وتعيد الحرارة والرطوبة والإشعاع والرياح مصححة، وET₀ (FAO-56) مع **هامش خطأ** و**مستوى التصحيح** و**تحذيرات حدود الاستخدام**. هي نقل حرفي لكود البحث: 555 اختبار مطابقة مع Python، أكبر فرق 3.6×10⁻¹⁵.

## المحتوى

| الملف | الدور |
|---|---|
| `Fao56.cs` | معادلات FAO-56 (نقل سطر بسطر من `src/nashpower/fao56.py`)، مع فصل الحد الإشعاعي عن الهوائي |
| `Harmonic.cs` | معادلة يوم السنة: c(d) = a0 + a1 cos(ωd) + b1 sin(ωd) + a2 cos(2ωd) + b2 sin(2ωd) |
| `Grid.cs` | تحديد خلية ناسا (½° × ⅝°) التي يقع فيها الموقع |
| `Model.cs` | قراءة ملف المعاملات (مضمّن داخل DLL، ويمكن استبداله بملف أحدث) |
| `CorrectionEngine.cs` | المحرك: اختيار مستوى التصحيح، الرياح، ET₀، هامش الخطأ، التحذيرات |
| `NasaPowerCsv.cs` | قراءة ملف CSV كما ينزل من موقع NASA POWER |
| `Data/correction_coefficients.json` | المعاملات: 15 خلية + إقليمان (البادية، الجزيرة) + معاملات الرياح الافتراضية + حدود الاستخدام |

## الإضافة إلى مشروعك

```xml
<ProjectReference Include="..\GCSAR.ClimateCorrection\GCSAR.ClimateCorrection.csproj" />
```

انسخ المجلد `GCSAR.ClimateCorrection` بجانب مشروعك (مثل `F:\MyCsharp2026\GCSAR.ClimateCorrection`) وأضف السطر أعلاه إلى ملف ‎.csproj‎ لمنصة الري ولـ GCSAR.CropModel. المكتبة واحدة للمشروعين، فأي تحديث للمعاملات يصل إليهما معًا.

## الاستخدام

```csharp
using GCSAR.ClimateCorrection;

var engine = CorrectionEngine.Default();                       // المعاملات المضمّنة (تعمل دون إنترنت)
var site = new SiteInfo(Lat: 33.5097, Lon: 36.4831, ElevationM: 618,
                        SiteType: SiteType.Protected);         // أو Ordinary / Exposed
// إن قاس المستخدم الرياح لسنة: MeasuredWindFactor: 0.70

var (header, days) = NasaPowerCsv.Read(@"C:\data\POWER_Point_Daily_....csv");
var res = engine.Resolve(site);                                 // مرة واحدة للموقع
Console.WriteLine(res.DescriptionAr);                           // «معادلة الخلية: الغوطة ...»
foreach (var w in res.WarningsAr) Console.WriteLine("! " + w);  // تُعرض للمستخدم

foreach (var d in engine.CorrectSeries(site, days))
    Console.WriteLine($"{d.Date:yyyy-MM-dd}  ET0 {d.Et0:F2}  ({d.Et0Low:F2}–{d.Et0High:F2})  ناسا الخام {d.Et0Raw:F2}");
```

في GCSAR.CropModel: مرّر `Tmax, Tmin, Tdew, Rs, U2` المصححة إلى نموذج المحصول بدل قيم ناسا الخام، واستخدم `Et0` في الموازنة المائية.

## مستويات التصحيح

| المستوى | متى | ما يُطبَّق |
|---|---|---|
| 3 — الخلية | في خلية الموقع محطة مرجعية | معادلات الخلية للحرارة والرطوبة (والإشعاع والرياح إن وُجدت) |
| 2 — الإقليم | لا محطة في الخلية، والموقع داخل البادية أو الجزيرة | المعادلة الإقليمية للحرارة والرطوبة |
| 1 — الرياح فقط | خارج ذلك | ناسا خام للحرارة والرطوبة + معامل رياح |

**الرياح (بترتيب الأولوية):** معامل مقاس من المستخدم ← معادلة رياح الخلية إذا كان نوع الموقع مطابقًا (الغوطة: محمي؛ حوران: عادي) ← معامل افتراضي حسب نوع الموقع: محمي 0.72، عادي 0.67، مكشوف 1.10.

**التصحيح يُطبَّق على المدخلات ثم تُعاد حساب ET₀**، لا على ET₀ النهائية: جزء من الخطأ تفاعلي (15–31% من الخطأ اليومي)، لأن الرياح تدخل المعادلة مضروبة بعجز ضغط البخار.

## هامش الخطأ

`Et0UncertaintyMm` بالمليمتر/يوم = الجذر التربيعي لمجموع مربعي:
1. الخطأ المتبقي بعد التصحيح في الحرارة والرطوبة: RMSE شهري للخلية من التحقق، أو 0.5 مم للإقليم، أو 0.8 مم دون تصحيح؛
2. خطأ معامل الرياح الافتراضي (15–20%) مطبقًا على الحد الهوائي فقط؛ صفر إذا قيست الرياح.

تعرض المنصة `Et0` ومعه المجال `Et0Low`–`Et0High`.

## التحذيرات (حدود الاستخدام)

تُضاف تلقائيًا للموقع: الجبال الساحلية (المعادلة الساحلية لا تنطبق)، الغاب ومصياف (وادٍ غير مختبر)، السويداء (لا محطة)، ملاحظات الخلية (مثل: الغوطة معامل رياح موقع محمي؛ الحسكة موقع مروي)، والرياح الافتراضية.

## تحديث المعاملات

1. في مستودع البحث: `python scripts/export_coefficients_json.py` (يقرأ نتائج التحليل ويكتب `Data/correction_coefficients.json`).
2. `python scripts/make_parity_cases.py` ثم `dotnet run -c Release --project GCSAR.ClimateCorrection.Tests` — يجب أن تمر كل الاختبارات قبل نسخ المكتبة إلى المنصة.
3. يمكن أيضًا توزيع ملف JSON أحدث دون إعادة بناء: `new CorrectionEngine(CorrectionModel.Load(path))`.

## البناء دون إنترنت

`nuget.config` يفرغ مصادر الحزم، فيُبنى المشروع دون اتصال: `dotnet build -c Release`.

</div>
