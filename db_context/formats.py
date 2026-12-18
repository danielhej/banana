"""Result formats. The saved default is `output.format` in the project root."""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from db_context.config import ROOT
from db_context.errors import ToolError
from db_context.render import as_json, as_text

FORMATS = (
    "tsv",
    "csv",
    "pipe",
    "semicolon",
    "json",
    "markdown",
    "pretty",
    "one-row",
    "html",
    "xml",
    "sql-insert",
    "sql-insert-multirow",
    "sql-update",
    "where",
)

_ALIASES = {
    "text": "tsv",
    "default": "tsv",
    "tab": "tsv",
    "md": "markdown",
    "psv": "pipe",
    "ssv": "semicolon",
    "insert": "sql-insert",
    "insert-multirow": "sql-insert-multirow",
    "update": "sql-update",
    "onerow": "one-row",
    "one_row": "one-row",
}


def format_file() -> Path:
    override = os.environ.get("DB_CONTEXT_FORMAT_FILE")
    if override:
        return Path(override)
    return ROOT / "output.format"


def canonical_format(name: str | None) -> str:
    text = (name or "").strip().casefold()
    if not text:
        return current_format()
    text = _ALIASES.get(text, text)
    if text not in FORMATS:
        known = ", ".join(FORMATS)
        raise ToolError(f"unknown format `{name}`. formats: {known}")
    return text


def current_format() -> str:
    path = format_file()
    if not path.exists():
        return "tsv"
    saved = path.read_text(encoding="utf-8").strip().splitlines()
    if not saved or not saved[0].strip():
        return "tsv"
    return canonical_format(saved[0])


def save_format(name: str) -> str:
    chosen = canonical_format(name)
    path = format_file()
    path.write_text(chosen + "\n", encoding="utf-8")
    return chosen


def resolve_format(explicit: str | None, json_flag: bool) -> str:
    if explicit:
        return canonical_format(explicit)
    if json_flag:
        return "json"
    return current_format()


def render_rows(rows: list[dict], meta: dict, fmt: str, *, table: str = "", primary_key: list[str] | None = None) -> str:
    chosen = canonical_format(fmt)
    columns = list(rows[0].keys()) if rows else list(meta.get("columns") or [])
    if chosen == "tsv":
        return as_text(rows, meta)
    if chosen == "json":
        return as_json(rows, meta)
    if chosen == "csv":
        return _delimited(columns, rows, ",")
    if chosen == "pipe":
        return _delimited(columns, rows, "|")
    if chosen == "semicolon":
        return _delimited(columns, rows, ";")
    if chosen == "markdown":
        return _markdown(columns, rows)
    if chosen == "pretty":
        return _pretty(columns, rows)
    if chosen == "one-row":
        return _one_row(columns, rows)
    if chosen == "html":
        return _html(columns, rows)
    if chosen == "xml":
        return _xml(columns, rows)
    target = table or (meta.get("tables") or ["result"])[0]
    if chosen == "sql-insert":
        return _inserts(target, columns, rows, meta.get("dialect") or "", multi=False)
    if chosen == "sql-insert-multirow":
        return _inserts(target, columns, rows, meta.get("dialect") or "", multi=True)
    keys = [key for key in (primary_key or []) if key in columns]
    if chosen == "where":
        _need_key(keys, target)
        return "\n".join(_where(keys, row, meta.get("dialect") or "") for row in rows)
    if chosen == "sql-update":
        _need_key(keys, target)
        return _updates(target, columns, rows, keys, meta.get("dialect") or "")
    raise ToolError(f"unknown format `{fmt}`")


def _need_key(keys: list[str], table: str) -> None:
    if keys:
        return
    raise ToolError(
        f"`{table}` has no primary key in the result. "
        "where and sql-update need the key columns in the SELECT."
    )


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date, Decimal)):
        return str(value)
    return str(value)


def _delimited(columns: list[str], rows: list[dict], delimiter: str) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow(["" if row.get(column) is None else _text(row.get(column)) for column in columns])
    return buffer.getvalue().rstrip("\n")


