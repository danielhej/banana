# راهنمای banana

ایجنت [SKILL.md](SKILL.md) را می‌خواند و `banana` را صدا می‌زند. `mysql`، `psql` و `schema.json` را باز نمی‌کند.

| tool | کار |
|---|---|
| `list` | دیتابیس‌های ثبت‌شده |
| `add` | ثبت و کشف اسکیما |
| `search` | پیدا کردن جدول و ستون، رتبه‌بندی‌شده |
| `describe` | جزئیات یک جدول |
| `values` | مقدارهای پرتکرار یک ستون ایندکس‌دار |
| `check` | سینتکس و اسم‌ها، بدون اجرا |
| `run` | اجرای خواندنی بعد از چک |
| `sample` | چند ردیف از یک جدول، بدون SQL |
| `refresh` | ساختن دوبارهٔ پک؛ یادداشت‌ها می‌مانند |
| `note` | قاعدهٔ کسب‌وکار |
| `save` | نگه داشتن کوئری چک‌شده |
| `format` | پیش‌فرض شکل خروجی |

ورودی SQL برای `run`، `check` و `save` فقط یکی از این‌هاست: آرگومان، `-q`، `-i` / `--file`، `@file.sql`، `--saved`، stdin. خروجی `run`، `sample` و `values`: `--format` یا پیش‌فرض `banana format`. پایین، فایل‌ها، سقف‌ها، رد شدن SQL، و هم‌گام‌سازی اسکیما آمده.

## این پروژه چیست

`banana` یک اسکیل لوکال برای ایجنت کدنویسی است. ایجنت به‌جای باز کردن `mysql`، `psql` یا نوشتن کلاینت، یک دستور را صدا می‌زند. آن دستور سه کار را خودش انجام می‌دهد:

1. بار اول که یک دیتابیس ثبت می‌شود، اسکیما را می‌خواند و کنار همان اسم ذخیره می‌کند.
2. برای سؤال‌های بعدی در همان فایل محلی جستجو می‌کند، نه در کل دیتابیس.
3. قبل از اجرای SQL، اسم جدول و ستون را با اسکیمای ذخیره‌شده تطبیق می‌دهد. اگر اسمی وجود نداشته باشد کوئری به دیتابیس نمی‌رود.

ابزار فقط خواندنی است. `INSERT`، `UPDATE`، `DELETE`، DDL، `FOR UPDATE` و چند دستور در یک رشته رد می‌شوند.

MongoDB در این نسخه نیست. هر دیتابیس SQL که SQLAlchemy به آن وصل شود در محدودهٔ کار است.

## مسیرها

| مسیر | نقش |
|---|---|
| ریشهٔ همین ریپو | کد و داده‌های کشف‌شده |
| پوشهٔ skills ایجنت | میانبر به ریشه، تا ایجنت `SKILL.md` را ببیند |
| یک پوشه روی `PATH` | میانبر `banana` به `scripts/banana`. نصب با `uv sync` |

از هر پوشه‌ای:

```bash
banana list
```

`banana` پایتون داخل `.venv` را مستقیم اجرا می‌کند. اگر نباشد، پیام می‌دهد `sh scripts/setup` را بزنید.

معادل مستقیم، از ریشهٔ پروژه:

```bash
uv run banana list
```

## نصب

از ریشهٔ پروژه:

```bash
sh scripts/setup
```

این دستور با `uv sync` وابستگی‌ها را نصب می‌کند، `~/bin/banana` را می‌گذارد، و اگر پوشهٔ اسکیل ایجنت از قبل وجود داشته باشد ریپو را آنجا لینک می‌کند. اگر `uv` نباشد، همان اسکریپت نصبش می‌کند. وابستگی‌ها: SQLAlchemy، SQLGlot، PyMySQL، psycopg نسخهٔ ۳.

## اسم‌ها

اسم دیتابیس باید با حرف کوچک انگلیسی شروع شود و فقط حرف، رقم، `_` و `-` داشته باشد. حداکثر ۶۳ کاراکتر.

اسم کوئری ذخیره‌شده (`save`) همان قاعده را دارد، با حداکثر ۴۱ کاراکتر.

مثال درست: `shop`، `warehouse`، `shop-db`. مثال غلط: `Shop`، `my db`، `1shop`.

## سه راه ثبت دیتابیس

