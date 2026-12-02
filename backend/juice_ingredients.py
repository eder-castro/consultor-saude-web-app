"""Sucos e vitaminas "atomizados": cada bebida vem com a lista dos ingredientes.

Quando a extração traz um suco ou uma vitamina, o card mostra os ingredientes logo abaixo
da bebida para o usuário conferir, tirar ou acrescentar. A lista sai, nesta ordem:

1. dos ingredientes escritos no próprio nome ("Suco de couve, limão e gengibre");
2. dos ingredientes salvos em sucos/vitaminas dos últimos 7 dias. Os do suco mais recente
   com o mesmo nome (ou do mesmo tipo) vêm marcados; os demais da semana vêm desmarcados.

No banco, cada ingrediente é uma linha comum de alimentação com o nome da bebida entre
parênteses, por exemplo "Couve (Suco funcional)". É esse padrão que a busca da semana lê.
Linhas antigas no formato "Suco funcional (couve, limão)" também são aproveitadas.

Em fotos o Gemini não deduz o que há numa bebida misturada e devolve algo como
"Bebida batida (clara)". Essa bebida vem "a identificar": o card oferece os sucos e
vitaminas da semana como opções ("É qual?") e já aplica um palpite pela cor, que o usuário
troca com um toque. Clara, branca, bege ou creme sugere vitamina (feita com leite);
escura, marrom, verde, roxa etc. sugere suco.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable
from uuid import uuid4

MAX_INGREDIENTS = 15

_DRINK_WORD = re.compile(r"\b(sucos?|vitaminas?|smoothies?)\b", re.IGNORECASE)
# "Vitamina D", "vitamina B12", "complexo vitamínico" são suplementos, não bebidas.
_SUPPLEMENT = re.compile(r"\bvitaminas?\s+(?:[a-ek](?:\d{1,2})?|do\s+complexo)\b", re.IGNORECASE)
_INGREDIENT_ROW = re.compile(r"^(?P<ingredient>[^()]+?)\s*\((?P<drink>[^()]+)\)\s*$")
_SEPARATORS = re.compile(r"\s*(?:,|;|\+|/|\be\b|\bcom\b)\s*", re.IGNORECASE)
_NAME_INGREDIENTS = re.compile(
    r"^\s*(?:sucos?|vitaminas?|smoothies?)\b(?:\s+natural)?\s+de\s+(?P<list>[^()]+)",
    re.IGNORECASE,
)
_PAREN_LIST = re.compile(r"\((?P<list>[^()]+)\)")
_MIXED_DRINK = re.compile(
    r"^\s*(?:bebidas?\s+(?:batidas?|misturadas?|cremosas?|liquidificadas?)|shakes?)\b",
    re.IGNORECASE,
)
_LIGHT = re.compile(r"\b(?:clar[ao]s?|branc[ao]s?|bege|creme|esbranquiçad[ao]s?)\b", re.IGNORECASE)
_DARK = re.compile(
    r"\b(?:escur[ao]s?|marrom|marrons|verdes?|rox[ao]s?|vermelh[ao]s?|amarel[ao]s?|"
    r"laranjas?|alaranjad[ao]s?|rosas?|rosad[ao]s?|vinho)\b",
    re.IGNORECASE,
)
MAX_OPTIONS = 4


def _fold(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", plain).strip().casefold()


def drink_kind(name: str) -> str | None:
    """'suco' ou 'vitamina'; 'a_identificar' para "bebida batida" de foto; senão None."""
    if _MIXED_DRINK.match(name or ""):
        return "a_identificar"
    ingredient_row = _INGREDIENT_ROW.match(name or "")
    if ingredient_row and not _DRINK_WORD.search(ingredient_row.group("ingredient")):
        return None
    if _SUPPLEMENT.search(name or ""):
        return None
    match = _DRINK_WORD.search(name or "")
    if not match:
        return None
    return "suco" if match.group(1).lower().startswith("suco") else "vitamina"


def drink_name(name: str) -> str:
    """Nome da bebida sem a lista entre parênteses: "Suco funcional (couve)" → "Suco funcional"."""
    return re.sub(r"\s*\([^()]*\)\s*", " ", name).strip()


def _split(text: str) -> list[str]:
    parts = [part.strip(" .-") for part in _SEPARATORS.split(text)]
    return [part[:1].upper() + part[1:] for part in parts if part and len(part) <= 80]


def ingredients_in_name(name: str) -> list[str]:
    # Em "Bebida batida (cor marrom)" o parêntese descreve a cor, não os ingredientes.
    if _MIXED_DRINK.match(name or ""):
        return []
    found: list[str] = []
    match = _NAME_INGREDIENTS.match(name or "")
    if match:
        found.extend(_split(match.group("list")))
    paren = _PAREN_LIST.search(name or "")
    if paren:
        found.extend(_split(paren.group("list")))
    return _unique(found)


def _unique(names: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for name in names:
        key = _fold(name)
        if key and key not in seen:
            seen.add(key)
            result.append(name)
    return result


def history_entries(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ingredientes salvos, do mais recente ao mais antigo, com a bebida e a ocasião."""
    ordered = sorted(
        rows, key=lambda row: (str(row.get("data") or ""), str(row.get("horario") or "")),
        reverse=True,
    )
    entries = []
    for row in ordered:
        item = str(row.get("item") or "").strip()
        occasion = (row.get("data"), row.get("horario"))
        quantity = str(row.get("quantidade") or "").strip()
        ingredient_row = _INGREDIENT_ROW.match(item)
        if ingredient_row and drink_kind(ingredient_row.group("drink")) and not _DRINK_WORD.search(
            ingredient_row.group("ingredient")
        ):
            drink = ingredient_row.group("drink").strip()
            entries.append({
                "ingredient": ingredient_row.group("ingredient").strip(),
                "quantity": quantity,
                "drink": drink,
                "kind": drink_kind(drink),
                "occasion": occasion,
            })
            continue
        kind = drink_kind(item)
        if kind:
            for ingredient in ingredients_in_name(item):
                entries.append({
                    "ingredient": ingredient, "quantity": "", "drink": drink_name(item),
                    "kind": kind, "occasion": occasion,
                })
    return entries


