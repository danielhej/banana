from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from db_context.config import Connection
from db_context.errors import ToolError

_READ_ONLY = {
    "mysql": "SET SESSION TRANSACTION READ ONLY",
    "mariadb": "SET SESSION TRANSACTION READ ONLY",
    "postgres": "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY",
    "postgresql": "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY",
    "sqlite": "PRAGMA query_only = ON",
}


def connect(conn: Connection) -> Engine:
    url = conn.sqlalchemy_url()
    args: dict = {}
    driver = url.drivername
    if driver.startswith("mysql"):
        args["connect_timeout"] = 15
        args["read_timeout"] = 120
    elif driver.startswith("postgres"):
        args["connect_timeout"] = 15
    try:
        return create_engine(url, pool_pre_ping=True, connect_args=args)
    except SQLAlchemyError as exc:
        raise ToolError(conn.safe(str(exc)), code=1) from exc


def run_select(engine: Engine, conn: Connection, sql: str, *, max_rows: int) -> tuple[list[dict], bool]:
    statement = _READ_ONLY.get(conn.dialect)
    try:
        with engine.connect() as db:
            if statement:
                try:
                    db.execute(text(statement))
                except SQLAlchemyError:
                    pass
            result = db.execute(text(sql))
            if result.returns_rows is False or result.cursor is None:
                return [], False
            keys = list(result.keys())
            fetched = result.fetchmany(max_rows + 1)
    except SQLAlchemyError as exc:
        raise ToolError(conn.safe(str(exc)), code=1) from exc
    truncated = len(fetched) > max_rows
    rows = []
    for raw in fetched[:max_rows]:
        mapping = raw._mapping if hasattr(raw, "_mapping") else dict(zip(keys, raw))
        rows.append({key: mapping[key] for key in keys})
    return rows, truncated


def sample_sql(engine: Engine, table: str, *, schema: str, limit: int) -> str:
    quote = engine.dialect.identifier_preparer.quote
    name = quote(table)
    if schema:
        name = quote(schema) + "." + name
    return f"SELECT * FROM {name} LIMIT {int(limit)}"
