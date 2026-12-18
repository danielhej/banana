# Contributing

```bash
uv sync
uv run python -m unittest tests.test_db_context
```

Tests use a temporary SQLite file and must not touch `databases/`.

Do not add a path that executes writes. Do not commit connection files, schemas, notes, or rows. Examples use made-up names.