`add` اگر `databases/<name>/connection.env` از قبل وجود داشته باشد هیچ کاری نمی‌کند و می‌گوید `refresh` بزنید. ثبت یعنی کشف هم انجام شود: بعد از نوشتن اتصال، همان لحظه به دیتابیس وصل می‌شود و پک اسکیما را می‌سازد.

### ۱. URL

```bash
banana add shop --url 'mysql+pymysql://USER:PASSWORD@HOST:3306/shop'
banana add local --url 'sqlite:///./shop.sqlite'
```

رمز داخل URL در `connection.env` ذخیره می‌شود. این فایل gitignore است و مجوزش `0600` است. مسیر SQLite اگر نسبی باشد نسبت به پوشهٔ جاری مطلق می‌شود و همان مسیر مطلق ذخیره می‌گردد.

گویش از روی URL تشخیص داده می‌شود: `mysql` و `mariadb`، `postgres`، `sqlite`، و برای بقیه بخش قبل از `+` در نام درایور.

### ۲. فایل env موجود

رمز کپی نمی‌شود. فقط مسیر فایل و اسم متغیرها ذخیره می‌شود. هر بار اتصال، همان فایل دوباره خوانده می‌شود.

```bash
banana add shop --dialect mysql \
  --env-file /absolute/credentials.env \
  --env-prefix APP_DB
```

`--dialect` با `--env-file` اجباری است. `--env-prefix APP_DB` این کلیدها را برمی‌دارد، به ترتیب اولین موردی که مقدار داشته باشد:

| فیلد | پسوندها |
|---|---|
| host | `HOST` |
| port | `PORT` |
| user | `USER` سپس `USERNAME` |
| password | `PASSWORD` سپس `PASS` |
| database | `DATABASE` سپس `NAME` سپس `DB` |

اگر کلید دیتابیس پیدا نشود، `add` خطا می‌دهد و پوشه ساخته نمی‌شود.

به‌جای پیشوند می‌توان کلیدها را تک‌تک داد:

```bash
banana add app --dialect mysql --env-file /abs/credentials.env \
  --host-key APP_HOST --port-key APP_PORT --user-key APP_USER \
  --password-key APP_PASSWORD --database-key APP_DATABASE
```

حداقل یکی از `--host-key`، `--database-key` یا `--url-key` لازم است. `--url-key` یعنی خود URL داخل آن فایل است.

### ۳. پارامتر جدا، رمز در محیط

فلگ پسورد روی خط فرمان وجود ندارد تا در history شل نماند.

```bash
banana add warehouse --dialect postgres \
  --host 10.0.0.8 --port 5432 --user reader --database analytics \
  --password-env WAREHOUSE_PASSWORD --schema public
```

موقع اجرا مقدار از متغیر محیطی `WAREHOUSE_PASSWORD` خوانده می‌شود. اگر ندهید، اتصال بدون رمز تلاش می‌شود.

برای Postgres اگر `--schema` ندهید، کشف روی اسکیمای `public` انجام می‌شود. برای MySQL و SQLite اسکیما خالی می‌ماند و دیتابیس انتخاب‌شده در URL ملاک است.

## فایل‌های هر دیتابیس

همه زیر `databases/<name>/` هستند. به‌جز `.gitkeep`، محتوای این پوشه وارد git نمی‌شود.

| فایل | کی نوشته می‌شود | کی پاک یا عوض می‌شود |
|---|---|---|
| `connection.env` | `add` | با `refresh` دست نمی‌خورد |
| `schema.json` | `add` و `refresh` | هر `refresh` از نو نوشته می‌شود |
| `overview.md` | همان | هر `refresh` از نو نوشته می‌شود |
| `notes.md` | بار اول، اگر نباشد | `refresh` نگهش می‌دارد. `note` به تهش اضافه می‌کند |
| `queries/<slug>.sql` | `save` | `refresh` نگهش می‌دارد |

### connection.env

یا URL:

```text
URL=mysql+pymysql://USER:PASSWORD@HOST:3306/shop
DIALECT=mysql
```

یا اشاره به فایل دیگر:

```text
DIALECT=mysql
ENV_FILE=/absolute/credentials.env
HOST_KEY=APP_DB_HOST
PORT_KEY=APP_DB_PORT
USER_KEY=APP_DB_USER
PASSWORD_KEY=APP_DB_PASSWORD
DATABASE_KEY=APP_DB_NAME
```

