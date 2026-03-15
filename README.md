# 🎟️ بوت حجز التذاكر

## هيكل الملفات
```
ticket_bot/
├── bot.py              ← نقطة البداية (شغّل ده)
├── config.py           ← الإعدادات (TOKEN + ADMIN_IDS)
├── database.py         ← كل عمليات قاعدة البيانات
├── .env                ← بيانات سرية (مش ترفعهوش على GitHub)
├── requirements.txt    ← المكتبات المطلوبة
└── handlers/
    ├── user_handlers.py  ← أوامر المستخدم العادي
    └── admin_handlers.py ← أوامر الأدمن
```

---

## ⚡ تشغيل البوت (خطوتين بس)

### 1. التثبيت
```bash
pip install -r requirements.txt
```

### 2. الإعداد
افتح `config.py` وعدّل:
```python
ADMIN_IDS = [123456789]   # ← ID بتاعك (من @userinfobot)
```

افتح `.env` وحط التوكن:
```
BOT_TOKEN=1234567890:AAFxxxxxxxxxxxxx
```

### 3. التشغيل
```bash
python bot.py
```

---

## 🔧 التعديلات الشائعة

### إضافة فعالية يدوياً في الكود
في `database.py` تقدر تضيف:
```python
add_event("اسم الفعالية", "15 مارس 2025", "القاهرة", 100, 200)
```

### تغيير شكل التذكرة
في `handlers/user_handlers.py` → دالة `confirm_booking` → غيّر المتغير `ticket`

### إضافة أدمن جديد
في `config.py`:
```python
ADMIN_IDS = [123456789, 987654321]  # أضف ID جديد
```

---

## 📱 أوامر البوت

| الأمر | الوظيفة |
|-------|---------|
| `/start` | رسالة الترحيب |
| `/events` | عرض الفعاليات |
| `/mybookings` | حجوزاتك |
| `/admin` | لوحة تحكم الأدمن |

---

## 🌐 النشر على Railway (مجاناً)
1. ارفع الكود على GitHub
2. روح railway.app → New Project → Deploy from GitHub
3. أضف `BOT_TOKEN` في Environment Variables
4. خلاص! 🎉
