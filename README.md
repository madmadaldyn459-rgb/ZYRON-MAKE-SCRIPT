# ZYRON — Private Script Studio

موقع مستقل بواجهة عربية وثيم أحمر وأسود، مع تسجيل دخول بكلمة مرور.

## النشر على Render
- Runtime: Python 3
- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --workers 1 --threads 4 --timeout 180`
- أضف متغيري البيئة `SITE_PASSWORD` و`SECRET_KEY`.
- ارفع محتويات هذا المجلد إلى جذر مستودع GitHub مستقل، ثم اربطه بخدمة Render جديدة باسم ZYRON.

## الأدوات
- صنع اختراق جدران: منطق MeshCollider المنقول من مشروع المصدر.
- صنع كشف أماكن: PathID الخاصة بـ Shader مع ستة ألوان من ملفات القوالب الموجودة في مستودع GitHub المصدر.

الملفات المعدّلة تحفظ كنسخة جديدة في مساحة عمل الجلسة. اختبر دائماً على نسخة احتياطية من ملف Unity.
