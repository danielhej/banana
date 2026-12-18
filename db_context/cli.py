from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from db_context.config import (
    Connection,
    check_name,
    check_slug,
    data_root,
    db_dir,
    dialect_from_url,
    known_databases,
    load_connection,
    parse_env,
    values_from_prefix,
    write_env,
)
from db_context.discover import discover, load_pack, refresh_named_tables, write_pack
from db_context.errors import ToolError
from db_context.execute import connect, run_select, sample_sql
from db_context.preflight import check_sql, referenced_tables, syntax_summary
from db_context.formats import FORMATS, current_format, render_rows, resolve_format, save_format
from db_context.render import as_text, describe_text
from db_context.search import format_search, rank_tables
from db_context.sync import (
    _shell,
    apply_catalog,
    ensure_fresh,
    last_check_failed,
    sqlite_fingerprints,
    _mark,
)


def _pk(pack: dict, tables: list[str]) -> tuple[str, list[str]]:
    if len(tables) != 1:
        return "", []
    table = tables[0]
    meta = (pack.get("tables") or {}).get(table) or {}
    return table, list(meta.get("primary_key") or [])


def _render(rows: list[dict], meta: dict, args: argparse.Namespace, pack: dict | None) -> str:
    fmt = resolve_format(getattr(args, "format", None), getattr(args, "json", False))
    table, primary_key = _pk(pack or {}, list(meta.get("tables") or []))
    return render_rows(rows, meta, fmt, table=table, primary_key=primary_key)


def _print(payload: str, as_json_output: bool) -> None:
    sys.stdout.write(payload)
    if not payload.endswith("\n"):
        sys.stdout.write("\n")


def _engine(conn: Connection):
    try:
        return connect(conn)
    except ModuleNotFoundError as exc:
        raise ToolError(
            f"driver for `{conn.dialect}` is not installed in the skill venv ({exc}). "
            "Install it, then retry.",
            code=1,
        ) from exc


def refresh(name: str) -> dict:
    conn = load_connection(name)
    engine = _engine(conn)
    try:
        if conn.dialect in {"mysql", "mariadb", "postgres", "postgresql"}:
            pack = _shell(conn, conn.database or conn.sqlalchemy_url().database or "", conn.schema or "")
            apply_catalog(engine, conn, pack)
            pack = load_pack(name)
        else:
            pack = discover(
                engine,
                name=name,
                dialect=conn.dialect,
                database=conn.database or conn.sqlalchemy_url().database or "",
                schema=conn.schema,
            )
            if conn.dialect == "sqlite":
                pack["fingerprints"] = sqlite_fingerprints(engine)
            write_pack(name, pack)
    except SQLAlchemyError as exc:
        raise ToolError(conn.safe(str(exc)), code=1) from exc
    finally:
        engine.dispose()
    _mark(name, ok=True)
    print(
        f"# refreshed {name} tables={len(pack['tables'])} wrote={db_dir(name) / 'schema.json'}",
        file=sys.stderr,
    )
    return pack


def ensure_pack(name: str) -> dict:
    path = db_dir(name) / "schema.json"
    if not path.exists():
        if not (db_dir(name) / "connection.env").exists():
            load_connection(name)
        return refresh(name)
    return ensure_fresh(name)


def _warn_age(pack: dict) -> None:
    if not last_check_failed(pack.get("name") or ""):
        return
    raw = pack.get("discovered_at") or ""
    try:
        discovered = datetime.fromisoformat(raw)
    except ValueError:
        return
    if discovered.tzinfo is None:
        discovered = discovered.astimezone()
    age = datetime.now().astimezone() - discovered
    if age > timedelta(days=7):
        print(
            f"# schema pack is {age.days} days old — run: banana refresh {pack['name']}",
            file=sys.stderr,
        )


def _note_lines(name: str, table: str | None = None) -> list[str]:
    path = db_dir(name) / "notes.md"
    if not path.exists():
        return []
    lines = [line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()]
    if table is None:
        return [line for line in lines if line.strip()]
    folded = table.casefold()
    return [line for line in lines if folded in line.casefold()]


def cmd_list(_: argparse.Namespace) -> int:
    names = known_databases()
    if not names:
        print("(none)")
        return 0
    for name in names:
        pack_path = db_dir(name) / "schema.json"
        if not pack_path.exists():
            print(f"{name}\tnot-discovered")
            continue
        pack = json.loads(pack_path.read_text(encoding="utf-8"))
        notes = "notes" if (db_dir(name) / "notes.md").exists() else "no-notes"
        print(
            f"{name}\t{pack.get('dialect', '')}\ttables={len(pack.get('tables') or {})}\t"
            f"discovered={pack.get('discovered_at', '')}\t{notes}"
        )
    return 0


