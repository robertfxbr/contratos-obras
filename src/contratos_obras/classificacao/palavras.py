"""Classifica pela primeira regra que casar, na ordem das perguntas do guia de rotulagem."""

from __future__ import annotations

import hashlib
import re

REGRAS = [
    # o que o guia exclui pelo nome, mesmo quando o contrato fala em engenharia
    (
        "nao_obra",
        r"loca[çc][ãa]o d|comodato|aquisi[çc][ãa]o d|elevador|plataformas? (?:de )?eleva"
        r"|ar[ -]condicionado|climatiza|sem[áa]f[óo]r|[áa]rvores|arboriza|jardinagem|ro[çc]ada"
        r"|limpeza|coleta|seguran[çc]a (?:e medicina )?do trabalho|seguro|m[óo]veis",
    ),
    (
        "projeto_engenharia",
        r"elabora[çc][ãa]o d\w+ (?:\w+ ){0,3}(?:projetos?|estudos?)|laudo|sondage|vistoria"
        r"|(?:consultoria|assessor\w+).*(?:engenharia|arquitetura|projeto|obras)"
        r"|(?:engenharia|arquitetura).*(?:consultoria|assessor)",
    ),
    (
        "infraestrutura_viaria",
        r"paviment|asf[áa]lt|betumin|CBUQ|vi[áa]ri[ao]|cal[çc]ada|viaduto|trincheira|passarela"
        r"|\bpontes?\b|esta[çc](?:[ãa]o|[õo]es)[ -]tubo|\bBRT\b|sinaliza[çc][ãa]o",
    ),
    (
        "reforma_manutencao",
        r"reforma|manuten[çc][ãa]o predial|revitaliza|requalifica|recupera[çc][ãa]o|readequa"
        r"|reparos?\b|pintura|impermeabiliza|cobertura|forro|calha|divis[óo]ria|\bpisos?\b"
        r"|demoli|desobstru|desassorea|serralheria",
    ),
    (
        "obra_nova",
        r"constru[çc][ãa]o d|implanta[çc][ãa]o d|amplia[çc][ãa]o d|edifica[çc]|\bobras?\b",
    ),
]
COMPILADAS = [(categoria, re.compile(regra, re.IGNORECASE)) for categoria, regra in REGRAS]
# "mão de obra" e a sigla do órgão que assina não dizem o que será feito
RUIDO = re.compile(
    r"m[ãa]o[ -]de[ -]obra|Secretaria[^.]*|Preg[ãa]o[^.]*|Concorr[êe]ncia[^.]*", re.I
)


# muda sozinha quando a regra muda: diz qual delas gravou cada categoria no banco
VERSAO = hashlib.sha256(f"{REGRAS}{RUIDO.pattern}".encode()).hexdigest()[:8]


def classificar_por_palavras(objeto: str) -> str:
    texto = RUIDO.sub(" ", objeto)
    return next((c for c, regra in COMPILADAS if regra.search(texto)), "nao_obra")
