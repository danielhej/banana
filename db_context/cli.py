from __future__ import annotations

import argparse
import json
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
from db_context.discover import discover, load_pack, write_pack
from db_context.errors import ToolError
from db_context.execute import connect, run_select, sample_sql
from db_context.preflight import check_sql
from db_context.render import as_json, as_text, describe_text, search_text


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
        pack = discover(
            engine,
            name=name,
            dialect=conn.dialect,
            database=conn.database or conn.sqlalchemy_url().database or "",
            schema=conn.schema,
        )
    except SQLAlchemyError as exc:
        raise ToolError(conn.safe(str(exc)), code=1) from exc
    finally:
        engine.dispose()
    folder = write_pack(name, pack)
    print(
        f"# refreshed {name} tables={len(pack['tables'])} wrote={folder / 'schema.json'}",
        file=sys.stderr,
    )
    return pack


def ensure_pack(name: str) -> dict:
    path = db_dir(name) / "schema.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if not (db_dir(name) / "connection.env").exists():
        load_connection(name)
    return refresh(name)


def _warn_age(pack: dict) -> None:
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
            f"# schema pack is {age.days} days old — run: scripts/db refresh {pack['name']}",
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
        raise ToolError(f"`{name}` already exists. Run: scripts/db refresh {name}")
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


def _search_hits(pack: dict, terms: list[str], limit: int) -> list[str]:
    folded = [term.casefold() for term in terms if term.strip()]
    if not folded:
        raise ToolError("search needs at least one word")
    table_hits = []
    column_hits = []
    for table, meta in sorted((pack.get("tables") or {}).items()):
        if any(term in table.casefold() for term in folded):
            cols = len(meta.get("columns") or [])
            table_hits.append(f"table\t{table}\t{meta.get('kind', 'table')}\t{cols} columns")
        for column in meta.get("columns") or []:
            name = column["name"]
            if any(term in name.casefold() for term in folded):
                extra = ""
                for fk in meta.get("foreign_keys") or []:
                    if name in (fk.get("columns") or []):
                        ref_cols = ",".join(fk.get("referred_columns") or [])
                        extra = f"\t-> {fk.get('referred_table')}.{ref_cols}"
                        break
                column_hits.append(f"column\t{table}.{name}\t{column.get('type', '')}{extra}")
    return (table_hits + column_hits)[:limit]


def cmd_search(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    pack = ensure_pack(name)
    hits = _search_hits(pack, args.terms, args.limit)
    payload = search_text(hits)
    if args.json:
        _print(json.dumps({"database": name, "matches": hits}, ensure_ascii=False, indent=2), True)
    else:
        _print(payload, False)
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
        raise ToolError(f"unknown table `{args.table}`.{hint} Use `scripts/db search {name}`.")
    text = describe_text(canonical, tables[canonical], _note_lines(name, canonical))
    _print(text, False)
    return 0


def _cap(value: int, hard: int) -> int:
    if value < 1:
        raise ToolError("row cap must be at least 1")
    if value > hard:
        raise ToolError(f"row cap cannot exceed {hard}")
    return value


def _sql_from_args(args: argparse.Namespace, name: str) -> str:
    if getattr(args, "saved", None):
        slug = check_slug(args.saved)
        path = db_dir(name) / "queries" / f"{slug}.sql"
        if not path.exists():
            raise ToolError(f"no saved query `{slug}`")
        return path.read_text(encoding="utf-8")
    if args.query:
        return args.query
    if args.file:
        return Path(args.file).read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise ToolError("pass -q, --file, or --saved")


def _execute(name: str, sql: str, *, max_rows: int, as_json_output: bool, dry_run: bool) -> int:
    conn = load_connection(name)
    pack = ensure_pack(name)
    _warn_age(pack)
    checked = check_sql(sql, dialect=conn.dialect, pack=pack)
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
        rows, truncated = run_select(engine, conn, sql, max_rows=max_rows)
    finally:
        engine.dispose()
    meta["rows"] = len(rows)
    meta["truncated"] = truncated
    payload = as_json(rows, meta) if as_json_output else as_text(rows, meta)
    _print(payload, as_json_output)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    sql = _sql_from_args(args, name)
    return _execute(
        name,
        sql,
        max_rows=_cap(args.max_rows, 500),
        as_json_output=args.json,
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
        raise ToolError(f"unknown table `{args.table}`. Use `scripts/db search {name}`.")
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
    payload = as_json(rows, meta) if args.json else as_text(rows, meta)
    _print(payload, args.json)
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


def cmd_save(args: argparse.Namespace) -> int:
    name = check_name(args.name)
    slug = check_slug(args.slug)
    sql = args.query or (Path(args.file).read_text(encoding="utf-8") if args.file else "")
    if not sql.strip():
        raise ToolError("pass -q or --file")
    conn = load_connection(name)
    pack = ensure_pack(name)
    check_sql(sql, dialect=conn.dialect, pack=pack)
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
    add.add_argument("--env-prefix", help="prefix such as FANBOT_DB or BIMITO_MYSQL")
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
    search.add_argument("--limit", type=int, default=40)
    search.add_argument("--json", action="store_true")
    search.set_defaults(func=cmd_search)

    describe = sub.add_parser("describe", help="show one table from the local pack")
    describe.add_argument("name")
    describe.add_argument("table")
    describe.set_defaults(func=cmd_describe)

    run = sub.add_parser("run", help="check SQL, then run it read-only")
    run.add_argument("name")
    run.add_argument("-q", "--query")
    run.add_argument("--file")
    run.add_argument("--saved")
    run.add_argument("--max-rows", type=int, default=200)
    run.add_argument("--json", action="store_true")
    run.add_argument("--dry-run", action="store_true")
    run.set_defaults(func=cmd_run)

    sample = sub.add_parser("sample", help="return a few rows from one known table")
    sample.add_argument("name")
    sample.add_argument("table")
    sample.add_argument("--limit", type=int, default=5)
    sample.add_argument("--json", action="store_true")
    sample.set_defaults(func=cmd_sample)

    note = sub.add_parser("note", help="append a business rule")
    note.add_argument("name")
    note.add_argument("text", nargs="+")
    note.set_defaults(func=cmd_note)

    save = sub.add_parser("save", help="store a checked query for reuse")
    save.add_argument("name")
    save.add_argument("slug")
    save.add_argument("-q", "--query")
    save.add_argument("--file")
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
