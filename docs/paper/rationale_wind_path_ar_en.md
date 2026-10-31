<div dir="rtl">

# مبررات البحث: الرياح عامل مستقل وخطأها ينتقل متراكبًا إلى ET₀

*(قسم للمقدمة/المبررات، مع النتائج الداعمة. السكربت: `scripts/path_analysis_multisite.py`؛ البيانات والنتائج المرجعية: `results/path_multisite/`.)*

المواقع الأربعة ذات الرياح المقاسة المتجانسة: النشابية (590 يومًا)، مطار دمشق (5,949)، غازي عنتاب (12,585)، كلس (5,201).

## 1. الرياح مستقلة عن بقية المدخلات
ارتباط الرياح بالحرارة والرطوبة والإشعاع ضعيف (−0.08 إلى 0.40). في تحليل مسار ET₀ أثرها مباشر في الغالب: في النشابية المباشر 0.24 وغير المباشر 0.03. لا متغير آخر «يحمل» معلومة الرياح، فلا متغير آخر يعوّض خطأها.

## 2. خطأ الرياح هو المسار الأقوى إلى خطأ ET₀
تحليل مسار الخطأ (ناسا − المحطة): معامل المسار المباشر لخطأ الرياح 0.84 (المطار)، 0.62 (غازي عنتاب)، 0.59 (كلس)، وغير المباشر قريب من الصفر. وأثر خطأ الرياح وحده على ET₀: −0.45 إلى +0.75 مم/يوم سنويًا، ويصل صيفًا إلى ±1.2–1.3 مم/يوم.

## 3. تعويض الأخطاء يخفي المشكلة
في النشابية: خطأ العظمى يخفض ET₀ بـ 0.47 مم/يوم، وخطأ الرياح يرفعها بـ 0.40، فيبدو الانحياز النهائي قريبًا من الصفر (0.02). من يقيّم ET₀ وحدها يستنتج أن ناسا دقيقة — وهي في الحقيقة «صحيحة لسبب خاطئ»، ويختل التعويض حين يتغير الموسم أو الموقع (المطار: −0.83 مم/يوم). **تقييم ناسا يجب أن يكون لكل متغير على حدة، لا لـ ET₀ النهائية فقط.**

## 4. جزء من الخطأ متراكب لا جمعي
مجموع آثار أخطاء المتغيرات كلٌّ على حدة لا يساوي الخطأ الكلي: الفرق (التفاعلي) 15–31% من الخطأ اليومي سنويًا، ونحو 50% شتاءً. السبب أن الرياح تدخل ET₀ ضربًا في عجز ضغط البخار في الحد الهوائي، فخطأ الرياح يتضخم أو يتقلص حسب خطأ الرطوبة والحرارة في اليوم نفسه. **لذلك يُصحَّح كل مدخل ثم تُعاد حساب ET₀، ولا يكفي معامل واحد على ET₀ النهائية.**

## الخلاصة للمبررات
الرياح عامل مستقل لا يعوّض خطأه متغير آخر، وهو أكبر مصدر لخطأ ET₀ حيث تُقاس، ولا تقدّره المنتجات العالمية (الأطلس العالمي للرياح). وخطأه يتراكب مع أخطاء بقية المدخلات. هذا يبرر (1) تقييمًا لكل متغير لا للناتج فقط، (2) تصحيح المدخلات لا الناتج، (3) قياس الرياح محليًا ولو لسنة.

---

<div dir="ltr">

## English (for the manuscript)

**Wind as an independent driver whose error propagates into ET₀.** At the four sites with homogeneous measured wind (Al-Nashabiyah, Damascus airport, Gaziantep, Kilis), wind speed was weakly correlated with the other inputs (r = −0.08 to 0.40), and path analysis showed that its effect on ET₀ is predominantly direct (Al-Nashabiyah: direct 0.24, indirect 0.03); no other input carries its information, so none can compensate its error. In the error path model (NASA − ground), the wind-error path was the strongest (direct coefficients 0.84, 0.62 and 0.59 at the airport, Gaziantep and Kilis, with near-zero indirect effects), and the wind error alone shifted ET₀ by −0.45 to +0.75 mm d⁻¹ annually and by up to ±1.3 mm d⁻¹ in summer. Errors also compensated: at Al-Nashabiyah, the Tmax error lowered ET₀ by 0.47 mm d⁻¹ while the wind error raised it by 0.40, giving an apparently unbiased ET₀ (+0.02 mm d⁻¹) for the wrong reasons, a balance that broke down at the airport (−0.83 mm d⁻¹). Finally, part of the error is non-additive: the interaction term (total error minus the sum of the single-variable contributions) was 15–31% of the daily absolute error annually and about 50% in winter, because wind enters FAO-56 as a product with the vapour pressure deficit in the aerodynamic term. Evaluation must therefore be made variable by variable, corrections applied to the inputs before ET₀ is recomputed, and wind measured locally.

</div>
</div>