def _markdown(columns: list[str], rows: list[dict]) -> str:
    if not columns:
        return "(0 rows)"

    def cell(value) -> str:
        return _text(value).replace("|", "\\|").replace("\n", " ")

    header = "| " + " | ".join(cell(column) for column in columns) + " |"
    rule = "| " + " | ".join("---" for _ in columns) + " |"
    body = ["| " + " | ".join(cell(row.get(column)) for column in columns) + " |" for row in rows]
    return "\n".join([header, rule, *body])


def _pretty(columns: list[str], rows: list[dict]) -> str:
    if not columns:
        return "(0 rows)"
    shown = [[_text(row.get(column)).replace("\n", " ")[:40] for column in columns] for row in rows]
    widths = [len(column) for column in columns]
    for line in shown:
        for index, value in enumerate(line):
            widths[index] = max(widths[index], len(value))
    def paint(values: list[str]) -> str:
        return "  ".join(value.ljust(widths[index]) for index, value in enumerate(values))
    return "\n".join([paint(columns), paint(["-" * width for width in widths]), *[paint(line) for line in shown]])


def _one_row(columns: list[str], rows: list[dict]) -> str:
    if not rows:
        return "(0 rows)"
    blocks = []
    for index, row in enumerate(rows, start=1):
        lines = [f"-- {index}"]
        lines.extend(f"{column}: {_text(row.get(column))}" for column in columns)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _html(columns: list[str], rows: list[dict]) -> str:
    def esc(value) -> str:
        return (
            _text(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
    head = "".join(f"<th>{esc(column)}</th>" for column in columns)
    body = []
    for row in rows:
        cells = "".join(f"<td>{esc(row.get(column))}</td>" for column in columns)
        body.append(f"<tr>{cells}</tr>")
    return "<table>\n<thead><tr>" + head + "</tr></thead>\n<tbody>\n" + "\n".join(body) + "\n</tbody>\n</table>"


def _xml(columns: list[str], rows: list[dict]) -> str:
    def esc(value) -> str:
        return (
            _text(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
    lines = ["<rows>"]
    for row in rows:
        lines.append("  <row>")
        for column in columns:
            lines.append(f"    <{_xml_name(column)}>{esc(row.get(column))}</{_xml_name(column)}>")
        lines.append("  </row>")
    lines.append("</rows>")
    return "\n".join(lines)


def _xml_name(name: str) -> str:
    cleaned = "".join(char if char.isalnum() or char in "._-" else "_" for char in name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = "c_" + cleaned
    return cleaned


def _quote_ident(name: str, dialect: str) -> str:
    if dialect in {"mysql", "mariadb"}:
        return "`" + name.replace("`", "``") + "`"
    return '"' + name.replace('"', '""') + '"'


def _literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        return "X'" + value.hex() + "'"
    text = str(value).replace("\\", "\\\\").replace("'", "''")
    return "'" + text + "'"


def _inserts(table: str, columns: list[str], rows: list[dict], dialect: str, *, multi: bool) -> str:
    if not rows:
        return ""
    quoted_table = _quote_ident(table, dialect)
    quoted_columns = ", ".join(_quote_ident(column, dialect) for column in columns)
    values = [
        "(" + ", ".join(_literal(row.get(column)) for column in columns) + ")"
        for row in rows
    ]
    if multi:
        return f"INSERT INTO {quoted_table} ({quoted_columns}) VALUES\n" + ",\n".join(values) + ";"
    return "\n".join(
        f"INSERT INTO {quoted_table} ({quoted_columns}) VALUES {value};" for value in values
    )


def _where(keys: list[str], row: dict, dialect: str) -> str:
    parts = [
        f"{_quote_ident(key, dialect)} IS NULL" if row.get(key) is None else f"{_quote_ident(key, dialect)} = {_literal(row.get(key))}"
        for key in keys
    ]
    return "WHERE " + " AND ".join(parts)


def _updates(table: str, columns: list[str], rows: list[dict], keys: list[str], dialect: str) -> str:
    quoted_table = _quote_ident(table, dialect)
    setters = [column for column in columns if column not in keys]
    if not setters:
        raise ToolError("sql-update needs at least one column besides the primary key")
    lines = []
    for row in rows:
        assign = ", ".join(f"{_quote_ident(column, dialect)} = {_literal(row.get(column))}" for column in setters)
        lines.append(f"UPDATE {quoted_table} SET {assign} {_where(keys, row, dialect)};")
    return "\n".join(lines)
