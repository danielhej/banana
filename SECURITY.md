# Security

This tool stores database connection details and can read production data. Keep the repository clone private on any machine that has a real `databases/` pack.

## Reporting a vulnerability

Do not open a public issue for a security problem, and do not include a connection string, password, query result, or personal data.

Use GitHub private vulnerability reporting on this repository:

https://github.com/danielhej/db-context/security/advisories/new

## What to keep out of git

- `databases/*/connection.env`
- `databases/*/schema.json`, `overview.md`, `notes.md`, and `queries/`
- `output.format`
- anything under `.venv/`

`connection.env.example` has placeholders only. A real password belongs in a gitignored env file, or in a password environment variable named by `--password-env`.

## Expected use

Give the database account read-only rights. The parser rejects writes, but the database account is the real boundary. Do not point the tool at a user that can change data.
