# نظام حضور المدارس — نسخة أولية

بروتوتايب مبسط باستخدام Flask + SQLite.

التثبيت:

```pwsh
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

المزايا الموجودة:

- تسجيل دخول Admin/Staff بكلمة مرور فقط
- دخول Teacher بدون كلمة مرور (اختيار اسم + صف)
- تسجيل حضور/غياب للحصة الحالية
- استيراد أساسي من ملف Excel (أوراق: classes, students, teachers, subjects)
- تصدير تقرير يومي إلى ملف Excel و PDF في مجلد `data/`

ملاحظات:

- هذه نسخة أولية تحتاج تحسينات أمنية وواجهة أفضل ومرونة بالاستيراد
