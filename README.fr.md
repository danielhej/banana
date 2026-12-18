<div align="center">

<img src="docs/assets/banana.gif" alt="Une banane pixel" width="280">

# 🍌 Banana

**Épluche le schéma. Ensuite, croque.**

L'agent écrit `statis`. Banana répond `closest: status`,<br>
puis il rend les lignes. Il ne cuisine pas. La commande est `banana`.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-install-DE5FE9?style=flat-square&logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![read only](https://img.shields.io/badge/sql-read%20only-2ea44f?style=flat-square)](SKILL.md)
[![MIT license](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

<sub>[English](README.md) · [فارسی](README.fa.md) · [中文](README.zh.md) · [Español](README.es.md) · **Français**</sub>

<a href="#colle-ca"><img alt="Colle ça" src="https://img.shields.io/badge/Colle%20ça-4493F8?style=for-the-badge" height="40"></a>

</div>

## 🍌 SQL en lecture seule pour les agents de code

Banana est un outil SQL en lecture seule pour les agents de code. Il apprend le vrai schéma MySQL, MariaDB, Postgres ou SQLite, pour que Cursor, Claude et Codex arrêtent d'inventer les tables et les colonnes.

Ce n'est pas un IDE de base de données. C'est ce que tu donnes à l'agent avant qu'il écrive la requête.

`banana add` retient le schéma. `banana search` remonte les vraies tables et enfonce les logs, les sauvegardes et les copies `_new`. `banana check` refuse une colonne imaginaire avant qu'elle n'atteigne la base. `banana run` est en lecture seule. `INSERT` n'a pas de seconde chance.

```text
agent:      SELECT statis FROM order
banana:     unknown column `statis`. closest: status
agent:      d'accord, mais fallait-il le dire comme ça
```

## 📋 Colle ça

L'agent clone, installe, et lit le skill. Le dépôt est privé, donc cette machine a besoin de ta clé SSH GitHub.

```text
test -d "$HOME/Projects/banana" || git clone git@github.com:danielhej/banana.git "$HOME/Projects/banana"; sh "$HOME/Projects/banana/scripts/setup"; follow "$HOME/Projects/banana/SKILL.md" and use only the banana command for databases. Do not use mysql, psql, or a database driver.
```

Déjà dans le dépôt ? `sh scripts/setup` suffit. [uv](https://docs.astral.sh/uv/) installe le lockfile, met `banana` dans `~/bin`, et relie le dépôt aux dossiers de skills déjà présents.

Ensuite :

```bash
banana add shop --url 'sqlite:///./shop.sqlite'
banana search shop order
banana run shop -q "SELECT id, status FROM orders LIMIT 20"
```

Codex, Cursor, OpenCode, Cline, Windsurf et Junie lisent `AGENTS.md`. Claude et Gemini suivent les fichiers pointeurs. Copilot lit `.github/copilot-instructions.md`.

## 🙈 N'envoie pas ça

`databases/` reste sur ta machine. Connexions, schémas, notes et requêtes enregistrées sont dans le gitignore. Donne au compte de la base un droit de lecture seul. Banana qui vérifie le SQL, ce n'est pas la base qui refuse l'écriture.

La sortie reste en `tsv`, pour que vingt lignes ne reviennent pas déguisées en tableau markdown. `banana format` si tu veux vraiment le costume.

## Pourquoi un agent de code invente-t-il les noms de colonnes ?

Parce qu'il n'a pas vu le schéma. `banana add` le garde en local, puis `banana search` et `banana check` l'obligent à utiliser les vrais noms avant `banana run`.

## Est-ce que ça marche avec MySQL, Postgres et SQLite ?

Oui. MySQL, MariaDB, Postgres et SQLite sont inclus. Une autre base connue de SQLAlchemy marche une fois le driver installé. MongoDB n'est pas du SQL, donc non.

## Peut-il modifier ou supprimer des lignes ?

Non. `INSERT`, `UPDATE`, `DELETE` et le DDL sont refusés. Donne aussi au compte de la base un droit de lecture seule. La vérification de Banana ne remplace pas ce droit.

La liste des commandes est en persan : [GUIDE.md](GUIDE.md). Ce qu'on dit à l'agent : [SKILL.md](SKILL.md).

```bash
uv run python -m unittest tests.test_db_context
```

[MIT](LICENSE)
