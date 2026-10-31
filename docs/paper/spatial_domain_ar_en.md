<div dir="rtl">

# قسم للورقة العلمية: الدقة المكانية لناسا ومجال تطبيق معادلات التصحيح

*(موقعه في الورقة: المواد والطرائق — «بيانات NASA POWER»، والنتائج — «مجال التطبيق المكاني». كل الأرقام قابلة للإعادة بالسكربتات المذكورة.)*

## 1. الحقائق (مثبتة)

**ح1 — شبكتان مختلفتان.** متغيرات الأرصاد في NASA POWER (الحرارة، الرطوبة، الرياح) مأخوذة من MERRA-2/GEOS على شبكة ½° × ⅝°، والإشعاع الشمسي من CERES/FLASHFlux على شبكة 1° × 1°، ولا يُعاد إسقاط المصدرين على شبكة مشتركة (NASA POWER, Data Sources).

**ح2 — قيمة واحدة لكل خلية، بلا استيفاء.** أي نقطة داخل الخلية تُعطى القيمة نفسها. التحقق: مطار دمشق (33.41° ش، 36.52° ق) والنشابية (33.51° ش، 36.48° ق)، وبينهما نحو 11 كم، في خلية واحدة (متوسط ارتفاعها 1072 م): الفرق بين السلسلتين صفر تمامًا في Tmax وTmin ونقطة الندى والإشعاع والرياح على 3,652 يومًا مشتركًا (2002–2011).

**ح3 — عدد الخلايا فوق سوريا** (حدود Natural Earth 1:10m مع الجولان المحتل ضمن سوريا؛ `scripts/tools/syria_maps.py`):

| الشبكة | حجم الخلية عند 35° ش | مركزها داخل سوريا | تلامس الحدود | مكافئ خلايا كاملة |
|---|---|---|---|---|
| الأرصاد ½° × ⅝° | 55.6 × 57.0 كم ≈ 3,170 كم² | 60 | 86 | 59.1 |
| الإشعاع 1° × 1° | 111 × 91 كم ≈ 10,100 كم² | 18 | 34 | 18.5 |

النتيجة: ناسا تصف مناخ سوريا اليومي بنحو 60 قيمة مستقلة لكل متغير أرصادي، ونحو 18 قيمة للإشعاع. كل تباين مناخي داخل الخلية (سهل/جبل، ساحل/داخل، وادٍ/هضبة) غير ممثل، وهو بالضبط ما تلتقطه معادلات التصحيح المحلية.

**ح4 — موقع محطتي الساحل في الشبكة.**
- اللاذقية (35.52° ش، 35.78° ق) في الخلية المركزة على 35.5° ش، 35.625° ق. متوسط ارتفاعها 57 م، والجزء السوري منها 15% من مساحتها.
- طرطوس (34.87° ش، 35.88° ق) في الخلية المركزة على 35.0° ش، 35.625° ق. متوسط ارتفاعها 0.2 م، والجزء السوري منها 5%.
- الخليتان يغلب عليهما البحر، ويفسر ذلك نمط الخطأ المرصود: ناسا أبرد نهارًا وأدفأ ليلًا وأرطب، وET₀ أقل بـ 11–13%.
- معظم يابسة محافظتي اللاذقية وطرطوس (46–49% من مساحة الخلية) يقع في الخليتين الجبليتين المجاورتين المركزتين على 36.25° ق.
- الحد بين العمودين: **خط الطول 35.9375° ق** (حافة الخلية). الحد بين خليتي اللاذقية وطرطوس: **خط العرض 35.25° ش**.
- في شبكة الإشعاع: الحد عند **36.0° ق** وعند **35.0° ش**، فاللاذقية وطرطوس في خليتي إشعاع مختلفتين أيضًا.

**ح5 — الساحل منطقة تصحيح واحدة.** معادلة يوم سنة واحدة مستخرجة من المحطتين معًا تخفض انحياز ET₀ (مكوّن الحرارة والرطوبة) من −11.0% إلى +0.3% في اللاذقية، ومن −13.4% إلى −1.8% في طرطوس، وأسوأ شهر ضمن ±5.2%. الفرق الثابت الوحيد بين المحطتين في الصغرى (±0.55°م) (`scripts/phase2_coast_pooled.py`).

