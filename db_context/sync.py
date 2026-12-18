"""Keep a saved schema aligned with the database without a manual refresh.

Supported catalogs (one or two metadata queries): MySQL, MariaDB, Postgres, SQLite.
Other dialects keep the pack until `refresh`. A successful check is remembered for
DB_CONTEXT_SYNC_SECONDS (default 6 hours) so a burst of commands does not reconnect.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from db_context.config import Connection, db_dir, load_connection
from db_context.discover import _table_info, write_pack
from db_context.execute import connect

_DEFAULT_TTL = 6 * 60 * 60


def sync_ttl() -> int:
    raw = os.environ.get("DB_CONTEXT_SYNC_SECONDS", str(_DEFAULT_TTL))
    try:
        return int(raw)
    except ValueError:
        return _DEFAULT_TTL


def _checked_file(name: str):
    return db_dir(name) / ".checked"


def _mark(name: str, ok: bool) -> None:
    _checked_file(name).write_text("ok\n" if ok else "fail\n", encoding="utf-8")


def last_check_failed(name: str) -> bool:
    path = _checked_file(name)
    if not path.exists():
        return False
    return path.read_text(encoding="utf-8").startswith("fail")


def _recent(name: str) -> bool:
    ttl = sync_ttl()
    if ttl <= 0:
        return False
    path = _checked_file(name)
    if not path.exists():
        return False
    return (datetime.now().timestamp() - path.stat().st_mtime) < ttl


def _signature(meta: dict | None) -> str | None:
    if not meta:
        return None
    payload = {
        "kind": meta.get("kind") or "table",
        "columns": [
            [column.get("name"), column.get("type") or "", bool(column.get("nullable", True)), column.get("comment") or ""]
            for column in meta.get("columns") or []
        ],
        "primary_key": list(meta.get("primary_key") or []),
        "indexes": [
            [index.get("name") or "", list(index.get("columns") or []), bool(index.get("unique"))]
            for index in meta.get("indexes") or []
        ],
        "foreign_keys": [
            [
                list(fk.get("columns") or []),
                fk.get("referred_table") or "",
                list(fk.get("referred_columns") or []),
            ]
            for fk in meta.get("foreign_keys") or []
        ],
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def changed_tables(old: dict, new: dict) -> list[str]:
    names = set(old) | set(new)
    return sorted(name for name in names if _signature(old.get(name)) != _signature(new.get(name)))


def _fetch(engine: Engine, sql: str, params: dict) -> list[dict]:
    with engine.connect() as db:
        return [dict(row) for row in db.execute(text(sql), params).mappings()]


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def mysql_tables(engine: Engine, schema: str) -> dict[str, dict]:
    params = {"schema": schema}
    kinds = {
        row["TABLE_NAME"]: "view" if str(row["TABLE_TYPE"]).upper() == "VIEW" else "table"
        for row in _fetch(
            engine,
            "SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA = :schema",
            params,
        )
    }
    tables: dict[str, dict] = {
        name: {"kind": kind, "columns": [], "primary_key": [], "foreign_keys": [], "indexes": []}
        for name, kind in kinds.items()
        if not str(name).startswith("sqlite_")
    }
    for row in _fetch(
        engine,
        """
        SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_COMMENT
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = :schema
        ORDER BY TABLE_NAME, ORDINAL_POSITION
        """,
        params,
    ):
        meta = tables.get(row["TABLE_NAME"])
        if meta is None:
            continue
        item = {
            "name": row["COLUMN_NAME"],
            "type": row["COLUMN_TYPE"] or "",
            "nullable": str(row["IS_NULLABLE"]).upper() == "YES",
        }
        if row.get("COLUMN_COMMENT"):
            item["comment"] = str(row["COLUMN_COMMENT"])
        meta["columns"].append(item)
    indexes: dict[tuple[str, str], dict] = {}
    for row in _fetch(
        engine,
        """
        SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = :schema
        ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX
        """,
        params,
    ):
        meta = tables.get(row["TABLE_NAME"])
        if meta is None or not row.get("COLUMN_NAME"):
            continue
        if row["INDEX_NAME"] == "PRIMARY":
            meta["primary_key"].append(row["COLUMN_NAME"])
            continue
        key = (row["TABLE_NAME"], row["INDEX_NAME"])
        bucket = indexes.setdefault(
            key,
            {"name": row["INDEX_NAME"], "columns": [], "unique": not bool(row["NON_UNIQUE"])},
        )
        bucket["columns"].append(row["COLUMN_NAME"])
    for (table, _), index in indexes.items():
        tables[table]["indexes"].append(index)
    foreign: dict[tuple[str, str], dict] = {}
    for row in _fetch(
        engine,
        """
        SELECT TABLE_NAME, CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME,
               REFERENCED_COLUMN_NAME, ORDINAL_POSITION
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA = :schema AND REFERENCED_TABLE_NAME IS NOT NULL
        ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION
        """,
        params,
    ):
        meta = tables.get(row["TABLE_NAME"])
        if meta is None:
            continue
        key = (row["TABLE_NAME"], row["CONSTRAINT_NAME"])
        bucket = foreign.setdefault(
            key,
            {
                "columns": [],
                "referred_table": row["REFERENCED_TABLE_NAME"] or "",
                "referred_columns": [],
            },
        )
        bucket["columns"].append(row["COLUMN_NAME"])
        bucket["referred_columns"].append(row["REFERENCED_COLUMN_NAME"] or "")
    for (table, _), fk in foreign.items():
        tables[table]["foreign_keys"].append(fk)
    return tables


def postgres_tables(engine: Engine, schema: str) -> dict[str, dict]:
    params = {"schema": schema}
    tables: dict[str, dict] = {}
    for row in _fetch(
        engine,
        """
        SELECT c.relname AS table_name, c.relkind AS kind
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = :schema AND c.relkind IN ('r', 'p', 'v', 'm')
        ORDER BY c.relname
        """,
        params,
    ):
        kind = {"v": "view", "m": "materialized_view"}.get(row["kind"], "table")
        tables[row["table_name"]] = {
            "kind": kind,
            "columns": [],
            "primary_key": [],
            "foreign_keys": [],
            "indexes": [],
        }
    for row in _fetch(
        engine,
        """
        SELECT c.relname AS table_name, a.attname AS column_name,
               pg_catalog.format_type(a.atttypid, a.atttypmod) AS column_type,
               NOT a.attnotnull AS nullable,
               col_description(a.attrelid, a.attnum) AS comment
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = :schema AND c.relkind IN ('r', 'p', 'v', 'm')
          AND a.attnum > 0 AND NOT a.attisdropped
        ORDER BY c.relname, a.attnum
        """,
        params,
    ):
        meta = tables.get(row["table_name"])
        if meta is None:
            continue
        item = {
            "name": row["column_name"],
            "type": row["column_type"] or "",
            "nullable": bool(row["nullable"]),
        }
        if row.get("comment"):
            item["comment"] = str(row["comment"])
        meta["columns"].append(item)
    for row in _fetch(
        engine,
        """
        SELECT tc.table_name, kcu.column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
         AND tc.table_name = kcu.table_name
        WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = :schema
        ORDER BY tc.table_name, kcu.ordinal_position
        """,
        params,
    ):
        meta = tables.get(row["table_name"])
        if meta is not None:
            meta["primary_key"].append(row["column_name"])
    indexes: dict[tuple[str, str], dict] = {}
    for row in _fetch(
        engine,
        """
        SELECT t.relname AS table_name, i.relname AS index_name, a.attname AS column_name,
               ix.indisunique AS is_unique
        FROM pg_index ix
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_class i ON i.oid = ix.indexrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN LATERAL unnest(ix.indkey) WITH ORDINALITY AS x(attnum, ord) ON x.attnum > 0
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = x.attnum
        WHERE n.nspname = :schema AND NOT ix.indisprimary
        ORDER BY t.relname, i.relname, x.ord
        """,
        params,
    ):
        if row["table_name"] not in tables:
            continue
        key = (row["table_name"], row["index_name"])
        bucket = indexes.setdefault(
            key,
            {"name": row["index_name"], "columns": [], "unique": bool(row["is_unique"])},
        )
        bucket["columns"].append(row["column_name"])
    for (table, _), index in indexes.items():
        tables[table]["indexes"].append(index)
    foreign: dict[tuple[str, str], dict] = {}
    for row in _fetch(
        engine,
        """
        SELECT tc.table_name, tc.constraint_name, kcu.column_name,
               ccu.table_name AS foreign_table_name, ccu.column_name AS foreign_column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
        JOIN information_schema.constraint_column_usage ccu
          ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
        WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = :schema
        ORDER BY tc.table_name, tc.constraint_name, kcu.ordinal_position
        """,
        params,
    ):
        if row["table_name"] not in tables:
            continue
        key = (row["table_name"], row["constraint_name"])
        bucket = foreign.setdefault(
            key,
            {
                "columns": [],
                "referred_table": row["foreign_table_name"] or "",
                "referred_columns": [],
            },
        )
        bucket["columns"].append(row["column_name"])
        bucket["referred_columns"].append(row["foreign_column_name"] or "")
    for (table, _), fk in foreign.items():
        tables[table]["foreign_keys"].append(fk)
    return tables


def sqlite_fingerprints(engine: Engine) -> dict[str, str]:
    with engine.connect() as db:
        rows = db.execute(
            text(
                """
                SELECT type, name, tbl_name, sql
                FROM sqlite_master
                WHERE type IN ('table', 'view', 'index')
                  AND name NOT LIKE 'sqlite_%'
                ORDER BY tbl_name, type, name
                """
            )
        ).fetchall()
    grouped: dict[str, list[str]] = {}
    for row_type, name, table_name, sql in rows:
        key = table_name or name
        grouped.setdefault(key, []).append(f"{row_type}:{name}:{sql or ''}")
    return {table: "\n".join(parts) for table, parts in grouped.items()}


def _shell(conn: Connection, database: str, schema: str) -> dict:
    return {
        "name": conn.name,
        "dialect": conn.dialect,
        "database": database,
        "schema": schema,
        "discovered_at": _now(),
        "tables": {},
    }


def _database_name(conn: Connection) -> str:
    if conn.database:
        return conn.database
    url = conn.sqlalchemy_url()
    return url.database or ""


def apply_catalog(engine: Engine, conn: Connection, pack: dict) -> list[str]:
    """Return tables whose structure changed. Writes the pack when something changed."""
    if conn.dialect in {"mysql", "mariadb"}:
        schema = _database_name(conn)
        if not schema:
            return []
        built = mysql_tables(engine, schema)
        pack.setdefault("schema", "")
    elif conn.dialect in {"postgres", "postgresql"}:
        schema = conn.schema or pack.get("schema") or "public"
        built = postgres_tables(engine, schema)
        pack["schema"] = schema
    elif conn.dialect == "sqlite":
        return _apply_sqlite(engine, conn, pack)
    else:
        return []
    changed = changed_tables(pack.get("tables") or {}, built)
    if not changed:
        return []
    pack["tables"] = built
    pack["discovered_at"] = _now()
    pack["database"] = _database_name(conn) or pack.get("database") or ""
    write_pack(conn.name, pack)
    return changed


def _apply_sqlite(engine: Engine, conn: Connection, pack: dict) -> list[str]:
    live = sqlite_fingerprints(engine)
    old = pack.get("fingerprints") or {}
    if old:
        changed = sorted(name for name in set(live) | set(old) if live.get(name) != old.get(name))
    else:
        changed = sorted(live)
    if not changed and old:
        return []
    if changed:
        inspector = inspect(engine)
        tables = pack.setdefault("tables", {})
        for name in changed:
            if name not in live:
                tables.pop(name, None)
                continue
            kind = "view" if any(line.startswith("view:") for line in live[name].splitlines()) else "table"
            tables[name] = _table_info(inspector, name, kind, None)
        pack["discovered_at"] = _now()
    pack["fingerprints"] = live
    write_pack(conn.name, pack)
    return changed


def build_pack(engine: Engine, conn: Connection) -> dict:
    database = _database_name(conn)
    schema = conn.schema or ("public" if conn.dialect in {"postgres", "postgresql"} else "")
    pack = _shell(conn, database, schema)
    apply_catalog(engine, conn, pack)
    if conn.dialect == "sqlite" and "fingerprints" not in pack:
        pack["fingerprints"] = sqlite_fingerprints(engine)
        write_pack(conn.name, pack)
    return pack


def ensure_fresh(name: str) -> dict:
    from db_context.discover import load_pack

    pack = load_pack(name)
    if _recent(name):
        return pack
    conn = load_connection(name)
    if conn.dialect not in {"mysql", "mariadb", "postgres", "postgresql", "sqlite"}:
        return pack
    try:
        engine = connect(conn)
    except Exception:
        _mark(name, ok=False)
        return pack
    try:
        changed = apply_catalog(engine, conn, pack)
    except SQLAlchemyError as exc:
        _mark(name, ok=False)
        print(f"# schema check skipped: {conn.safe(str(exc))}", file=sys.stderr)
        return pack
    finally:
        engine.dispose()
    _mark(name, ok=True)
    if changed:
        shown = ", ".join(changed[:12])
        if len(changed) > 12:
            shown += f", +{len(changed) - 12}"
        print(f"# schema updated: {shown}", file=sys.stderr)
        return load_pack(name)
    return pack