def _store_connection(name: str, mapping: dict[str, str]) -> None:
    folder = db_dir(name)
    path = folder / "connection.env"
    if path.exists():
        raise ToolError(f"`{name}` already exists. Run: banana refresh {name}")
    write_env(path, mapping)


def cmd_add(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    mapping: dict[str, str] = {}
    if args.url:
        url = make_url(args.url)
        if url.drivername.startswith("sqlite") and url.database and url.database != ":memory:":
            path = Path(url.database)
            if not path.is_absolute():
                path = (Path.cwd() / path).resolve()
            args.url = f"sqlite:///{path}"
        mapping["URL"] = args.url
        mapping["DIALECT"] = dialect_from_url(make_url(args.url))
    elif args.env_file:
        if not args.dialect:
            raise ToolError("--dialect is required with --env-file")
        env_path = Path(args.env_file).expanduser().resolve()
        mapping["DIALECT"] = args.dialect.lower()
        mapping["ENV_FILE"] = str(env_path)
        if args.env_prefix:
            picked = values_from_prefix(parse_env(env_path), args.env_prefix)
            for field in ("HOST", "PORT", "USER", "PASSWORD", "DATABASE"):
                key = picked.get(f"{field}_KEY", "")
                if key:
                    mapping[f"{field}_KEY"] = key
            if not mapping.get("DATABASE_KEY"):
                raise ToolError(f"no database key found for prefix {args.env_prefix}")
        else:
            for flag, field in (
                (args.host_key, "HOST"),
                (args.port_key, "PORT"),
                (args.user_key, "USER"),
                (args.password_key, "PASSWORD"),
                (args.database_key, "DATABASE"),
                (args.url_key, "URL"),
            ):
                if flag:
                    mapping[f"{field}_KEY"] = flag
            if "URL_KEY" not in mapping and "DATABASE_KEY" not in mapping and "HOST_KEY" not in mapping:
                raise ToolError("pass --env-prefix or --host-key/--database-key/--url-key")
    else:
        if not args.dialect or not args.database:
            raise ToolError("pass --url, or --env-file, or --dialect and --database")
        mapping["DIALECT"] = args.dialect.lower()
        if args.host:
            mapping["HOST"] = args.host
        if args.port:
            mapping["PORT"] = str(args.port)
        if args.user:
            mapping["USER"] = args.user
        if args.password_env:
            mapping["PASSWORD_ENV"] = args.password_env
        mapping["DATABASE"] = args.database
        if args.schema:
            mapping["SCHEMA"] = args.schema
    _store_connection(name, mapping)
    refresh(name)
    print(f"added {name}")
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    refresh(check_name(args.name))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    pack = ensure_pack(name)
    if not any(term.strip() for term in args.terms):
        raise ToolError("search needs at least one word")
    if args.limit < 1:
        raise ToolError("search limit must be at least 1")
    results = rank_tables(pack, args.terms, limit=args.limit)
    if args.json:
        _print(json.dumps({"database": name, "results": results}, ensure_ascii=False, indent=2), True)
    else:
        _print(format_search(results), False)
    return 0


def cmd_describe(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    pack = ensure_pack(name)
    tables = pack.get("tables") or {}
    folded = {key.casefold(): key for key in tables}
    canonical = folded.get(args.table.casefold())
    if not canonical:
        import difflib

        suggestions = difflib.get_close_matches(args.table, list(tables), n=6, cutoff=0.4)
        hint = f" closest: {', '.join(suggestions)}." if suggestions else ""
        raise ToolError(f"unknown table `{args.table}`.{hint} Use `banana search {name}`.")
    text = describe_text(canonical, tables[canonical], _note_lines(name, canonical))
    _print(text, False)
    return 0


def _cap(value: int, hard: int) -> int:
    if value < 1:
        raise ToolError("row cap must be at least 1")
    if value > hard:
        raise ToolError(f"row cap cannot exceed {hard}")
    return value


def _read_sql_file(path: str) -> str:
    file = Path(path).expanduser()
    if not file.is_file():
        raise ToolError(f"SQL file not found: {file}")
    text = file.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ToolError(f"SQL file is empty: {file}")
    return text


def _sql_from_args(args: argparse.Namespace, name: str | None) -> str:
    chosen = []
    inline = getattr(args, "sql", None)
    if inline and inline.startswith("@") and Path(inline[1:]).expanduser().is_file():
        inline = _read_sql_file(inline[1:])
    if getattr(args, "saved", None):
        chosen.append("saved")
    if getattr(args, "query", None):
        chosen.append("query")
    if inline:
        chosen.append("inline")
    if getattr(args, "file", None):
        chosen.append("file")
    piped = not sys.stdin.isatty()
    force_stdin = getattr(args, "stdin", False)
    if force_stdin or (piped and not chosen):
        chosen.append("stdin")
    if len(chosen) > 1:
        raise ToolError("pass only one SQL input: inline SQL, -q, -i/--file, --saved, or stdin")
    if not chosen:
        raise ToolError("pass SQL as an argument, -q, -i/--file, --saved, or stdin")
    source = chosen[0]
    if source == "saved":
        if not name:
            raise ToolError("--saved needs a database name")
        slug = check_slug(args.saved)
        path = db_dir(name) / "queries" / f"{slug}.sql"
        if not path.exists():
            raise ToolError(f"no saved query `{slug}`")
        return path.read_text(encoding="utf-8")
    if source == "query":
        return args.query
    if source == "inline":
        return inline
    if source == "file":
        return _read_sql_file(args.file)
    return sys.stdin.read()


def add_sql_source(parser: argparse.ArgumentParser, *, positional: bool) -> None:
    if positional:
        parser.add_argument("sql", nargs="?", help="inline SQL, or @file.sql")
    parser.add_argument("-q", "--query", help="inline SQL")
    parser.add_argument("-i", "--file", help="read SQL from a file")
    parser.add_argument("--saved", help="saved query name")
    parser.add_argument("--stdin", action="store_true", help="read SQL from stdin")


_SCHEMA_DRIFT = re.compile(
    r"unknown column|no such column|no such table|"
    r"table .+ does(?:n't| not) exist|"
    r"column .+ does not exist|relation .+ does not exist",
    re.I,
)


def _is_name_mismatch(message: str) -> bool:
    text = message.casefold()
    return "unknown column" in text or "unknown table" in text


def _refresh_mentioned(conn: Connection, sql: str) -> bool:
    names = referenced_tables(sql, conn.dialect)
    if not names:
        return False
    engine = _engine(conn)
    try:
        pack = load_pack(conn.name)
        changed = refresh_named_tables(engine, pack, names)
    finally:
        engine.dispose()
    if changed:
        print(f"# schema refreshed: {', '.join(changed)}", file=sys.stderr)
    return bool(changed)


def _check_with_refresh(conn: Connection, sql: str, pack: dict) -> tuple[object, dict]:
    try:
        return check_sql(sql, dialect=conn.dialect, pack=pack), pack
    except ToolError as exc:
        if not _is_name_mismatch(str(exc)):
            raise
        if not _refresh_mentioned(conn, sql):
            raise
        pack = load_pack(conn.name)
        return check_sql(sql, dialect=conn.dialect, pack=pack), pack


def _execute(name: str, sql: str, args: argparse.Namespace, *, max_rows: int, dry_run: bool) -> int:
    conn = load_connection(name)
    pack = ensure_pack(name)
    _warn_age(pack)
    checked, pack = _check_with_refresh(conn, sql, pack)
    meta = {
        "db": name,
        "dialect": conn.dialect,
        "tables": checked.tables,
        "columns": checked.columns,
        "mode": "read",
    }
    if dry_run:
        meta["dry_run"] = True
        _print(as_text([], meta), False)
        return 0
    engine = _engine(conn)
    try:
        try:
            rows, truncated = run_select(engine, conn, sql, max_rows=max_rows)
        except ToolError as exc:
            if exc.code != 1 or not _SCHEMA_DRIFT.search(str(exc)):
                raise
            engine.dispose()
            engine = None
            if not _refresh_mentioned(conn, sql):
                raise
            pack = load_pack(name)
            checked = check_sql(sql, dialect=conn.dialect, pack=pack)
            meta["tables"] = checked.tables
            meta["columns"] = checked.columns
            engine = _engine(conn)
            rows, truncated = run_select(engine, conn, sql, max_rows=max_rows)
    finally:
        if engine is not None:
            engine.dispose()
    meta["rows"] = len(rows)
    meta["truncated"] = truncated
    _print(_render(rows, meta, args, pack), False)
    return 0


def _leading_index(meta: dict, column: str) -> str | None:
    folded = column.casefold()
    primary_key = meta.get("primary_key") or []
    if primary_key and primary_key[0].casefold() == folded:
        return "primary_key"
    for index in meta.get("indexes") or []:
        columns = [name for name in (index.get("columns") or []) if name]
        if columns and columns[0].casefold() == folded:
            return index.get("name") or "index"
    return None


def _leading_names(meta: dict) -> list[str]:
    found: list[str] = []
    primary_key = meta.get("primary_key") or []
    if primary_key:
        found.append(primary_key[0])
    for index in meta.get("indexes") or []:
        columns = [name for name in (index.get("columns") or []) if name]
        if columns and columns[0] not in found:
            found.append(columns[0])
    return found


def cmd_values(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    conn = load_connection(name)
    pack = ensure_pack(name)
    tables = pack.get("tables") or {}
    folded = {key.casefold(): key for key in tables}
    canonical = folded.get(args.table.casefold())
    if not canonical:
        raise ToolError(f"unknown table `{args.table}`. Use `banana search {name}`.")
    meta = tables[canonical]
    columns = {column["name"].casefold(): column["name"] for column in meta.get("columns") or []}
    column = columns.get(args.column.casefold())
    if not column:
        raise ToolError(f"unknown column `{args.column}` on {canonical}. Use `banana describe {name} {canonical}`.")
    via = _leading_index(meta, column)
    if not via:
        leading = ", ".join(_leading_names(meta)) or "(none)"
        raise ToolError(
            f"column `{column}` is not a leading index on {canonical}. "
            f"leading indexes: {leading}. Refusing a table scan."
        )
    limit = _cap(args.limit, 50)
    engine = _engine(conn)
    try:
        quote = engine.dialect.identifier_preparer.quote
        table_sql = quote(canonical)
        schema = pack.get("schema") or ""
        if schema:
            table_sql = quote(schema) + "." + table_sql
        sql = (
            f"SELECT {quote(column)} AS value, COUNT(*) AS n FROM {table_sql} "
            f"GROUP BY {quote(column)} ORDER BY 2 DESC LIMIT {limit + 1}"
        )
        rows, truncated = run_select(engine, conn, sql, max_rows=limit)
    finally:
        engine.dispose()
    for row in rows:
        value = row.get("value")
        if isinstance(value, str) and len(value) > 80:
            row["value"] = value[:77] + "..."
    header = {
        "db": name,
        "dialect": conn.dialect,
        "tables": [canonical],
        "columns": [column],
        "indexed": via,
        "rows": len(rows),
        "truncated": truncated,
        "mode": "read",
    }
    _print(_render(rows, header, args, pack), False)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    sql = _sql_from_args(args, name)
    return _execute(
        name,
        sql,
        args,
        max_rows=_cap(args.max_rows, 500),
        dry_run=args.dry_run,
    )


def cmd_sample(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    conn = load_connection(name)
    pack = ensure_pack(name)
    tables = pack.get("tables") or {}
    folded = {key.casefold(): key for key in tables}
    canonical = folded.get(args.table.casefold())
    if not canonical:
        raise ToolError(f"unknown table `{args.table}`. Use `banana search {name}`.")
    limit = _cap(args.limit, 20)
    engine = _engine(conn)
    try:
        sql = sample_sql(engine, canonical, schema=pack.get("schema") or "", limit=limit)
        rows, truncated = run_select(engine, conn, sql, max_rows=limit)
    finally:
        engine.dispose()
    meta = {
        "db": name,
        "dialect": conn.dialect,
        "tables": [canonical],
        "columns": ["*"],
        "rows": len(rows),
        "truncated": truncated,
        "mode": "read",
    }
    _print(_render(rows, meta, args, pack), False)
    return 0


def cmd_format(args: argparse.Namespace) -> int:
    if not args.name:
        print(current_format())
        print("formats: " + ", ".join(FORMATS))
        return 0
    chosen = save_format(args.name)
    print(f"default format: {chosen}")
    return 0


def cmd_note(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    if not (db_dir(name) / "connection.env").exists():
        load_connection(name)
    text = " ".join(args.text).strip()
    if not text:
        raise ToolError("note text is empty")
    path = db_dir(name) / "notes.md"
    if not path.exists():
        path.write_text(f"# {name}\n\n## Rules\n", encoding="utf-8")
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n- {stamp} — {text}\n")
    print(f"noted {name}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    sql = _sql_from_args(args, args.name)
    if args.syntax or not args.name:
        dialect = (args.dialect or "").lower()
        if args.name and not dialect:
            dialect = load_connection(check_name(args.name)).dialect
        if not dialect:
            raise ToolError("pass a database name or --dialect")
        print(syntax_summary(sql, dialect))
        return 0
    name = check_name(args.name)
    conn = load_connection(name)
    pack = ensure_pack(name)
    checked, _pack = _check_with_refresh(conn, sql, pack)
    columns = ",".join(checked.columns) if checked.columns else "-"
    tables = ",".join(checked.tables) if checked.tables else "-"
    print(f"# check ok dialect={conn.dialect} statement=read tables={tables} columns={columns}")
    return 0


def cmd_save(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    slug = check_slug(args.slug)
    sql = _sql_from_args(args, name)
    if not sql.strip():
        raise ToolError("pass SQL as an argument, -q, -i/--file, or stdin")
    conn = load_connection(name)
    pack = ensure_pack(name)
    _check_with_refresh(conn, sql, pack)
    folder = db_dir(name) / "queries"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slug}.sql"
    path.write_text(sql.strip() + "\n", encoding="utf-8")
    print(f"saved {name} {slug}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="db", description="Database context tool")
    sub = parser.add_subparsers(dest="command", required=True)

    list_cmd = sub.add_parser("list", help="show known databases")
    list_cmd.set_defaults(func=cmd_list)

    add = sub.add_parser("add", help="register a database and discover its schema")
    add.add_argument("name")
    add.add_argument("--url")
    add.add_argument("--dialect")
    add.add_argument("--host")
    add.add_argument("--port", type=int)
    add.add_argument("--user")
    add.add_argument("--database")
    add.add_argument("--schema")
    add.add_argument("--password-env", help="environment variable that holds the password")
    add.add_argument("--env-file")
    add.add_argument("--env-prefix", help="prefix such as APP_DB")
    add.add_argument("--host-key")
    add.add_argument("--port-key")
    add.add_argument("--user-key")
    add.add_argument("--password-key")
    add.add_argument("--database-key")
    add.add_argument("--url-key")
    add.set_defaults(func=cmd_add)

    refresh_cmd = sub.add_parser("refresh", help="rediscover schema; notes.md is kept")
    refresh_cmd.add_argument("name")
    refresh_cmd.set_defaults(func=cmd_refresh)

    search = sub.add_parser("search", help="find tables and columns in the local pack")
    search.add_argument("name")
    search.add_argument("terms", nargs="+")
    search.add_argument("--limit", type=int, default=8, help="max tables to return (default 8)")
    search.add_argument("--json", action="store_true")
    search.set_defaults(func=cmd_search)

    describe = sub.add_parser("describe", help="show one table from the local pack")
    describe.add_argument("name")
    describe.add_argument("table")
    describe.set_defaults(func=cmd_describe)

    run = sub.add_parser("run", help="check SQL, then run it read-only")
    run.add_argument("name")
    add_sql_source(run, positional=True)
    run.add_argument("--max-rows", type=int, default=200)
    run.add_argument("--format", "-f", help="output format; default is `banana format`")
    run.add_argument("--json", action="store_true", help="same as --format json")
    run.add_argument("--dry-run", action="store_true")
    run.set_defaults(func=cmd_run)

    sample = sub.add_parser("sample", help="return a few rows from one known table")
    sample.add_argument("name")
    sample.add_argument("table")
    sample.add_argument("--limit", type=int, default=5)
    sample.add_argument("--format", "-f")
    sample.add_argument("--json", action="store_true")
    sample.set_defaults(func=cmd_sample)

    values = sub.add_parser("values", help="top values of one leading indexed column")
    values.add_argument("name")
    values.add_argument("table")
    values.add_argument("column")
    values.add_argument("--limit", type=int, default=20)
    values.add_argument("--format", "-f")
    values.add_argument("--json", action="store_true")
    values.set_defaults(func=cmd_values)

    check = sub.add_parser("check", help="check SQL syntax and, with a database, table and column names")
    check.add_argument("name", nargs="?", help="database name; omit with --dialect for syntax only")
    check.add_argument("--dialect", help="parser dialect when no database is given")
    check.add_argument("--syntax", action="store_true", help="parse only; do not match the schema pack")
    add_sql_source(check, positional=True)
    check.set_defaults(func=cmd_check)

    fmt = sub.add_parser("format", help="show or set the default result format")
    fmt.add_argument("name", nargs="?", help="format name to save as the default")
    fmt.set_defaults(func=cmd_format)

    note = sub.add_parser("note", help="append a business rule")
    note.add_argument("name")
    note.add_argument("text", nargs="+")
    note.set_defaults(func=cmd_note)

    save = sub.add_parser("save", help="store a checked query for reuse")
    save.add_argument("name")
    save.add_argument("slug")
    add_sql_source(save, positional=True)
    save.set_defaults(func=cmd_save)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        data_root().mkdir(parents=True, exist_ok=True)
        return args.func(args)
    except ToolError as exc:
        print(str(exc), file=sys.stderr)
        return exc.code
    except BrokenPipeError:
        return 0
