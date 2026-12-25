# اختبارات Mini IDM

دي اختبارات آلية محلية للبرنامج والإضافة. الاختبارات **مش بتتصل بأي موقع حقيقي** (لا يوتيوب ولا غيره): بتستخدم سيرفرات محلية على `127.0.0.1` ومحاكاة (mocks) لخدمات المتصفح وأداة الفيديو، وبتحفظ حالة البرنامج في مجلد مؤقت بدل ملف حالتك الحقيقي.

## المتطلبات

- Python 3 مع `tkinter` و`requests`:
  - ويندوز: ثبّت Python من python.org وفعّل «Add python.exe to PATH»، وبعدين `py -m pip install requests`
  - لينكس (Debian/Ubuntu): `sudo apt install python3 python3-tk` وبعدين `python3 -m pip install requests`
- Node.js لاختبار الإضافة بس.
- على لينكس من غير شاشة (headless) شغّل اختبارات Python بـ `xvfb-run -a` زي الأمثلة تحت. على ويندوز شغّلها مباشرة من غير Xvfb.

مش محتاج تثبّت `yt-dlp` عشان الاختبارات: أجزاء الفيديو فيها محاكاة، فالاختبارات بتشتغل من غير شبكة.

## التشغيل

من مجلد المشروع الرئيسي:

```bash
# إضافة المتصفح: توجيه الطلبات، الاعتراض، صلاحيات manifest، زرار المشغّلات المضمّنة، وزرار الفيديو القابل للسحب وحفظ مكانه
node tests/test_extension.js

# حماية المستمع المحلي: كود الربط، فحص Host، منع الروابط الداخلية، حد المعدل، POST فقط، ورفض مصادر الويب
xvfb-run -a python3 tests/test_listener_auth.py

# حسابين ويندوز: منفذ بديل لكل حساب، تعريف النسخة، وفحص النسخة الواحدة
xvfb-run -a python3 tests/test_two_accounts.py

# حفظ قائمة التحميلات واسترجاعها من غير بدء تلقائي
xvfb-run -a python3 tests/test_queue_persistence.py

# إطفاء الجهاز بعد الانتهاء، والروابط المتعددة
xvfb-run -a python3 tests/test_shutdown_batch.py

# كوكيز المتصفح، التحقق من البروكسي، ومرور طلب حقيقي عبر بروكسي محلي
xvfb-run -a python3 tests/test_cookies_proxy.py

# التحميل المباشر متعدد الأجزاء والاستئناف من حالة الأجزاء
xvfb-run -a python3 tests/test_segmentation.py

# فك الضغط التلقائي بعد التحميل: zip وtar، ترقيم المجلدات، ورفض المسارات غير الآمنة
xvfb-run -a python3 tests/test_auto_extract.py

# معلومات التحميل المباشرة تحت الشريط: النسبة، الميجا، السرعة، والوقت المتبقي
xvfb-run -a python3 tests/test_progress_info.py

# البدء مصغّراً جنب الساعة: الافتراضي، الحفظ، وعدم الإخفاء من غير أيقونة
xvfb-run -a python3 tests/test_start_minimized.py

# لغة الواجهة: العربية الافتراضية، التبديل الفوري للإنجليزية، والحفظ
xvfb-run -a python3 tests/test_language.py

# تشكيل العربي للعرض على لينكس (Tkinter بيعرضه مقلوب ومفكك من غيره)
# محتاج arabic-reshaper وpython-bidi عشان فحوص التشكيل تشتغل:
#   python3 -m pip install arabic-reshaper python-bidi
xvfb-run -a python3 tests/test_arabic_display.py
```

على ويندوز استبدل `xvfb-run -a python3` بـ `py`، مثال:

```bat
py tests\test_queue_persistence.py
```

كل مجموعة بتطبع `PASS`/`FAIL` لكل فحص، وفي الآخر ملخص زي `18/18 PASS`، وبترجع كود خروج غير صفري لو أي فحص فشل.

## ملاحظات

- اختبارات المستمع والحسابين بتستخدم المنافذ المحلية `8765-8779`، فاقفل برنامج Mini IDM قبل تشغيلها عشان المنافذ تبقى فاضية.
- مجلد `tests/` للمطوّرين بس؛ مش بيتدخل في بناء الـ exe ولا في ملف التثبيت (Setup).

# تحديث yt-dlp التلقائي: فحص النسخة وتثبيت wheel ببصمة متحققة (محاكاة، من غير شبكة)
xvfb-run -a python3 tests/test_ytdlp_update.py
