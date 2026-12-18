from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date, Decimal)):
        return str(value)
    text = str(value)
    return text.replace("\t", " ").replace("\n", "\\n")


def meta_line(meta: dict) -> str:
    parts = []
    for key, value in meta.items():
        if isinstance(value, (list, tuple)):
            shown = ",".join(str(item) for item in value[:20])
            if len(value) > 20:
                shown += f",+{len(value) - 20}"
            value = shown
        parts.append(f"{key}={value}")
    return "# " + " ".join(parts)


def as_text(rows: list[dict], meta: dict) -> str:
    lines = [meta_line(meta)]
    if not rows:
        lines.append("(0 rows)")
        return "\n".join(lines)
    columns = list(rows[0].keys())
    lines.append("\t".join(columns))
    for row in rows:
        lines.append("\t".join(_cell(row.get(column)) for column in columns))
    return "\n".join(lines)


def as_json(rows: list[dict], meta: dict) -> str:
    payload = {"meta": meta, "rows": rows}
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def describe_text(table: str, meta: dict, note_lines: list[str]) -> str:
    lines = [f"# table={table} kind={meta.get('kind', 'table')}"]
    pk = meta.get("primary_key") or []
    if pk:
        lines.append("pk: " + ", ".join(pk))
    if meta.get("error"):
        lines.append("error: " + meta["error"])
    lines.append("columns:")
    for column in meta.get("columns") or []:
        nullability = "null" if column.get("nullable", True) else "not null"
        comment = f" — {column['comment']}" if column.get("comment") else ""
        lines.append(f"  {column['name']}\t{column.get('type', '')}\t{nullability}{comment}")
    foreign_keys = meta.get("foreign_keys") or []
    if foreign_keys:
        lines.append("foreign_keys:")
        for fk in foreign_keys:
            cols = ",".join(fk.get("columns") or [])
            ref_cols = ",".join(fk.get("referred_columns") or [])
            lines.append(f"  {cols} -> {fk.get('referred_table')}.{ref_cols}")
    indexes = meta.get("indexes") or []
    if indexes:
        lines.append("indexes:")
        for index in indexes:
            unique = " unique" if index.get("unique") else ""
            lines.append(f"  {index.get('name') or '(unnamed)'} ({', '.join(index.get('columns') or [])}){unique}")
    if note_lines:
        lines.append("notes:")
        lines.extend(f"  {line}" for line in note_lines)
    return "\n".join(lines)


def search_text(hits: list[str]) -> str:
    if not hits:
        return "no matches"
    return "\n".join(hits)