## 2. الافتراض (يُصرَّح به في الورقة بوصفه افتراضًا لا نتيجة)

**ف1 — مجال تطبيق المعادلة الساحلية.** تُطبَّق المعادلة الساحلية الموحدة على النقاط الواقعة في خليتي الأرصاد الساحليتين فقط، أي غرب خط الطول 35.9375° ق بين خطي العرض 34.75° و35.75° ش تقريبًا (حدود الخليتين)، وهي السهل الساحلي. ولا تُطبَّق على الخلايا الجبلية شرق هذا الخط.

**الأساس:**
1. خطأ ناسا خاصية الخلية لا النقطة (ح2)؛ والخلايا الجبلية لها ارتفاع ونسبة بحر مختلفان جذريًا، فخطؤها مختلف حتمًا.
2. المحطتان المرجعيتان كلتاهما في الخليتين الساحليتين (ح4).

**حدود الافتراض (تُذكر صراحة):**
- لم يُختبر داخل الخلايا الجبلية لعدم توفر محطة أرضية فيها، فهو افتراض مبني على هندسة الشبكة وفيزياء الخطأ لا على تحقق مستقل.
- النقاط القريبة من الحد (نحو جبلة 35.92° ق) تقع داخل المجال بفارق يقل عن 2 كم؛ تُعامَل النقاط ضمن ±2 كم من الحد بحذر، ويُوصى بالتحقق من إحداثيات كل موقع عند التطبيق.
- الشريط الساحلي شمال 35.75° ش (أقصى شمال اللاذقية) وجنوب 34.75° ش (جنوب طرطوس قرب الحدود) يقع في خلايا أخرى ليس فيها محطة، فلا يشمله المجال المثبت.
- يصح الافتراض للمتغيرات الأرصادية؛ أما الإشعاع فمجاله مختلف (ح4)، ومعامله الساحلي مأخوذ من اللاذقية وحدها.
- اختبار الافتراض مستقبلًا: محطة واحدة في خلية جبلية ساحلية، أو مقارنة ناسا للخليتين الساحلية والجبلية مع محطة على السفح.


## 3. حدود الاستخدام (تُذكر صراحة في الورقة)

معادلات التصحيح خاصية الخلية وطبيعة الموقع معًا؛ لا تُنقل إلا حيث تحقق الشرطان. الحالات المثبتة حتى الآن:

| الحالة | الحكم | الدليل |
|---|---|---|
| موقعان في الخلية نفسها وطبيعة متشابهة | تنتقل المعادلة | تيزين ↔ حماة: انحياز ET₀ ≤ 1.5% |
| الساحل: اللاذقية ↔ طرطوس (50 كم) | معادلة ساحلية واحدة | ≤ 1.8% |
| موقع في الخلية نفسها بطبيعة مختلفة | لا تنتقل دون معامل محلي | الصغرى: تيزين أبرد من حماة 1.5°م؛ الغوطة أبرد من المطار ليلًا |
| خلية مجاورة بتضاريس مختلفة | لا تنتقل | الجبال الساحلية شرق 35.9375° ق؛ الغاب ومصياف في الخلية الغربية الجبلية لا في خلية حماة |
| وادٍ منخفض عن خليته (الغاب، نحو 300 م) | غير مختبر | لا محطة؛ يُتوقع تجمّع هواء بارد ليلًا كالغوطة |
| تصحيح الارتفاع | يُطبَّق فقط عند فرق كبير وتضاريس شبيهة | نجح: النشابية، القنيطرة؛ فشل: حمص وحماة (الممر الوسطي)؛ لا يفيد تحت نحو 200 م |
| معامل الرياح | لا يُقدَّر إلا بالقياس | يختلف 1.7 مرة داخل خلية واحدة؛ الأطلس العالمي للرياح لا يفسره |
| مواقع مروية أو حضرية | معامل تعديل محلي | الحسكة (الخابور) أرطب حتى 6.5°م؛ كلس وشانلي أورفا |

---

<div dir="ltr">

## English version (for the manuscript)