یا مقدار مستقیم:

```text
DIALECT=postgres
HOST=10.0.0.8
PORT=5432
USER=reader
PASSWORD_ENV=WAREHOUSE_PASSWORD
DATABASE=analytics
SCHEMA=public
```

خطی که با `#` شروع شود نادیده گرفته می‌شود. مقدار نباید خط جدید داشته باشد. اگر رمز کاراکتر `#` وسط مقدار داشته باشد مشکلی نیست، چون فقط اول خط مهم است.

### schema.json

ایجنت این فایل را باز نمی‌کند. ابزار از آن جستجو و اعتبارسنجی می‌کند. شکل کلی:

```json
{
  "name": "shop",
  "dialect": "mysql",
  "database": "shop",
  "schema": "",
  "discovered_at": "2026-12-17T21:06:41+03:30",
  "tables": {
    "orders": {
      "kind": "table",
      "columns": [
        {"name": "id", "type": "INTEGER", "nullable": false}
      ],
      "primary_key": ["id"],
      "foreign_keys": [
        {
          "columns": ["customer_id"],
          "referred_table": "customers",
          "referred_columns": ["id"]
        }
      ],
      "indexes": [
        {"name": "idx_status", "columns": ["status"], "unique": false}
      ]
    }
  }
}
```

`kind` یکی از `table`، `view` یا `materialized_view` است. ویو کلید اصلی و ایندکس ندارد. جدول‌های داخلی SQLite که با `sqlite_` شروع می‌شوند ذخیره نمی‌شوند. اگر خواندن ستون یک جدول خطا بدهد، همان جدول با فیلد `error` می‌ماند و بقیه ادامه پیدا می‌کند.

`overview.md` فهرست اسم جدول‌هاست، حداکثر ۳۰۰ تا، به‌علاوه تا ۸۰ رابطه. برای دیتابیس بزرگ این فایل را به‌جای `search` نخوانید. `search` همان اطلاعات را کوتاه برمی‌گرداند.

در طول کشف، پیشرفت روی stderr چاپ می‌شود:

```text
# discover shop 2/2 orders
# refreshed shop tables=2 wrote=.../schema.json
```

## دستورها

خطای قابل‌انتظار روی stderr می‌رود و کد خروج `2` است. خطای اتصال یا درایور کد `1` است. موفقیت کد `0` است. استثنای غیرمنتظره به بیرون پرتاب می‌شود.

### list

```bash
banana list
```

اگر هیچ اتصالی نباشد چاپ می‌کند `(none)`. وگرنه هر خط:

```text
shop	mysql	tables=12	discovered=2026-01-01T00:00:00+00:00	notes
```

اگر اتصال هست ولی هنوز اسکیما کشف نشده: `name	not-discovered`.

### refresh

```bash
banana refresh shop
```

کل اسکیما را از نو می‌سازد. `notes.md`، `queries/` و `connection.env` را نگه می‌دارد. برای عوض شدن عادی جدول‌ها لازم نیست. آن کار خودکار است و پایین‌تر توضیح داده شده. `refresh` فقط برای ساختن دوبارهٔ پک از صفر است.

`search`، `describe`، `run`، `sample` و `save` اگر `schema.json` نباشد خودشان یک‌بار `refresh` می‌کنند. اگر `connection.env` هم نباشد، اسم را ناشناس اعلام می‌کنند و لیست اسم‌های شناخته‌شده را می‌دهند.

### search

نتیجه رتبه‌بندی شده است، نه فهرست الفبایی. اگر از آخرین چک کاتالوگ بیشتر از ۶ ساعت گذشته باشد، ابزار قبل از جستجو اسکیما را با دیتابیس هماهنگ می‌کند.

```bash
banana search shop order
banana search shop status --limit 12 --json
```

هر کلمه جدا سنجیده می‌شود، بدون توجه به بزرگی حروف. ترتیب امتیاز:

1. اسم دقیقاً همان کلمه
2. جمع یا پسوند خیلی کوتاه (`order` داخل `orders`)
3. کلمهٔ آخر اسم، که معمولاً خود موجودیت است (`orders` برای `order`)
4. یکی از بخش‌های اسم (`customer` داخل `customer_id`)
5. شروع اسم، بعد زیررشته

