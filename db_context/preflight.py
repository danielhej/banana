from __future__ import annotations

import difflib
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from db_context.config import sqlglot_dialect
from db_context.errors import ToolError

_ALLOWED_ROOTS = {"Select", "Union", "Except", "Intersect", "Describe", "Show"}
_FORBIDDEN = {
    "Insert",
    "Update",
    "Delete",
    "Drop",
    "Alter",
    "Create",
    "Merge",
    "Grant",
    "Revoke",
    "Command",
    "TruncateTable",
    "Set",
    "Transaction",
    "Commit",
    "Rollback",
    "Kill",
    "Copy",
    "Lock",
}


@dataclass
class CheckedSQL:
    tables: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)


def _node_name(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return getattr(value, "name", "") or ""


def _fold(value: str) -> str:
    return value.casefold()


class _Catalog:
    def __init__(self, pack: dict):
        self.tables: dict[str, dict] = {}
        self.canonical: dict[str, str] = {}
        for name, meta in (pack.get("tables") or {}).items():
            self.tables[name] = meta
            self.canonical[_fold(name)] = name

    def table(self, name: str) -> str | None:
        return self.canonical.get(_fold(name))

    def columns(self, table: str) -> dict[str, str]:
        meta = self.tables.get(table) or {}
        found = {}
        for column in meta.get("columns") or []:
            found[_fold(column["name"])] = column["name"]
        return found

    def suggest_tables(self, name: str) -> list[str]:
        return difflib.get_close_matches(name, list(self.tables), n=6, cutoff=0.4)

    def suggest_columns(self, name: str, tables: list[str]) -> list[str]:
        pool = []
        for table in tables:
            pool.extend(self.columns(table).values())
        if not pool:
            for meta in self.tables.values():
                pool.extend(column["name"] for column in meta.get("columns") or [])
        return difflib.get_close_matches(name, pool, n=8, cutoff=0.4)


def referenced_tables(sql: str, dialect: str) -> list[str]:
    text = (sql or "").strip()
    if not text:
        return []
    try:
        trees = [tree for tree in sqlglot.parse(text, read=sqlglot_dialect(dialect)) if tree is not None]
    except SqlglotError:
        return []
    if len(trees) != 1:
        return []
    tree = trees[0]
    cte_names = {_fold(_node_name(cte.args.get("alias")) or _node_name(cte)) for cte in tree.find_all(exp.CTE)}
    cte_names.discard("")
    found: list[str] = []
    seen: set[str] = set()
    if isinstance(tree, exp.Show):
        target_name = _node_name(tree.args.get("target"))
        if target_name:
            found.append(target_name)
            seen.add(_fold(target_name))
    for table in tree.find_all(exp.Table):
        name = table.name
        if not name or _fold(name) in cte_names or _fold(name) in seen:
            continue
        seen.add(_fold(name))
        found.append(name)
    return found


def parse_one(sql: str, dialect: str):
    text = (sql or "").strip()
    if not text:
        raise ToolError("empty SQL")
    reader = sqlglot_dialect(dialect)
    try:
        trees = [tree for tree in sqlglot.parse(text, read=reader) if tree is not None]
    except SqlglotError as exc:
        raise ToolError(f"SQL parse failed ({dialect}): {exc}") from exc
    if len(trees) != 1:
        raise ToolError("exactly one SQL statement is allowed")
    tree = trees[0]
    root = type(tree).__name__
    if root not in _ALLOWED_ROOTS:
        raise ToolError(f"`{root}` is not allowed. This tool runs read-only SELECT, SHOW, DESCRIBE, and EXPLAIN.")
    for node in tree.walk():
        kind = type(node).__name__
        if kind in _FORBIDDEN:
            raise ToolError(f"`{kind}` is not allowed. This tool is read-only.")
        if getattr(node, "args", None) and node.args.get("locks"):
            raise ToolError("FOR UPDATE / locks are not allowed")
    return tree


def syntax_summary(sql: str, dialect: str) -> str:
    tree = parse_one(sql, dialect)
    tables = referenced_tables(sql, dialect)
    shown = ",".join(tables) if tables else "-"
    return f"# syntax ok dialect={dialect} statement={type(tree).__name__} tables={shown}"


def check_sql(sql: str, *, dialect: str, pack: dict) -> CheckedSQL:
    tree = parse_one(sql, dialect)

    catalog = _Catalog(pack)
    problems: list[str] = []
    cte_names = {_fold(_node_name(cte.args.get("alias")) or _node_name(cte)) for cte in tree.find_all(exp.CTE)}
    cte_names.discard("")
    virtual = set(cte_names)
    for subquery in tree.find_all(exp.Subquery):
        alias = _fold(_node_name(subquery.args.get("alias")))
        if alias:
            virtual.add(alias)
    alias_names = {_fold(_node_name(alias.args.get("alias"))) for alias in tree.find_all(exp.Alias)}
    alias_names.discard("")

    physical: list[str] = []
    alias_to_table: dict[str, str] = {}
    seen_tables: set[str] = set()

    if isinstance(tree, exp.Show):
        target = tree.args.get("target")
        target_name = _node_name(target)
        if target_name:
            canonical = catalog.table(target_name)
            if not canonical:
                problems.append(_missing_table(target_name, catalog))
            elif canonical not in seen_tables:
                physical.append(canonical)
                seen_tables.add(canonical)

    for table in tree.find_all(exp.Table):
        name = table.name
        if not name or _fold(name) in cte_names:
            continue
        canonical = catalog.table(name)
        if not canonical:
            problems.append(_missing_table(name, catalog))
            continue
        if canonical not in seen_tables:
            physical.append(canonical)
            seen_tables.add(canonical)
        qualifier = _fold(_node_name(table.args.get("alias")) or name)
        alias_to_table[qualifier] = canonical

    columns: list[str] = []
    seen_columns: set[str] = set()
    for column in tree.find_all(exp.Column):
        col_name = column.name
        if not col_name:
            continue
        qualifier = _fold(column.table) if column.table else ""
        if qualifier and qualifier in virtual and qualifier not in alias_to_table:
            continue
        if qualifier and qualifier in alias_to_table:
            table = alias_to_table[qualifier]
            known = catalog.columns(table)
            actual = known.get(_fold(col_name))
            if not actual:
                problems.append(_missing_column(col_name, [table], catalog))
            elif actual not in seen_columns:
                columns.append(actual)
                seen_columns.add(actual)
            continue
        if _fold(col_name) in alias_names:
            continue
        owners = []
        for table in physical:
            actual = catalog.columns(table).get(_fold(col_name))
            if actual:
                owners.append(actual)
        if not owners:
            problems.append(_missing_column(col_name, physical, catalog))
        elif owners[0] not in seen_columns:
            columns.append(owners[0])
            seen_columns.add(owners[0])

    if problems:
        unique = list(dict.fromkeys(problems))
        raise ToolError("SQL was not executed.\n" + "\n".join(f"- {item}" for item in unique[:12]))
    return CheckedSQL(tables=physical, columns=columns)


def _missing_table(name: str, catalog: _Catalog) -> str:
    suggestions = catalog.suggest_tables(name)
    hint = f" closest: {', '.join(suggestions)}." if suggestions else ""
    return f"unknown table `{name}`.{hint} Use `banana search`."


def _missing_column(name: str, tables: list[str], catalog: _Catalog) -> str:
    suggestions = catalog.suggest_columns(name, tables)
    where = ", ".join(tables) if tables else "the selected tables"
    hint = f" closest: {', '.join(suggestions)}." if suggestions else ""
    return f"unknown column `{name}` on {where}.{hint}"
