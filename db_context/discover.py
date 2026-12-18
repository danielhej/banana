from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from db_context.config import db_dir
from db_context.errors import ToolError


def _schema_for(conn_schema: str, dialect: str) -> str | None:
    if conn_schema:
        return conn_schema
    if dialect in {"postgres", "postgresql"}:
        return "public"
    return None


def discover(engine: Engine, *, name: str, dialect: str, database: str, schema: str) -> dict:
    inspector = inspect(engine)
    db_schema = _schema_for(schema, dialect)
    try:
        tables = list(inspector.get_table_names(schema=db_schema))
    except TypeError:
        tables = list(inspector.get_table_names())
        db_schema = None
    views: list[str] = []
    try:
        views = list(inspector.get_view_names(schema=db_schema))
    except Exception:
        views = []
    materialized: list[str] = []
    try:
        materialized = list(inspector.get_materialized_view_names(schema=db_schema))
    except Exception:
        materialized = []

    entries: list[tuple[str, str]] = (
        [(table, "table") for table in tables]
        + [(view, "view") for view in views]
        + [(view, "materialized_view") for view in materialized]
    )
    pack_tables: dict[str, dict] = {}
    for index, (table, kind) in enumerate(entries, start=1):
        if table.startswith("sqlite_"):
            continue
        print(f"# discover {name} {index}/{len(entries)} {table}", file=sys.stderr)
        pack_tables[table] = _table_info(inspector, table, kind, db_schema)
    return {
        "name": name,
        "dialect": dialect,
        "database": database,
        "schema": db_schema or "",
        "discovered_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "tables": pack_tables,
    }


def _table_info(inspector, table: str, kind: str, schema: str | None) -> dict:
    info: dict = {"kind": kind, "columns": [], "primary_key": [], "foreign_keys": [], "indexes": []}
    try:
        for column in inspector.get_columns(table, schema=schema):
            item = {
                "name": column["name"],
                "type": str(column.get("type", "")),
                "nullable": bool(column.get("nullable", True)),
            }
            comment = column.get("comment")
            if comment:
                item["comment"] = str(comment)
            info["columns"].append(item)
    except Exception as exc:
        info["error"] = f"columns: {exc}"
        return info
    if kind != "table":
        return info
    try:
        pk = inspector.get_pk_constraint(table, schema=schema) or {}
        info["primary_key"] = [col for col in (pk.get("constrained_columns") or []) if col]
    except Exception:
        pass
    try:
        for fk in inspector.get_foreign_keys(table, schema=schema) or []:
            info["foreign_keys"].append(
                {
                    "columns": [col for col in (fk.get("constrained_columns") or []) if col],
                    "referred_table": fk.get("referred_table") or "",
                    "referred_columns": [col for col in (fk.get("referred_columns") or []) if col],
                }
            )
    except Exception:
        pass
    try:
        for index in inspector.get_indexes(table, schema=schema) or []:
            info["indexes"].append(
                {
                    "name": index.get("name") or "",
                    "columns": [col for col in (index.get("column_names") or []) if col],
                    "unique": bool(index.get("unique")),
                }
            )
    except Exception:
        pass
    return info


def overview(pack: dict) -> str:
    tables = pack.get("tables") or {}
    lines = [
        f"# {pack['name']}",
        "",
        f"- dialect: `{pack.get('dialect', '')}`",
        f"- database: `{pack.get('database', '')}`",
        f"- schema: `{pack.get('schema', '')}`",
        f"- discovered_at: {pack.get('discovered_at', '')}",
        f"- tables: {len(tables)}",
        "",
        "Search and describe through `banana`. Do not load `schema.json`.",
        "",
        "## Tables",
    ]
    names = sorted(tables)
    for table in names[:300]:
        meta = tables[table]
        lines.append(f"- {table} ({meta.get('kind', 'table')}, {len(meta.get('columns') or [])} columns)")
    if len(names) > 300:
        lines.append(f"- … {len(names) - 300} more")
    relations = []
    for table, meta in tables.items():
        for fk in meta.get("foreign_keys") or []:
            cols = ",".join(fk.get("columns") or [])
            ref_cols = ",".join(fk.get("referred_columns") or [])
            relations.append(f"- {table}.{cols} -> {fk.get('referred_table')}.{ref_cols}")
    if relations:
        lines.extend(["", "## Relationships"])
        lines.extend(relations[:80])
        if len(relations) > 80:
            lines.append(f"- … {len(relations) - 80} more")
    lines.append("")
    return "\n".join(lines)


def write_pack(name: str, pack: dict) -> Path:
    folder = db_dir(name)
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / ".schema.json.tmp"
    temporary.write_text(json.dumps(pack, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(folder / "schema.json")
    (folder / "overview.md").write_text(overview(pack), encoding="utf-8")
    notes = folder / "notes.md"
    if not notes.exists():
        notes.write_text(
            f"# {name}\n\nBusiness rules and column meanings. `refresh` does not change this file.\n\n## Rules\n",
            encoding="utf-8",
        )
    return folder


def _live_names(inspector, schema: str | None) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}

    def take(names: list[str], kind: str) -> None:
        for name in names:
            if name.startswith("sqlite_"):
                continue
            found.setdefault(name.casefold(), (name, kind))

    try:
        take(list(inspector.get_table_names(schema=schema)), "table")
    except TypeError:
        take(list(inspector.get_table_names()), "table")
    try:
        take(list(inspector.get_view_names(schema=schema)), "view")
    except Exception:
        pass
    try:
        take(list(inspector.get_materialized_view_names(schema=schema)), "materialized_view")
    except Exception:
        pass
    return found


def refresh_named_tables(engine: Engine, pack: dict, names: list[str]) -> list[str]:
    """Reload only the named tables. Drop a name from the pack when it is gone."""
    inspector = inspect(engine)
    schema = pack.get("schema") or None
    if schema == "":
        schema = None
    live = _live_names(inspector, schema)
    changed: list[str] = []
    tables = pack.setdefault("tables", {})
    for requested in names:
        match = live.get(requested.casefold())
        stale = [key for key in tables if key.casefold() == requested.casefold()]
        if match is None:
            for key in stale:
                del tables[key]
                changed.append(key)
            continue
        actual, kind = match
        for key in stale:
            if key != actual:
                del tables[key]
        tables[actual] = _table_info(inspector, actual, kind, schema)
        tables[actual]["refreshed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        changed.append(actual)
    if changed:
        write_pack(pack["name"], pack)
    return changed


def load_pack(name: str) -> dict:
    path = db_dir(name) / "schema.json"
    if not path.exists():
        raise ToolError(f"{name} has no schema pack. Run: banana refresh {name}")
    return json.loads(path.read_text(encoding="utf-8"))
