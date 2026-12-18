# db-context

شرح کامل دستورها، فایل‌ها، چک SQL و کار ایجنت در [GUIDE.md](GUIDE.md) است.

اسکیل لوکال برای کار با دیتابیس. ایجنت SQL خام را به کلاینت دیتابیس نمی‌فرستد. این ابزار اسکیما را یک‌بار کشف می‌کند، اسم جدول و ستون را قبل از اجرا چک می‌کند، و فقط کوئری خواندنی را اجرا می‌کند.

## نصب

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

دستور:

```bash
db list
```

## دیتابیس جدید

```bash
db add shop --url 'mysql+pymysql://USER:PASSWORD@HOST:3306/shop'
db add fanbot --dialect mysql --env-file ~/.cursor/skills/fanbot-azki-access/credentials.env --env-prefix FANBOT_DB
```

`add` اگر اسم وجود نداشته باشد پوشهٔ `databases/<name>/` را می‌سازد، وصل می‌شود، و این‌ها را می‌نویسد:

- `schema.json` — ساختار برای خود ابزار
- `overview.md` — فهرست جدول‌ها
- `notes.md` — معنی کسب‌وکار، که با `refresh` پاک نمی‌شود
- `connection.env` — رمز؛ وارد git نمی‌شود

## کار روزمره

```bash
db search shop order
db values shop orders status
db describe shop orders
db run shop -q "SELECT status FROM orders LIMIT 20"
db sample shop orders --limit 5
db note shop "status=open means unpaid"
```

اگر ستون غلط باشد کوئری اجرا نمی‌شود و نزدیک‌ترین اسم واقعی برمی‌گردد.

درایور آماده: MySQL، MariaDB، Postgres، SQLite. برای بقیه یک URL از SQLAlchemy بدهید و درایور را در `.venv` نصب کنید.
