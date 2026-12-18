<div align="center">

<img src="docs/assets/banana.gif" alt="像素香蕉" width="280">

# 🍌 Banana

**先剥开表结构，再咬一口数据。**

你的 agent 写了 `statis`。Banana 回答 `closest: status`，<br>
然后把行交出来。它不下厨。命令是 `banana`。

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-install-DE5FE9?style=flat-square&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![read only](https://img.shields.io/badge/sql-read%20only-2ea44f?style=flat-square)](SKILL.md)
[![MIT license](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

<sub>[English](README.md) · [فارسی](README.fa.md) · **中文** · [Español](README.es.md) · [Français](README.fr.md)</sub>

<a href="#贴给它"><img alt="贴给它" src="https://img.shields.io/badge/贴给它-4493F8?style=for-the-badge" height="40"></a>

</div>

## 🍌 给编程 agent 的只读 SQL

Banana 是给编程 agent 用的只读 SQL 工具。它先记住真实的 MySQL、MariaDB、Postgres 或 SQLite 表结构，Cursor、Claude、Codex 这些 agent 就不会再编造表名和列名。

它不是数据库 IDE。写查询之前，把它交给 agent。

`banana add` 记住表结构。`banana search` 把真表排到前面，日志、备份和 `_new` 副本往后靠。`banana check` 在虚构列碰到数据库之前就拒绝它。`banana run` 只读。`INSERT` 没有第二次机会。

```text
agent:      SELECT statis FROM order
banana:     unknown column `statis`. closest: status
agent:      行，但有必要这么说吗
```

## 📋 贴给它

agent 会自己克隆、安装，并读 skill。仓库目前是私有的，那台机器需要你的 GitHub SSH 密钥。

```text
test -d "$HOME/Projects/banana" || git clone git@github.com:danielhej/banana.git "$HOME/Projects/banana"; sh "$HOME/Projects/banana/scripts/setup"; follow "$HOME/Projects/banana/SKILL.md" and use only the banana command for databases. Do not use mysql, psql, or a database driver.
```

已经在仓库里？跑 `sh scripts/setup` 就行。[uv](https://docs.astral.sh/uv/) 会安装锁定的依赖，把 `banana` 放到 `~/bin`，并链到这台机器上已有的 skill 目录。

然后：

```bash
banana add shop --url 'sqlite:///./shop.sqlite'
banana search shop order
banana run shop -q "SELECT id, status FROM orders LIMIT 20"
```

Codex、Cursor、OpenCode、Cline、Windsurf、Junie 读 `AGENTS.md`。Claude 和 Gemini 跟着指针文件走。Copilot 读 `.github/copilot-instructions.md`。

## 🙈 别提交

`databases/` 留在你自己的机器上。连接、表结构、笔记和保存的查询都在 gitignore 里。给数据库账号只读权限。Banana 检查 SQL，不等于数据库自己拒绝写入。

输出默认是 `tsv`，免得二十行数据打扮成一张 markdown 表回来。真想换衣服，用 `banana format`。

## 为什么 coding agent 会编造列名？

因为它没见过表结构。`banana add` 把 schema 存在本地，`banana search` 和 `banana check` 会在 `banana run` 之前逼它用真实的表名和列名。

## 支持 MySQL、Postgres 和 SQLite 吗？

支持。MySQL、MariaDB、Postgres、SQLite 都是内置的。别的 SQLAlchemy 数据库装上驱动也能连。MongoDB 不是 SQL，所以不行。

## 能更新或删除行吗？

不能。`INSERT`、`UPDATE`、`DELETE` 和 DDL 都会被拒绝。数据库账号也只给读权限。Banana 的检查代替不了这个权限。

命令说明是波斯语：[GUIDE.md](GUIDE.md)。交给 agent 的说明：[SKILL.md](SKILL.md)。

```bash
uv run python -m unittest tests.test_db_context
```

[MIT](LICENSE)