جدول لاگ، بک‌آپ، `orig`، و اسم‌هایی که با `_` شروع می‌شوند یا `_new` دارند پایین می‌روند. سقف پیش‌فرض ۸ جدول است. `--limit` تعداد جدول است، نه تعداد خط.

زیر هر جدول فقط ستون‌هایی می‌آیند که با جستجو جور شده‌اند. اگر فقط خود اسم جدول جور شده باشد، کلید اصلی می‌آید و با `pk` مشخص می‌شود. فلش یعنی آن ستون foreign key است.

```text
customers	table	2 columns	pk=id
	id	INTEGER	pk
orders	table	4 columns	pk=id
	customer_id	INTEGER	-> customers.id
```

اگر هیچ چیز پیدا نشود چاپ می‌کند `no matches` و کد خروج ۰ است.

با `--json` هر جدول یک شیء است: `table`، `kind`، `column_count`، `primary_key`، `score`، `columns`.

### describe

یک جدول از پک، بدون اتصال تازه.

```bash
banana describe shop orders
```

خروجی: نوع جدول، کلید اصلی، ستون‌ها با نوع و `null` یا `not null`، توضیح ستون اگر دیتابیس comment داشته باشد، foreign key، ایندکس، و خط‌هایی از `notes.md` که اسم همین جدول داخلشان باشد.

اسم جدول بدون توجه به بزرگی حروف تطبیق داده می‌شود. اگر نباشد، نزدیک‌ترین اسم‌ها پیشنهاد می‌شوند.

### run

SQL را با پک چک می‌کند. اگر قبول شد اجرا می‌کند. اگر رد شد به دیتابیس وصل نمی‌شود.

```bash
banana run shop "SELECT id FROM orders LIMIT 20"
banana run shop -q "SELECT id FROM orders LIMIT 20"
banana run shop -i ./q.sql
banana run shop @./q.sql
banana run shop --saved pending
echo "SELECT 1" | banana run shop
```

فقط یک منبع. اگر دو تا بدهی خطا می‌دهد. منبع‌ها: آرگومان همان خط، `-q`، `-i` / `--file`، `@file.sql`، `--saved`، و stdin وقتی پایپ شده باشد یا `--stdin` داده شود.

### check

سینتکس را با SQLGlot می‌خواند و اجرا نمی‌کند. با اسم دیتابیس، جدول و ستون را هم با پک تطبیق می‌دهد. `--syntax` فقط پارس است و به اسکیما کاری ندارد.

```bash
banana check shop -q "SELECT id FROM orders LIMIT 20"
banana check shop -i ./q.sql
banana check --dialect mysql --syntax -q "SELECT 1"
```

خروجی موفق: `# syntax ok` یا `# check ok` با اسم جدول و ستون. خطای پارس، دستور نوشتنی، یا ستون ناشناس کد خروج ۲ است.

`--max-rows` پیش‌فرض ۲۰۰ و سقف ۵۰۰ است. اگر نتیجه بیشتر باشد همان سقف برمی‌گردد و `truncated=True` می‌شود. خطا نیست. کوئری را تنگ‌تر کنید. سقف را برای پیدا کردن اسم ستون بالا نبرید.

`--dry-run` فقط چک می‌کند و ردیفی برنمی‌گرداند.

`--json` خروجی را ساخت‌یافته می‌دهد.

خط اول خروجی متنی:

```text
# db=shop dialect=mysql tables=orders columns=id mode=read rows=20 truncated=False
```

بعد سرستون‌ها و ردیف‌ها با tab. مقدار `null` تهی است. tab و خط جدید داخل سلول جایگزین می‌شوند. صفر ردیف یعنی `(0 rows)`.

شکل JSON:

```json
{
  "meta": {
    "db": "shop",
    "dialect": "mysql",
    "tables": ["orders"],
    "columns": ["id"],
    "mode": "read",
    "rows": 20,
    "truncated": false
  },
  "rows": [{"id": 1}]
}
```

قبل از `search`، `describe`، `run`، `sample` و `values` ابزار خودش کاتالوگ را نگاه می‌کند. برای MySQL و Postgres این کار با کوئری `information_schema` است، برای SQLite با `sqlite_master`. اگر ساختاری عوض شده باشد، پک همان لحظه به‌روز می‌شود و روی stderr می‌آید `# schema updated: orders`. اگر چیزی عوض نشده باشد هیچ پیامی نیست.

