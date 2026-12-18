# Contributing

Issues and pull requests are welcome once the repository is public. Until then, access is limited to people invited to the private repository.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m unittest tests.test_db_context
```

Tests use a temporary SQLite database. They must not read or write `databases/`.

## Pull requests

- Keep the tool read-only. Do not add a flag that executes writes.
- Do not commit connection files, discovered schemas, notes, saved queries, or sample rows.
- Use generic names in docs and tests. Do not paste a real schema or a real host.
- Describe why the change is needed. Run the unit tests before opening the pull request.