def suggested_ingredients(name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lista [{item, quantidade_estimada, confirmado}] para a bebida `name`."""
    kind = drink_kind(name)
    if not kind:
        return []
    entries = history_entries(rows)
    latest_quantity: dict[str, str] = {}
    for entry in entries:
        if entry["quantity"]:
            latest_quantity.setdefault(_fold(entry["ingredient"]), entry["quantity"])

    named = ingredients_in_name(name)
    if named:
        return [
            {"item": ingredient, "quantidade_estimada": latest_quantity.get(_fold(ingredient), ""),
             "confirmado": True}
            for ingredient in named[:MAX_INGREDIENTS]
        ]

    same_name = [entry for entry in entries if _fold(entry["drink"]) == _fold(drink_name(name))]
    pool = same_name or [entry for entry in entries if entry["kind"] == kind]
    if not pool:
        return []
    last_occasion = pool[0]["occasion"]
    last_drink = _fold(pool[0]["drink"])
    in_last = {
        _fold(entry["ingredient"]) for entry in pool
        if entry["occasion"] == last_occasion and _fold(entry["drink"]) == last_drink
    }
    suggestions = []
    for ingredient in _unique(entry["ingredient"] for entry in pool)[:MAX_INGREDIENTS]:
        key = _fold(ingredient)
        suggestions.append({
            "item": ingredient,
            "quantidade_estimada": latest_quantity.get(key, ""),
            "confirmado": key in in_last,
        })
    return suggestions


def guessed_kind(name: str) -> str | None:
    """Palpite pela cor descrita na foto: clara → vitamina; escura/colorida → suco."""
    if _LIGHT.search(name or ""):
        return "vitamina"
    if _DARK.search(name or ""):
        return "suco"
    return None


def drink_options(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sucos/vitaminas da semana, do mais recente, com os ingredientes da última vez."""
    options: dict[str, dict[str, Any]] = {}
    for entry in history_entries(rows):
        if entry["kind"] not in {"suco", "vitamina"}:
            continue
        key = _fold(entry["drink"])
        option = options.get(key)
        if option is None:
            if len(options) >= MAX_OPTIONS:
                continue
            option = options[key] = {
                "nome": entry["drink"], "tipo": entry["kind"],
                "ocasiao": entry["occasion"], "ingredientes": [],
            }
        if entry["occasion"] != option["ocasiao"]:
            continue
        if _fold(entry["ingredient"]) in {_fold(i["item"]) for i in option["ingredientes"]}:
            continue
        if len(option["ingredientes"]) < MAX_INGREDIENTS:
            option["ingredientes"].append(
                {"item": entry["ingredient"], "quantidade_estimada": entry["quantity"]},
            )
    return [
        {"nome": o["nome"], "tipo": o["tipo"], "ingredientes": o["ingredientes"]}
        for o in options.values() if o["ingredientes"]
    ]


def has_drinks(payload: dict[str, Any]) -> bool:
    return any(
        group.get("evento_tipo") == "alimentacao"
        and any(drink_kind(str(item.get("item") or "")) and not item.get("ingrediente_de")
                for item in group.get("itens") or [])
        for group in payload.get("grupos") or []
    )


def expand_drinks(payload: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Põe os ingredientes logo abaixo de cada suco/vitamina do payload de revisão."""
    groups = []
    for group in payload.get("grupos") or []:
        items = group.get("itens") or []
        if group.get("evento_tipo") != "alimentacao":
            groups.append(group)
            continue
        linked = {item.get("ingrediente_de") for item in items if item.get("ingrediente_de")}
        expanded = []
        for item in items:
            expanded.append(item)
            name = str(item.get("item") or "")
            if item.get("ingrediente_de") or not drink_kind(name):
                continue
            drink_id = str(item.get("id") or uuid4())
            expanded[-1] = {**item, "id": drink_id, "bebida_preparada": True}
            if drink_id in linked:
                continue
            if drink_kind(name) == "a_identificar":
                options = drink_options(rows)
                guess = guessed_kind(name)
                chosen = next((o for o in options if o["tipo"] == guess), None) if guess else None
                expanded[-1] = {
                    **expanded[-1],
                    "descricao_foto": name,
                    "opcoes_bebida": options,
                    **({"item": chosen["nome"]} if chosen else {}),
                }
                for ingredient in (chosen or {}).get("ingredientes", []):
                    expanded.append({
                        "id": str(uuid4()), **ingredient, "confirmado": True,
                        "ingrediente_de": drink_id,
                    })
                continue
            for suggestion in suggested_ingredients(name, rows):
                expanded.append({"id": str(uuid4()), **suggestion, "ingrediente_de": drink_id})
        groups.append({**group, "itens": expanded})
    return {**payload, "grupos": groups}