این مقایسه حداکثر هر ۶ ساعت یک‌بار انجام می‌شود. در این فاصله دستورها فقط پک محلی را می‌خوانند. با متغیر `DB_CONTEXT_SYNC_SECONDS` (ثانیه) عوض می‌شود. مقدار `0` یعنی هر بار. اگر دیتابیس در دسترس نباشد، همان پک قبلی استفاده می‌شود و تا پایان همین مهلت دوباره تلاش نمی‌شود.

اگر کاربر بگوید اسکیما عوض شده، یا جدولی که همین حالا ساخته شده در `search` نیست، ایجنت یک‌بار `banana refresh NAME` می‌زند. در همان سؤال دوباره `refresh` نمی‌زند.

علاوه بر این، اگر پک ستون یا جدول را ندارد، یا خود دیتابیس بگوید آن اسم دیگر وجود ندارد، همان جدول‌های داخل SQL یک‌بار دیگر خوانده می‌شوند. غلط املایی بعد از همین یک‌بار رد می‌شود و نزدیک‌ترین اسم را می‌گوید.

اگر چک کاتالوگ شکست خورده باشد و پک بیشتر از ۷ روز عمر داشته باشد، روی stderr هشدار می‌آید و اجرا ادامه پیدا می‌کند:

```text
# schema pack is 12 days old — run: banana refresh shop
```

## فرمت خروجی

پیش‌فرض `tsv` است: یک خط `# db=...` و بعد ستون‌ها با tab. این پیش‌فرض برای ایجنت سبک است.

```bash
banana format
banana format markdown
banana run shop --format csv -q "SELECT ID, customer_id FROM orders LIMIT 20"
```

`banana format` بدون اسم، فرمت فعلی و فهرست را نشان می‌دهد. با اسم، پیش‌فرض را در `output.format` ذخیره می‌کند. این فایل وارد git نمی‌شود. `--json` همان `--format json` است.

| فرمت | شکل |
|---|---|
| `tsv` | tab، پیش‌فرض |
| `csv` | کاما |
| `pipe` | `|` |
| `semicolon` | `;` |
| `json` | `meta` و `rows` |
| `markdown` | جدول مارک‌داون |
| `pretty` | ستون‌های ترازشده |
| `one-row` | هر ردیف به‌صورت `ستون: مقدار` |
| `html` | جدول HTML |
| `xml` | `<rows>` |
| `sql-insert` | یک `INSERT` برای هر ردیف |
| `sql-insert-multirow` | یک `INSERT` با چند `VALUES` |
| `sql-update` | `UPDATE` با `WHERE` روی کلید اصلی |
| `where` | فقط عبارت `WHERE` |

`sql-update` و `where` اجرا نمی‌شوند. اگر کلید اصلی در نتیجه نباشد، ابزار متن را نمی‌سازد. `run`، `sample` و `values` این فلگ را می‌گیرند: `--format` یا `-f`.

### sample

SQL از کاربر نمی‌گیرد. جدول باید در پک باشد. خودش `SELECT * FROM <table> LIMIT n` می‌سازد، با نقل‌قول شناسهٔ همان گویش. برای Postgres اگر اسکیما در پک باشد، `schema.table` استفاده می‌شود.

```bash
banana sample shop orders --limit 5
```

`--limit` پیش‌فرض ۵ و سقف ۲۰ است. همان هدر `# db=...` را دارد و `columns=*`.

### values

مقدارهای پرتکرار یک ستون، فقط وقتی آن ستون اولین ستون یک ایندکس یا کلید اصلی باشد. وگرنه اسکن جدول رد می‌شود.

```bash
banana values shop orders status
banana values shop orders status --limit 10
```

`--limit` پیش‌فرض ۲۰ و سقف ۵۰ است. خروجی `value` و `n` است. رشتهٔ بلندتر از ۸۰ کاراکتر کوتاه می‌شود. این دستور برای کد و وضعیت است، نه برای متن آزاد یا دادهٔ شخصی. اگر ایندکس نباشد پیام، ستون‌های مجاز را فهرست می‌کند و کد خروج ۲ است. آن را به `GROUP BY` روی کل جدول تبدیل نکنید.

هدر شامل `indexed=primary_key` یا اسم ایندکس است.

### note

یک قاعده یا معنی ستون را به ته `notes.md` اضافه می‌کند. تاریخ با منطقهٔ زمانی ماشین کنارش نوشته می‌شود.

