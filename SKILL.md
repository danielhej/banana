---
name: db-context
description: >-
  Read-only database context for MySQL, MariaDB, Postgres, SQLite, and any
  other SQLAlchemy dialect. Discovers a schema into a local pack, searches
  tables and columns, checks SQL before it runs, and refuses unknown names.
  Use when the user mentions a database, schema, table, column, SQL, query,
  MySQL, Postgres, SQLite, ClickHouse, دیتابیس, اسکیما, جدول, ستون, or کوئری,
  and when adding a new database connection.
---

# Database context

The tool owns schema discovery and SQL checks. Do not open `mysql`, `psql`, `pymysql`, or SQLAlchemy yourself. Do not read `schema.json`.

Command (either path works):

```bash
~/.cursor/skills/db-context/scripts/db list
~/Projects/db-context/scripts/db list
```

## New database

If `list` does not show the name, and the user gave a connection, add it once. That discovers the schema and writes `databases/<name>/`. Do not explore with SQL first.

```bash
scripts/db add NAME --url 'mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE'
scripts/db add NAME --dialect mysql --env-file /absolute/credentials.env --env-prefix FANBOT_DB
scripts/db add NAME --dialect postgres --host HOST --port 5432 --user USER --database DB --password-env DB_PASSWORD
```

`--env-prefix FANBOT_DB` reads `FANBOT_DB_HOST`, `FANBOT_DB_PORT`, `FANBOT_DB_USER`, `FANBOT_DB_PASSWORD`, and `FANBOT_DB_NAME` or `FANBOT_DB_DATABASE`. The password stays in that file. `connection.env` only stores the pointer.

If the user did not give a connection, ask once. Do not search the disk for `.env` files.

If the name already exists, do not add it again. `scripts/db refresh NAME` only when a column is missing or the user says the schema changed. Refresh keeps `notes.md`.

## Answer a question

1. `scripts/db list`
2. Read `databases/<name>/notes.md` when it exists.
3. `scripts/db search NAME words from the question`
4. `scripts/db describe NAME table` for the one or two tables you will query.
5. `scripts/db run NAME -q "SELECT ... LIMIT 50"`

If `run` rejects the SQL, use the column names it printed. Do not send the same SQL again. Do not raise the row cap to hunt for a column.

The first output line is `# db=... tables=... columns=... rows=...`. Use it when you tell the user what you queried.

## Writes

Read-only. Insert, update, delete, DDL, `FOR UPDATE`, and multiple statements are rejected. If the user needs a write, show the SQL in chat and stop. Azki databases stay read-only even if the user asks the agent to run the write.

## Remember a rule

When the user states a business rule or a column meaning:

```bash
scripts/db note NAME "Cancelled orders are excluded from revenue"
```

Do not save query results or row samples into notes.

## Reuse a query the user asked to keep

```bash
scripts/db save NAME pending -q "SELECT ..."
scripts/db run NAME --saved pending
```

`save` checks names and does not execute. Save only after the user asks.

## Output

Default text is enough. Add `--json` when the next step needs structured rows. Default cap is 200 (`--max-rows`, hard max 500). Sample takes no SQL and returns at most 20 rows:

```bash
scripts/db sample NAME table --limit 5
```

## Layout

| Path | Who reads it |
|---|---|
| `databases/<name>/connection.env` | tool only; credentials |
| `databases/<name>/schema.json` | tool only |
| `databases/<name>/overview.md` | index of table names |
| `databases/<name>/notes.md` | agent, business meaning |
| `databases/<name>/queries/*.sql` | saved queries |

Built-in drivers: MySQL, MariaDB (`mysql+pymysql`), Postgres (`postgresql+psycopg`), SQLite. Any other SQLAlchemy URL works after that driver is installed in `.venv`.
