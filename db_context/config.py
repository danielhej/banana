from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.engine import URL, make_url

from db_context.errors import ToolError

ROOT = Path(__file__).resolve().parents[1]


def data_root() -> Path:
    override = os.environ.get("DB_CONTEXT_DATA")
    if override:
        return Path(override)
    return ROOT / "databases"
NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,62}$")
SLUG_RE = re.compile(r"^[a-z][a-z0-9_-]{0,40}$")

DRIVERS = {
    "mysql": "mysql+pymysql",
    "mariadb": "mysql+pymysql",
    "postgres": "postgresql+psycopg",
    "postgresql": "postgresql+psycopg",
    "sqlite": "sqlite",
}

SQLGLOT = {
    "mysql": "mysql",
    "mariadb": "mysql",
    "postgres": "postgres",
    "postgresql": "postgres",
    "sqlite": "sqlite",
    "clickhouse": "clickhouse",
    "mssql": "tsql",
    "oracle": "oracle",
    "duckdb": "duckdb",
    "redshift": "redshift",
    "snowflake": "snowflake",
    "bigquery": "bigquery",
    "trino": "trino",
    "presto": "presto",
}


def check_name(name: str) -> str:
    if not NAME_RE.match(name or ""):
        raise ToolError(
            "database name must be lowercase and start with a letter "
            "(letters, digits, underscore, hyphen; max 63)"
        )
    return name


def check_slug(slug: str) -> str:
    if not SLUG_RE.match(slug or ""):
        raise ToolError("query name must be lowercase letters, digits, underscore, or hyphen")
    return slug


def db_dir(name: str) -> Path:
    return data_root() / check_name(name)


def parse_env(path: Path) -> dict[str, str]:
    if not path.exists():
        raise ToolError(f"missing env file: {path}")
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def write_env(path: Path, mapping: dict[str, str]) -> None:
    for key, value in mapping.items():
        if "\n" in value or "\r" in value:
            raise ToolError(f"{key} cannot contain a newline")
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(f"{key}={value}" for key, value in mapping.items()) + "\n"
    path.write_text(body, encoding="utf-8")
    path.chmod(0o600)


def dialect_from_url(url: URL) -> str:
    driver = url.drivername.split("+", 1)[0]
    if driver in {"postgresql", "postgres"}:
        return "postgres"
    if driver in {"mysql", "mariadb"}:
        return "mysql" if driver == "mysql" else "mariadb"
    if driver == "sqlite":
        return "sqlite"
    return driver


def sqlglot_dialect(dialect: str) -> str | None:
    return SQLGLOT.get(dialect)


def _pick(env: dict[str, str], *keys: str) -> str:
    for key in keys:
        if env.get(key):
            return env[key]
    return ""


def values_from_prefix(env: dict[str, str], prefix: str) -> dict[str, str]:
    prefix = prefix.rstrip("_")

    def grab(*suffixes: str) -> tuple[str, str]:
        for suffix in suffixes:
            key = f"{prefix}_{suffix}"
            if env.get(key):
                return key, env[key]
        return "", ""

    host_key, host = grab("HOST")
    port_key, port = grab("PORT")
    user_key, user = grab("USER", "USERNAME")
    password_key, password = grab("PASSWORD", "PASS")
    database_key, database = grab("DATABASE", "NAME", "DB")
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "database": database,
        "HOST_KEY": host_key,
        "PORT_KEY": port_key,
        "USER_KEY": user_key,
        "PASSWORD_KEY": password_key,
        "DATABASE_KEY": database_key,
    }


@dataclass
class Connection:
    name: str
    dialect: str
    url: str = ""
    host: str = ""
    port: str = ""
    user: str = ""
    password: str = ""
    database: str = ""
    schema: str = ""

    def sqlalchemy_url(self) -> URL:
        if self.url:
            return make_url(self.url)
        driver = DRIVERS.get(self.dialect)
        if not driver:
            raise ToolError(
                f"dialect `{self.dialect}` has no built-in driver. "
                "Pass --url with a SQLAlchemy URL after installing that driver "
                "into the skill venv."
            )
        if self.dialect == "sqlite":
            database = self.database or ":memory:"
            if database != ":memory:":
                path = Path(database)
                if not path.is_absolute():
                    path = (db_dir(self.name) / path).resolve()
                database = str(path)
            return URL.create("sqlite", database=database)
        if not self.host or not self.database:
            raise ToolError(f"{self.name}: connection needs host and database, or a URL")
        return URL.create(
            driver,
            username=self.user or None,
            password=self.password or None,
            host=self.host,
            port=int(self.port) if self.port else None,
            database=self.database,
        )

    def secrets(self) -> list[str]:
        found = []
        if self.password:
            found.append(self.password)
        if self.url:
            password = make_url(self.url).password
            if password:
                found.append(password)
        return [item for item in found if len(item) > 2]

    def safe(self, text: str) -> str:
        for secret in self.secrets():
            text = text.replace(secret, "***")
        return text

    def where(self) -> str:
        if self.dialect == "sqlite":
            return self.database or "sqlite"
        return f"{self.host}:{self.port or '-'}/{self.database}"


def load_connection(name: str) -> Connection:
    folder = db_dir(name)
    path = folder / "connection.env"
    if not path.exists():
        known = sorted(p.name for p in DB_ROOT.iterdir() if (p / "connection.env").exists()) if DB_ROOT.exists() else []
        hint = ", ".join(known) if known else "(none yet)"
        raise ToolError(
            f"unknown database `{name}`. known: {hint}. "
            f"Add it with: scripts/db add {name} --url ... "
            "or --dialect ... --env-file ..."
        )
    env = parse_env(path)
    if env.get("ENV_FILE"):
        external = parse_env(Path(env["ENV_FILE"]).expanduser())
        resolved = dict(env)
        for field, key_name in (
            ("URL", "URL_KEY"),
            ("HOST", "HOST_KEY"),
            ("PORT", "PORT_KEY"),
            ("USER", "USER_KEY"),
            ("PASSWORD", "PASSWORD_KEY"),
            ("DATABASE", "DATABASE_KEY"),
            ("SCHEMA", "SCHEMA_KEY"),
        ):
            pointer = env.get(key_name)
            if pointer:
                resolved[field] = external.get(pointer, "")
        env = resolved
    if env.get("PASSWORD_ENV") and not env.get("PASSWORD"):
        env["PASSWORD"] = os.environ.get(env["PASSWORD_ENV"], "")
    url = env.get("URL", "")
    dialect = (env.get("DIALECT") or "").lower()
    if url and not dialect:
        dialect = dialect_from_url(make_url(url))
    if not dialect:
        raise ToolError(f"{name}: connection.env needs DIALECT or URL")
    return Connection(
        name=name,
        dialect=dialect,
        url=url,
        host=env.get("HOST", ""),
        port=env.get("PORT", ""),
        user=env.get("USER", ""),
        password=env.get("PASSWORD", ""),
        database=env.get("DATABASE", ""),
        schema=env.get("SCHEMA", ""),
    )


def known_databases() -> list[str]:
    root = data_root()
    if not root.exists():
        return []
    names = []
    for path in sorted(root.iterdir()):
        if path.is_dir() and (path / "connection.env").exists():
            names.append(path.name)
    return names