```bash
banana note shop "Cancelled orders are excluded from revenue"
```

نتیجهٔ کوئری و نمونهٔ ردیف را اینجا ننویسید. این فایل را ایجنت می‌خواند.

### save

کوئری را با همان چک `run` بررسی می‌کند و در `databases/<name>/queries/<slug>.sql` می‌نویسد. اجرا نمی‌کند. فقط وقتی کاربر خواسته کوئری نگه داشته شود.

```bash
banana save shop pending -q "SELECT id FROM orders WHERE status = 'open' LIMIT 20"
banana run shop --saved pending
```

اگر اسم ستون غلط باشد فایل نوشته نمی‌شود.

## چک قبل از اجرا

پارسر SQLGlot است. اگر متن پارس نشود، اجرا نمی‌شود. دقیقاً یک دستور مجاز است.

ریشهٔ مجاز: `SELECT` (شامل `WITH` و `UNION` و `EXCEPT` و `INTERSECT`)، `SHOW`، `DESCRIBE`، `EXPLAIN`.

رد می‌شود: `INSERT`، `UPDATE`، `DELETE`، `DROP`، `ALTER`، `CREATE`، `MERGE`، `GRANT`، `REVOKE`، `TRUNCATE`، `SET`، تراکنش، `COMMIT`، `ROLLBACK`، `KILL`، `COPY`، `LOCK`، و هر دستوری که پارسر آن را Command ببیند. وجود `FOR UPDATE` یا قفل هم کافی است برای رد.

بعد از پارس:

- اسم جدول باید در پک باشد. اسم CTE و alias زیرکوئری جدول فیزیکی حساب نمی‌شوند.
- ستون `alias.column` باید روی جدول همان alias باشد.
- ستون بدون alias باید در یکی از جدول‌های همان کوئری باشد، یا اسم یک alias در خود کوئری باشد (مثل خروجی `WITH c AS (SELECT id AS customer_code ...)`).
- `SELECT *` مجاز است و لیست ستون تأییدشده خالی می‌ماند.
- تطبیق اسم‌ها بدون توجه به بزرگی حروف است.
- جدول ناشناس یا ستون ناشناس اجرا را متوقف می‌کند و تا ۱۲ مورد را با نزدیک‌ترین اسم‌ها برمی‌گرداند.

مثال:

```text
SQL was not executed.
- unknown column `stauts` on orders. closest: status.
```

`information_schema` و `sqlite_master` در پک نیستند، پس کوئری روی آن‌ها هم رد می‌شود. راه دیدن ساختار، `search` و `describe` است.

گویش پارسر:

| dialect ذخیره‌شده | پارسر |
|---|---|
| mysql, mariadb | mysql |
| postgres, postgresql | postgres |
| sqlite | sqlite |
| clickhouse, mssql, oracle, duckdb, redshift, snowflake, bigquery, trino, presto | همان گویش SQLGlot |
| هر چیز دیگر | پارسر پیش‌فرض SQLGlot |

## موقع اجرا چه قفلی گذاشته می‌شود

اگر چک رد نشود، اتصال تازه باز می‌شود و این‌ها، در صورت پشتیبانی گویش، قبل از کوئری اجرا می‌شوند. اگر خود این جمله خطا بدهد، کوئری خواندنی ادامه پیدا می‌کند و تکیه روی چک پارسر است.

| گویش | جمله |
|---|---|
| mysql, mariadb | `SET SESSION TRANSACTION READ ONLY` |
| postgres | `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY` |
| sqlite | `PRAGMA query_only = ON` |

مهلت اتصال MySQL و Postgres پانزده ثانیه است. مهلت خواندن MySQL صد و بیست ثانیه است. `pool_pre_ping` روشن است. بعد از اجرا engine بسته می‌شود. تراکنش commit نمی‌شود.

اگر متن خطا رمز را داشته باشد، قبل از چاپ با `***` عوض می‌شود.

درایورهای ساخته‌شده داخل ابزار:

| گویش | URL |
|---|---|
| mysql, mariadb | `mysql+pymysql://` |
| postgres | `postgresql+psycopg://` |
| sqlite | `sqlite:///` |

گویش دیگر فقط با `--url` کامل کار می‌کند و درایورش را با `uv add` نصب می‌کنید. اگر ماژول نباشد، کد خروج ۱ و اسم گویش در پیام است.

