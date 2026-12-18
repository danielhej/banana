from __future__ import annotations

import re

_UNDERSCORE_NOISE = re.compile(
    r"(?:^|_)(log|logs|backup|bak|orig|tmp|temp|old|copy|archive|hist)(?:$|_|\d)"
)
_CAMEL_NOISE = re.compile(r"[A-Za-z](?:Log|Logs|Backup|Orig|Tmp|Temp|Archive|Hist)$")


def is_noise(name: str) -> bool:
    folded = name.casefold()
    if name.startswith("_") or folded.endswith("_new") or "_new" in folded:
        return True
    if "backup" in folded or "_orig" in folded or "orig_" in folded:
        return True
    if _UNDERSCORE_NOISE.search(folded):
        return True
    return _CAMEL_NOISE.search(name) is not None


def tokens(name: str) -> list[str]:
    parts: list[str] = []
    for chunk in re.split(r"[^A-Za-z0-9]+", name):
        if not chunk:
            continue
        parts.extend(re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", chunk))
    return [part.casefold() for part in parts if part]


def match_score(name: str, term: str) -> int:
    """Prefer the head noun (last token) over a word that only prefixes the name."""
    folded_term = term.casefold()
    if not folded_term:
        return 0
    folded_name = name.casefold()
    parts = tokens(name)
    if folded_name == folded_term:
        return 100
    if folded_name.startswith(folded_term) and len(folded_name) - len(folded_term) <= 2:
        return 90
    if parts and parts[-1] == folded_term:
        return 85
    if folded_term in parts:
        return 70
    if folded_name.startswith(folded_term):
        return 40
    if folded_term in folded_name:
        return 25
    return 0


def _reference(meta: dict, column: str) -> str:
    for fk in meta.get("foreign_keys") or []:
        if column in (fk.get("columns") or []):
            referred = ",".join(fk.get("referred_columns") or [])
            return f"{fk.get('referred_table')}.{referred}"
    return ""


def rank_tables(pack: dict, terms: list[str], *, limit: int) -> list[dict]:
    folded_terms = [term.casefold() for term in terms if term.strip()]
    if not folded_terms:
        return []
    ranked = []
    for table, meta in (pack.get("tables") or {}).items():
        name_score = max(match_score(table, term) for term in folded_terms)
        matched = []
        for column in meta.get("columns") or []:
            score = max(match_score(column["name"], term) for term in folded_terms)
            if score:
                matched.append((score, column))
        if name_score == 0 and not matched:
            continue
        matched.sort(key=lambda item: (-item[0], item[1]["name"].casefold()))
        score = name_score * 3 + sum(item[0] for item in matched[:5])
        if is_noise(table):
            score = max(1, int(score * 0.15)) if score else 0
        shown = []
        for column_score, column in matched[:8]:
            shown.append(
                {
                    "name": column["name"],
                    "type": column.get("type", ""),
                    "references": _reference(meta, column["name"]),
                    "score": column_score,
                }
            )
        if not shown and name_score:
            for column_name in (meta.get("primary_key") or [])[:4]:
                column = next(
                    (item for item in meta.get("columns") or [] if item["name"] == column_name),
                    {"name": column_name, "type": ""},
                )
                shown.append(
                    {
                        "name": column["name"],
                        "type": column.get("type", ""),
                        "references": _reference(meta, column["name"]),
                        "score": 0,
                        "because": "pk",
                    }
                )
        ranked.append(
            {
                "table": table,
                "kind": meta.get("kind", "table"),
                "column_count": len(meta.get("columns") or []),
                "primary_key": list(meta.get("primary_key") or []),
                "score": score,
                "columns": shown,
            }
        )
    ranked.sort(key=lambda item: (-item["score"], len(item["table"]), item["table"].casefold()))
    return ranked[:limit]


def format_search(results: list[dict]) -> str:
    if not results:
        return "no matches"
    lines = []
    for item in results:
        primary_key = ",".join(item["primary_key"]) or "-"
        lines.append(
            f"{item['table']}\t{item['kind']}\t{item['column_count']} columns\tpk={primary_key}"
        )
        for column in item["columns"]:
            reference = f"\t-> {column['references']}" if column.get("references") else ""
            marker = "\tpk" if column.get("because") == "pk" else ""
            lines.append(f"\t{column['name']}\t{column.get('type', '')}{reference}{marker}")
    return "\n".join(lines)
