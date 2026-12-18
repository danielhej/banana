<div align="center">

<img src="docs/assets/banana.gif" alt="Un plátano pixelado" width="280">

# 🍌 Banana

**Pela el esquema. Luego da un mordisco.**

Tu agente escribe `statis`. Banana responde `closest: status`,<br>
y entonces entrega las filas. No cocina. El comando es `banana`.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-install-DE5FE9?style=flat-square&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![read only](https://img.shields.io/badge/sql-read%20only-2ea44f?style=flat-square)](SKILL.md)
[![MIT license](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

<sub>[English](README.md) · [فارسی](README.fa.md) · [中文](README.zh.md) · **Español** · [Français](README.fr.md)</sub>

<a href="#pega-esto"><img alt="Pega esto" src="https://img.shields.io/badge/Pega%20esto-4493F8?style=for-the-badge" height="40"></a>

</div>

## 🍌 SQL de solo lectura para agentes de código

Banana es una herramienta SQL de solo lectura para agentes de código. Aprende el esquema real de MySQL, MariaDB, Postgres o SQLite, así Cursor, Claude y Codex dejan de inventar tablas y columnas.

No es un IDE de bases de datos. Es lo que le das al agente antes de que escriba la consulta.

`banana add` se queda con el esquema. `banana search` sube las tablas de verdad y empuja hacia abajo logs, copias de respaldo y las `_new`. `banana check` rechaza una columna inventada antes de que llegue a la base. `banana run` solo lee. `INSERT` no tiene segunda oportunidad.

```text
agent:      SELECT statis FROM order
banana:     unknown column `statis`. closest: status
agent:      vale, pero hacía falta decirlo así
```

## 📋 Pega esto

El agente clona, instala y lee el skill. El repo es privado, así que esa máquina necesita tu clave SSH de GitHub.

```text
test -d "$HOME/Projects/banana" || git clone git@github.com:danielhej/banana.git "$HOME/Projects/banana"; sh "$HOME/Projects/banana/scripts/setup"; follow "$HOME/Projects/banana/SKILL.md" and use only the banana command for databases. Do not use mysql, psql, or a database driver.
```

¿Ya estás en el repo? Basta con `sh scripts/setup`. [uv](https://docs.astral.sh/uv/) instala el lockfile, pone `banana` en `~/bin` y enlaza el repo a las carpetas de skills que ya existan.

Luego:

```bash
banana add shop --url 'sqlite:///./shop.sqlite'
banana search shop order
banana run shop -q "SELECT id, status FROM orders LIMIT 20"
```

Codex, Cursor, OpenCode, Cline, Windsurf y Junie leen `AGENTS.md`. Claude y Gemini siguen los archivos que apuntan ahí. Copilot lee `.github/copilot-instructions.md`.

## 🙈 No lo subas

`databases/` se queda en tu máquina. Conexiones, esquemas, notas y consultas guardadas están en gitignore. Dale al usuario de la base solo permiso de lectura. Que Banana revise el SQL no es lo mismo que la base rechace la escritura.

La salida sigue en `tsv` para que veinte filas no vuelvan vestidas de tabla markdown. `banana format` si de verdad quieres el disfraz.

## ¿Por qué un agente de código inventa nombres de columnas?

Porque no vio el esquema. `banana add` lo guarda en local, y `banana search` y `banana check` lo obligan a usar tablas y columnas reales antes de `banana run`.

## ¿Funciona con MySQL, Postgres y SQLite?

Sí. MySQL, MariaDB, Postgres y SQLite vienen listos. Otra base que SQLAlchemy conozca sirve después de instalar el driver. MongoDB no es SQL, así que no.

## ¿Puede actualizar o borrar filas?

No. `INSERT`, `UPDATE`, `DELETE` y DDL se rechazan. Dale al usuario de la base solo lectura. La revisión de Banana no sustituye ese permiso.

La lista de comandos está en persa: [GUIDE.md](GUIDE.md). Lo que se le dice al agente: [SKILL.md](SKILL.md).

```bash
uv run python -m unittest tests.test_db_context
```

[MIT](LICENSE)
