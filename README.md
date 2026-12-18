# db-context

Read-only database context for coding agents. The agent calls `db` instead of opening `mysql`, `psql`, or a database driver. The tool discovers a schema once, checks table and column names before execution, and runs only read-only SQL.

Full behavior is in [GUIDE.md](GUIDE.md). The agent contract is [SKILL.md](SKILL.md).

## Install

Python 3.11 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

That puts `db` on the virtualenv path. To call it from any directory, link `scripts/db` onto your `PATH`, or run:

```bash
.venv/bin/python -m db_context list
```

To let an agent load the skill, link this repository into that agent's skills directory. The link target must be this repository, because `SKILL.md` lives at the root.

## Use

```bash
db add shop --url 'sqlite:///./shop.sqlite'
db search shop order
db describe shop orders
db check shop -q "SELECT id, status FROM orders LIMIT 20"
db run shop -q "SELECT id, status FROM orders LIMIT 20"
```

`add` writes `databases/<name>/`. Passwords, discovered schemas, notes, and saved queries stay in that directory and are gitignored. Use a database user that can only read.

Default output is `tsv`. `db format` shows or sets the default. `db check` parses SQL and, with a database name, checks names without executing.

## Safety

The tool rejects `INSERT`, `UPDATE`, `DELETE`, DDL, `FOR UPDATE`, and more than one statement. Do not commit `databases/`, `.env` files, or query results. Report a vulnerability privately; see [SECURITY.md](SECURITY.md).

## Develop

```bash
.venv/bin/python -m unittest tests.test_db_context
```

## License

[MIT](LICENSE)
