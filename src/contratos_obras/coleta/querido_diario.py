"""Endereços da API do Querido Diário. O download com cache entra na Fase 1."""

from __future__ import annotations

from urllib.parse import urlencode

BASE = "https://queridodiario.ok.org.br/api/gazettes"
CURITIBA = "4106902"


def montar_url(*, desde: str, ate: str, tamanho: int, deslocamento: int = 0) -> str:
    """URL da busca por diários de Curitiba com a expressão "extrato de contrato".

    As aspas vão dentro da consulta: sem elas a API procura as palavras separadas.
    """
    parametros = {
        "territory_ids": CURITIBA,
        "published_since": desde,
        "published_until": ate,
        "querystring": '"extrato de contrato"',
        "size": tamanho,
        "offset": deslocamento,
        "sort_by": "descending_date",
    }
    return f"{BASE}?{urlencode(parametros)}"
