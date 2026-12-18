<div align="center">

<img src="docs/assets/banana.gif" alt="موز پیکسلی" width="280">

# 🍌 Banana

**اول پوست اسکیما. بعد یک گاز از ردیف‌ها.**

ایجنت می‌نویسد `statis`. Banana جواب می‌دهد `closest: status`،<br>
بعد ردیف‌ها را می‌دهد. آشپزی نمی‌کند. دستور `banana` است.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-install-DE5FE9?style=flat-square&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![read only](https://img.shields.io/badge/sql-read%20only-2ea44f?style=flat-square)](SKILL.md)
[![MIT license](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

<sub>[English](README.md) · **فارسی** · [中文](README.zh.md) · [Español](README.es.md) · [Français](README.fr.md)</sub>

<a href="#بچسبان"><img alt="بچسبان" src="https://img.shields.io/badge/بچسبان-4493F8?style=for-the-badge" height="40"></a>

</div>

## 🍌 نسخهٔ کوتاه

موز، محیط دیتابیس نیست. چیزی است که به ایجنت می‌دهی تا ستون از خودش درنیاورد.

`banana add` اسکیما را یاد می‌گیرد. `banana search` جدول واقعی را بالا می‌آورد و لاگ و بک‌آپ و کپی `_new` را هل می‌دهد پایین. `banana check` ستون خیالی را پیش از رسیدن به دیتابیس رد می‌کند. `banana run` فقط خواندن است. `INSERT` فرصت دوم ندارد.

```text
agent:      SELECT statis FROM order
banana:     unknown column `statis`. closest: status
agent:      باشه ولی لازم بود این‌جوری بگی؟
```

## 📋 بچسبان

ایجنت کلون می‌کند، نصب می‌کند، و اسکیل را می‌خواند. ریپو خصوصی است، پس آن ماشین باید کلید SSH گیتهاب تو را داشته باشد.

```text
test -d "$HOME/Projects/banana" || git clone git@github.com:danielhej/banana.git "$HOME/Projects/banana"; sh "$HOME/Projects/banana/scripts/setup"; follow "$HOME/Projects/banana/SKILL.md" and use only the banana command for databases. Do not use mysql, psql, or a database driver.
```

اگر خودت اینجایی، `sh scripts/setup` کافی است. [uv](https://docs.astral.sh/uv/) قفل وابستگی‌ها را نصب می‌کند، `banana` را در `~/bin` می‌گذارد، و ریپو را به پوشهٔ اسکیل ایجنت‌هایی که از قبل هستند لینک می‌کند.

بعد:

```bash
banana add shop --url 'sqlite:///./shop.sqlite'
banana search shop order
banana run shop -q "SELECT id, status FROM orders LIMIT 20"
```

Codex و Cursor و OpenCode و Cline و Windsurf و Junie فایل `AGENTS.md` را می‌خوانند. Claude و Gemini از فایل اشاره‌گر می‌آیند. Copilot فایل `.github/copilot-instructions.md` را می‌خواند.

## 🙈 دست نزن

`databases/` روی ماشین خودت می‌ماند. اتصال، اسکیما، یادداشت و کوئری ذخیره‌شده وارد گیت نمی‌شوند. به کاربر دیتابیس فقط حق خواندن بده. اینکه Banana کوئری را چک کند، با اینکه خود دیتابیس نوشتن را رد کند یکی نیست.

خروجی `tsv` می‌ماند تا بیست ردیف با لباس جدول مارک‌داون برنگردند. اگر واقعاً لباس می‌خواهی، `banana format`.

شرح دستورها: [GUIDE.md](GUIDE.md). چیزی که به ایجنت گفته می‌شود: [SKILL.md](SKILL.md).

```bash
uv run python -m unittest tests.test_db_context
```

[MIT](LICENSE)
