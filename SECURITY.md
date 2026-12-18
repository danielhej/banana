# Security

`databases/` holds connection details and a copy of the schema. Keep a clone that has a real pack off a public machine.

Report a vulnerability here, not in a public issue. Do not include a connection string, password, or rows:

https://github.com/danielhej/banana/security/advisories/new

These paths are gitignored: `databases/*/connection.env`, `schema.json`, `overview.md`, `notes.md`, `queries/`, and `output.format`. `connection.env.example` is placeholders.

The parser rejects writes. The database account should still be read-only.
