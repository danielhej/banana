<div align="center">

<img src="docs/assets/banana.gif" alt="موز، ابزار SQL فقط‌خواندنی برای ایجنت کد" width="280">

# 🍌 Banana

**اول پوست اسکیما رو بکن. بعد یه گاز بزن.**

ایجنت می‌نویسه `statis`. موز می‌گه `closest: status`،<br>
بعد ردیف‌ها رو می‌ده دستش. آشپزی نمی‌کنه. دستورش `banana`ـه.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-install-DE5FE9?style=flat-square&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![read only](https://img.shields.io/badge/sql-read%20only-2ea44f?style=flat-square)](SKILL.md)
[![MIT license](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

<sub>[English](README.md) · **فارسی** · [中文](README.zh.md) · [Español](README.es.md) · [Français](README.fr.md)</sub>

<a href="#بچسبون"><img alt="بچسبون" src="https://img.shields.io/badge/بچسبون-4493F8?style=for-the-badge" height="40"></a>

</div>

## 🍌 ابزار SQL فقط‌خواندنی برای ایجنت کد

موز یه ابزار SQL فقط‌خواندنی برای ایجنت‌های کدئه. اسکیمای واقعی MySQL و MariaDB و Postgres و SQLite رو درمیاره، که Cursor و Claude و Codex اسم جدول و ستون رو از خودشون درنیارن.

محیط دیتابیس نیست. یه چیزیه که قبل از نوشتن کوئری می‌دی به ایجنت.

`banana add` اسکیما رو یاد می‌گیره. `banana search` جدول درست رو می‌کشه بالا، لاگ و بک‌آپ و کپی `_new` رو هول می‌ده پایین. `banana check` ستون خیالی رو همون دم در برمی‌گردونه. `banana run` فقط می‌خونه. `INSERT` شانس دوم نداره.

```text
agent:      SELECT statis FROM order
banana:     unknown column `statis`. closest: status
agent:      باشه بابا، لازم بود اینجوری بگی؟
```

## 📋 بچسبون

اینو بده به ایجنت. خودش کلون می‌کنه، نصب می‌کنه، اسکیل رو می‌خونه. ریپو هنوز خصوصیه، پس اون سیستم باید کلید SSH گیتهاب خودت رو داشته باشه.

```text
test -d "$HOME/Projects/banana" || git clone git@github.com:danielhej/banana.git "$HOME/Projects/banana"; sh "$HOME/Projects/banana/scripts/setup"; follow "$HOME/Projects/banana/SKILL.md" and use only the banana command for databases. Do not use mysql, psql, or a database driver.
```

خودت تو ریپویی؟ `sh scripts/setup` کافیه. [uv](https://docs.astral.sh/uv/) وابستگی‌ها رو نصب می‌کنه، `banana` رو می‌ذاره تو `~/bin`، و ریپو رو به پوشهٔ اسکیل ایجنت‌هایی که از قبل داری وصل می‌کنه.

بعدش:

```bash
banana add shop --url 'sqlite:///./shop.sqlite'
banana search shop order
banana run shop -q "SELECT id, status FROM orders LIMIT 20"
```

Codex و Cursor و OpenCode و Cline و Windsurf و Junie فایل `AGENTS.md` رو می‌خونن. Claude و Gemini از فایل اشاره‌گر میان. Copilot فایل `.github/copilot-instructions.md` رو می‌خونه.

## 🙈 دست نزن

`databases/` بمونه رو سیستم خودت. اتصال و اسکیما و یادداشت و کوئری ذخیره‌شده نباید بره تو گیت. به اکانت دیتابیس فقط خوندن بده. اینکه موز کوئری رو چک کنه، با اینکه خود دیتابیس نوشتن رو پس بزنه، یکی نیست.

خروجی `tsv` می‌مونه که بیست تا ردیف با لباس جدول مارک‌داون برنگردن. اگه واقعاً لباس می‌خوای، `banana format`.

## چرا ایجنت اسم ستون رو غلط می‌نویسه؟

چون اسکیما رو ندیده. `banana add` اسکیما رو لوکال نگه می‌داره. بعد `banana search` و `banana check` مجبورش می‌کنن قبل از `banana run` اسم واقعی جدول و ستون رو استفاده کنه.

## با MySQL و Postgres و SQLite کار می‌کنه؟

آره. MySQL و MariaDB و Postgres و SQLite آماده‌ست. دیتابیس دیگه‌ای که SQLAlchemy بشناسه، بعد از نصب درایورش هم وصل می‌شه. MongoDB SQL نیست، پس نه.

## می‌تونه ردیف رو آپدیت یا حذف کنه؟

نه. `INSERT` و `UPDATE` و `DELETE` و DDL رد می‌شن. به اکانت دیتابیس هم فقط حق خوندن بده. چکِ موز جای اون حق رو نمی‌گیره.

شرح دستورها: [GUIDE.md](GUIDE.md). چیزی که به ایجنت گفته می‌شه: [SKILL.md](SKILL.md).

```bash
uv run python -m unittest tests.test_db_context
```

[MIT](LICENSE)
