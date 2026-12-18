---
name: db-context
description: >-
  Local MCP-style database tools exposed as the `db` command: list, add,
  search, describe, values, check, run, sample, refresh, note, save, format.
  Read-only MySQL, MariaDB, Postgres, SQLite, and other SQLAlchemy dialects.
  Use when the user mentions a database, schema, table, column, SQL, query,
  MySQL, Postgres, SQLite, ClickHouse, دیتابیس, اسکیما, جدول, ستون, or کوئری,
  and when adding a database connection. Do not open mysql, psql, or a driver.
---

# db tools

Call these tools with the `db` command from any directory. They behave like MCP tools: one call, structured text back, exit 0 or an error on stderr. Do not open `mysql`, `psql`, `pymysql`, or SQLAlchemy. Do not read `schema.json`.

```bash
db <tool> ...
```

Exit 0 is success. Exit 2 is a rejected call: read stderr and change the arguments. Do not repeat a rejected call unchanged. Exit 1 is a connection or driver failure.

The catalog is compared with the database at most every 6 hours. A changed table is applied before the tool returns. You do not schedule that. Call `db refresh` once only when the user says the schema changed, or when `search` lacks a table the user just created. One refresh per question. If stderr already says `# schema updated`, do not refresh again.

## Tool order

1. `list` — which databases exist.
2. `add` — only if the name is missing and the user gave a connection.
3. Read `~/Projects/db-context/databases/<name>/notes.md` when it exists.
4. `search` — pick tables. Trust the first hits. Logs, backups, and `_new` copies are ranked down.
5. `describe` — one or two tables you will query.
6. `values` — only for a code or status column, and only if it is a leading index.
7. `check` — new SQL, before `run`.
8. `run` — read rows. Keep `LIMIT`.

## list

Registered databases.

```bash
db list
```

Returns one row per database: `name`, dialect, `tables=N`, `discovered=timestamp`, `notes`. `(none)` when empty. `not-discovered` means the connection exists and the pack does not; call `refresh` once.

## add

Register a database and discover its schema. Fails if the name already exists.

```bash
db add NAME --url 'mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE'
db add NAME --dialect mysql --env-file /absolute/credentials.env --env-prefix FANBOT_DB
db add NAME --dialect postgres --host HOST --port 5432 --user USER --database DB --password-env DB_PASSWORD --schema public
```

`--env-prefix FANBOT_DB` reads `FANBOT_DB_HOST`, `PORT`, `USER`, `PASSWORD`, and `NAME` or `DATABASE`. The password stays in that file. If the user gave no connection, ask once. Do not search the disk for `.env` files.

Name: lowercase, starts with a letter, digits, `_`, `-`, max 63.

Built-in drivers: `mysql`, `mariadb` (`mysql+pymysql`), `postgres` (`postgresql+psycopg`), `sqlite`. Any other SQLAlchemy URL works after that driver is installed in the project venv.

## search

Find tables and columns in the local pack. Ranked, not alphabetical.

```bash
db search NAME words from the question
db search NAME plate --limit 8
db search NAME order --json
```

`--limit` is the number of tables, default 8. Under each table, only columns that matched. `pk` marks a primary-key column shown because the table name matched. `-> other.col` is a foreign key.

Use the first tables. Do not open `overview.md` to compensate.

## describe

One table: kind, primary key, columns (`name`, type, null), comments, foreign keys, indexes, and note lines that mention this table.

```bash
db describe NAME TBThirdOrder
```

Names are case-insensitive. An unknown table returns the closest names.

## values

Most common values of one column. Runs only when that column is the primary key or the first column of an index. Otherwise it refuses and lists the leading indexes. Do not rewrite a refusal as `GROUP BY` on the whole table.

```bash
db values NAME TBThirdOrder CompanyID --limit 20
```

`--limit` default 20, hard max 50. Columns are `value` and `n`. Long strings are cut at 80 characters. Use this for codes and statuses, not free text or personal data.

## check

Parse SQL and, unless `--syntax`, match tables and columns to the pack. Does not execute.

```bash
db check NAME -q "SELECT ID FROM TBThirdOrder LIMIT 20"
db check NAME -i ./q.sql
db check --dialect mysql --syntax -q "SELECT 1"
```

Success is `# check ok ... tables=... columns=...` or `# syntax ok ... statement=Select`. `--syntax` skips the pack. Without a database name, pass `--dialect`.

## run

Check SQL, then run it read-only.

```bash
db run NAME "SELECT ID, CompanyID FROM TBThirdOrder LIMIT 20"
db run NAME -q "SELECT ID FROM TBThirdOrder LIMIT 20"
db run NAME -i ./q.sql
db run NAME @./q.sql
db run NAME --saved pending
echo "SELECT 1" | db run NAME
db run NAME --dry-run -q "SELECT 1"
db run NAME --format markdown -q "SELECT ID FROM TBThirdOrder LIMIT 20"
```

Pass exactly one SQL input: a positional string, `-q` / `--query`, `-i` / `--file`, `@file.sql`, `--saved`, or stdin (`--stdin` forces it).

`--max-rows` default 200, hard max 500. Extra rows set `truncated=True`. Narrow the SQL. Do not raise the cap to discover a column.

`--dry-run` checks and returns no rows.

The `tsv` result starts with `# db=... dialect=... tables=... columns=... rows=... truncated=... mode=read`. Quote that line when you tell the user what ran.

A bad column or table reloads those tables once, then checks again. The second failure lists the closest real names. Use those names.

## sample

`SELECT *` from one known table. No SQL argument. Limit default 5, hard max 20.

```bash
db sample NAME TBThirdOrder --limit 5
```

## refresh

Rebuild the whole pack. Keeps `notes.md`, saved queries, and the connection file.

```bash
db refresh NAME
```

## note

Append a business rule. Only when the user states one. Do not store query results or row samples.

```bash
db note NAME "Cancelled orders are excluded from revenue"
```

## save

Store a query after it passes `check`. Does not execute. Only when the user asks to keep it. Slug: lowercase, starts with a letter, digits, `_`, `-`, max 41.

```bash
db save NAME pending -q "SELECT ID FROM TBThirdOrder WHERE CompanyID = 18 LIMIT 20"
db run NAME --saved pending
```

Same SQL inputs as `run`.

## format

Default result shape for `run`, `sample`, and `values`. Starts as `tsv`. Change it only when the user wants a different shape.

```bash
db format
db format markdown
```

`tsv`, `csv`, `pipe`, `semicolon`, `json`, `markdown`, `pretty`, `one-row`, `html`, `xml`, `sql-insert`, `sql-insert-multirow`, `sql-update`, `where`.

`--json` means `--format json`. `sql-update` and `where` are generated text. They are not executed. The primary key must be in the SELECT list. `--format` / `-f` overrides the default for that call.

## Writes

These tools are read-only. `INSERT`, `UPDATE`, `DELETE`, DDL, `FOR UPDATE`, and more than one statement are rejected. If the user needs a write, show the SQL in chat and stop. Azki databases stay read-only even if the user asks you to run the write.

## Files you may read

| Path | Read it? |
|---|---|
| `~/Projects/db-context/databases/<name>/notes.md` | yes, business rules |
| `~/Projects/db-context/databases/<name>/queries/<slug>.sql` | only to see a saved query |
| `schema.json`, `overview.md`, `connection.env` | no |

Human-length detail is in [GUIDE.md](GUIDE.md). The calls above are sufficient. Do not invent flags.