## مسیری که ایجنت باید برود

`SKILL.md` نسخهٔ کوتاه همین قاعده برای خود ایجنت است. خلاصه:

1. `banana list`
2. اگر اسم نیست و کاربر اتصال داده، یک‌بار `add`. قبلش با SQL در دیتابیس نگرد. اگر اتصال نداده، یک‌بار بپرس. پوشه‌های `.env` را خودسر جستجو نکن.
3. `databases/<name>/notes.md` را بخوان اگر وجود دارد.
4. `search` با کلمه‌های سؤال.
5. `describe` فقط برای یکی دو جدولی که واقعاً در کوئری می‌آیند.
6. `run` با `LIMIT`. اگر رد شد، با اسم‌هایی که ابزار گفته کوئری را عوض کن. همان متن را دوباره نفرست.
7. خط `# db=... tables=...` را در جواب به کاربر بیاور تا معلوم باشد کدام دیتابیس و کدام جدول استفاده شده.
8. نوشتن را اجرا نکن. SQL نوشتنی را در چت نشان بده و بس. دیتابیس عملیاتی حتی اگر کاربر از ایجنت اجرای نوشتن بخواهد، فقط‌خواندنی می‌ماند.
9. `schema.json` را در context لود نکن. `overview.md` را هم برای دیتابیس بزرگ به‌جای `search` باز نکن.

## متغیر محیطی

`DB_CONTEXT_DATA` اگر ست باشد، به‌جای `databases/` داخل پروژه استفاده می‌شود. تست‌ها با این متغیر یک پوشهٔ موقت می‌سازند تا پک‌های واقعی دست نخورد. در کار عادی ستش نکنید.

## تست

از ریشهٔ پروژه:

```bash
uv run python -m unittest tests.test_db_context -v
```

تست‌ها یک SQLite موقت می‌سازند و این‌ها را پوشش می‌دهند: ثبت و کشف، جستجو، رد ستون غلط و پیشنهاد `status`، اجرای JOIN درست، `SELECT *`، نمونه، رد `DELETE` و `FOR UPDATE`، قبول اسم خروجی CTE، یادداشت در `describe`، رد `save` برای SQL غلط، و پیدا کردن کلیدها با `--env-prefix`.

## نقشهٔ کد

| ماژول | کار |
|---|---|
| `db_context/sync.py` | هم‌گام‌سازی بی‌صدای اسکیما با کاتالوگ |
| `db_context/search.py` | رتبه‌بندی جدول و ستون |
| `db_context/cli.py` | دستورها و چسباندن بقیه |
| `db_context/config.py` | مسیر، اسم، خواندن اتصال، ساخت URL |
| `db_context/discover.py` | خواندن جدول، ستون، کلید، ایندکس و نوشتن پک |
| `db_context/preflight.py` | پارس SQL و رد اسم ناشناس |
| `db_context/execute.py` | اتصال، حالت فقط‌خواندنی، سقف ردیف، `sample` |
| `db_context/formats.py` | شکل‌های خروجی |
| `db_context/render.py` | متن tabدار، JSON، متن `describe` |
| `db_context/errors.py` | `ToolError` با کد خروج |
| `scripts/setup` | نصب، `~/bin/banana`، لینک اسکیل ایجنت‌های موجود |
| `scripts/banana` | اجرا با پایتون `.venv`. روی PATH با نام `banana` |
| `tests/test_db_context.py` | تست رفتاری |
| `SKILL.md` | دستور کار کوتاه ایجنت |
| `connection.env.example` | نمونهٔ کلیدها، بدون اتصال واقعی |

## چیزی که این نسخه عمداً ندارد

- اجرای نوشتن، حتی با فلگ تأیید.
- MongoDB و کوئری غیر SQL.
- کش Redis، سرور جدا، و دیتابیس برداری. ایجنت همین `banana` را صدا می‌زند.
- ذخیرهٔ خودکار کوئری موفق. `save` فقط با درخواست صریح است.
- کشف دوبارهٔ کل دیتابیس در هر کوئری. کاتالوگ حداکثر هر ۶ ساعت یک‌بار مقایسه می‌شود و فقط جدول‌های عوض‌شده نوشته می‌شوند.
- کپی رمز داخل ریپو. `connection.env`، `schema.json`، یادداشت‌ها و کوئری‌های ذخیره‌شده وارد git نمی‌شوند.
