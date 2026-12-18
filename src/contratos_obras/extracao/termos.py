"""Palavras que sugerem obra. Serve para contar e sortear, não para classificar."""

from __future__ import annotations

import re

TERMO_DE_OBRA = re.compile(
    r"\b(obras?(?! de arte)|reforma|paviment|constru[cç][aã]o|engenharia|drenagem|edifica"
    r"|revitaliza|requalifica)",
    re.IGNORECASE,
)
# "mão de obra" e o nome da Secretaria de Obras não dizem nada sobre o objeto
FALSO_TERMO = re.compile(r"m[ãa]o de obra|Secretaria[^.]*Obras[^.]*", re.IGNORECASE)


def tem_termo_de_obra(objeto: str | None) -> bool:
    return bool(objeto) and bool(TERMO_DE_OBRA.search(FALSO_TERMO.sub("", objeto)))
