<div align="center">

<img src="docs/assets/banana.gif" alt="Banana, a read-only SQL tool for coding agents" width="280">

# 🍌 Banana

**Peel the schema. Then take a bite.**

Your agent types `statis`. Banana answers `closest: status`,<br>
then hands over the rows. It does not cook. The command is `banana`.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-install-DE5FE9?style=flat-square&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![read only](https://img.shields.io/badge/sql-read%20only-2ea44f?style=flat-square)](SKILL.md)
[![MIT license](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

<sub>**English** · [فارسی](README.fa.md) · [中文](README.zh.md) · [Español](README.es.md) · [Français](README.fr.md)</sub>

<a href="#paste-this"><img alt="Paste this" src="https://img.shields.io/badge/Paste%20this-4493F8?style=for-the-badge" height="40"></a>

</div>

## 🍌 Read-only SQL for coding agents

Banana is a read-only SQL tool for coding agents. It learns the real MySQL, MariaDB, Postgres, or SQLite schema, so Cursor, Claude, Codex, and the rest stop inventing table and column names.

A banana is not a database IDE. It is the thing you give the agent before it writes a query.

`banana add` remembers the schema. `banana search` ranks the real tables and shoves logs, backups, and `_new` copies down the list. `banana check` rejects a fictional column before the database ever sees it. `banana run` is select-only. `INSERT` does not get a second chance.

```text
agent:      SELECT statis FROM order
banana:     unknown column `statis`. closest: status
agent:      ok but did you have to say it like that
```

## 📋 Paste this

The agent clones, installs, and reads the skill. The repo is private, so that machine needs your GitHub SSH key.

```text
test -d "$HOME/Projects/banana" || git clone git@github.com:danielhej/banana.git "$HOME/Projects/banana"; sh "$HOME/Projects/banana/scripts/setup"; follow "$HOME/Projects/banana/SKILL.md" and use only the banana command for databases. Do not use mysql, psql, or a database driver.
```

Already here? `sh scripts/setup`. [uv](https://docs.astral.sh/uv/) installs the lockfile, puts `banana` on `~/bin`, and links this repo into skill folders that already exist.

Then:

```bash
banana add shop --url 'sqlite:///./shop.sqlite'
banana search shop order
banana run shop -q "SELECT id, status FROM orders LIMIT 20"
```

Codex, Cursor, OpenCode, Cline, Windsurf, and Junie read `AGENTS.md`. Claude and Gemini follow the pointer files. Copilot reads `.github/copilot-instructions.md`.

## 🙈 Hands off

`databases/` stays on your machine. Connections, schemas, notes, and saved queries are gitignored. Give the database user read-only rights. Banana checking the SQL is not the same thing as the database refusing the write.

Output stays `tsv` so twenty rows do not come back dressed as a markdown table. `banana format` if you actually want the costume.

## Why do coding agents invent column names?

They never saw the schema. Banana stores it locally after `banana add`, then `banana search` and `banana check` make the agent use real table and column names before `banana run`.

## Does Banana work with MySQL, Postgres, and SQLite?

Yes. MySQL, MariaDB, Postgres, and SQLite are built in. Any other SQLAlchemy database works after you install that driver. MongoDB is not SQL, so it is out.

## Can it update or delete rows?

No. `INSERT`, `UPDATE`, `DELETE`, and DDL are rejected. Give the database account read-only rights as well. The check is not a substitute for that.

Command list, in Persian: [GUIDE.md](GUIDE.md). What the agent is told: [SKILL.md](SKILL.md).

```bash
uv run python -m unittest tests.test_db_context
```

[MIT](LICENSE)