**Spatial resolution of NASA POWER.** Meteorological parameters (temperature, humidity, wind) are taken from MERRA-2/GEOS on a ½° × ⅝° grid, whereas solar radiation comes from CERES/FLASHFlux on a 1° × 1° grid; the two are not remapped to a common grid (NASA POWER, Data Sources). Every location within a grid cell receives the same value. This was verified empirically: Damascus airport (33.41°N, 36.52°E) and Al-Nashabiyah (33.51°N, 36.48°E), about 11 km apart and in the same cell (mean cell elevation 1072 m), returned identical series of Tmax, Tmin, dew point, radiation and wind over 3,652 common days (2002–2011). Over Syria (Natural Earth 1:10m boundary, with the occupied Golan included in Syria), 60 meteorological cells (≈55.6 × 57.0 km, ≈3,170 km² at 35°N) have their centre inside the country (86 touch it; 59.1 full-cell equivalents), and 18 radiation cells (34 touching; 18.5 equivalents). NASA POWER therefore represents Syria's daily climate with about 60 independent values per meteorological variable and 18 for solar radiation; all sub-cell contrasts (plain–mountain, coast–inland, valley–plateau) are unresolved, and these are what the local correction equations capture.

**Coastal cells.** Latakia (35.52°N, 35.78°E) and Tartous (34.87°N, 35.88°E) lie in the cells centred at 35.5°N/35.625°E (mean elevation 57 m; Syrian land 15% of the cell) and 35.0°N/35.625°E (0.2 m; 5%). Both cells are predominantly sea, which explains the observed error pattern (NASA cooler by day, warmer by night, more humid; ET₀ underestimated by 11–13%). Most of the land of the two governorates lies in the adjacent mountain cells centred at 36.25°E. The column boundary is 35.9375°E, and the boundary between the two coastal cells is 35.25°N; the radiation-grid boundaries are 36.0°E and 35.0°N.

**One coastal correction region.** A single day-of-year equation fitted to both stations reduced the temperature–humidity component of the ET₀ bias from −11.0% to +0.3% (Latakia) and from −13.4% to −1.8% (Tartous), with the worst month within ±5.2%. The only persistent difference between the stations was in Tmin (±0.55 °C).

**Assumption (domain of application).** The pooled coastal equation is applied only to locations inside the two coastal meteorological cells, i.e. west of 35.9375°E (coastal plain), and not to the mountain cells to the east. The justification is that the NASA error is a property of the cell, not of the point, and that both reference stations lie in the coastal cells. This assumption was not tested inside the mountain cells, because no ground station is available there. The coastal strip north of 35.75°N and south of 34.75°N falls in other cells without a reference station and is outside the validated domain. Locations within ~2 km of the boundary (e.g. near Jableh, ~35.92°E) should be treated with caution. Radiation follows a different grid, and its coastal factor is based on Latakia only.

**Limits of use.** Correction equations are a property of both the NASA cell and the site type, and transfer only where both match. Established so far: (i) same cell, similar site → transferable (Tizin ↔ Hama, ET₀ bias ≤ 1.5%); (ii) the coastal plain behaves as one region (Latakia ↔ Tartous, ≤ 1.8%); (iii) same cell, different site type → a local factor is required (Tizin 1.5 °C colder at night than Hama; Ghouta colder than the airport); (iv) neighbouring cells with different terrain are not interchangeable: the coastal mountains east of 35.9375°E, and the Ghab valley and Masyaf, which belong to the western mountain cell, not to the Hama cell; (v) valleys lying well below their cell's mean elevation (the Ghab, ~300 m lower) remain untested, and nocturnal cold-air pooling similar to the Ghouta is expected; (vi) the elevation correction applies only to large elevation differences over similar terrain (successful at Al-Nashabiyah and Quneitra, failed in the Homs–Hama corridor, no benefit below ~200 m); (vii) the wind factor can only be obtained by measurement (it differs 1.7-fold within one cell and is not reproduced by the Global Wind Atlas); (viii) irrigated or urban sites need a local adjustment (Hasakah/Khabur up to 6.5 °C more humid; Kilis, Sanliurfa).

Source: NASA POWER, Data Sources — https://power.larc.nasa.gov/docs/methodology/data/sources/

</div>
</div>
