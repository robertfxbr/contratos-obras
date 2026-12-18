"""Baixa os diários de Curitiba pela API do Querido Diário.

A API estoura o tempo limite com frequência. Por isso cada pedido é repetido com espera, o texto
fica guardado em disco e um diário que falha não derruba os outros: basta rodar de novo.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode

BASE = "https://queridodiario.ok.org.br/api/gazettes"
CURITIBA = "4106902"
CLIENTE = "contratos-obras/0.1"
SIMULTANEOS = 3
TENTATIVAS = 6
TEMPO_LIMITE = 120  # uma página da listagem já levou 53 segundos
POR_PAGINA = 100


@dataclass(frozen=True)
class Diario:
    data: str
    url_pdf: str
    url_texto: str

    @property
    def arquivo(self) -> str:
        """Nome no cache. Pode haver dois diários no mesmo dia, então a URL entra no nome."""
        return f"{self.data}-{hashlib.sha256(self.url_texto.encode()).hexdigest()[:12]}.txt"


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


def baixar(url: str) -> bytes:
    """Busca a URL, repetindo com espera de 2, 4, 8, 16 e 32 segundos se a falha for passageira."""
    for tentativa in range(TENTATIVAS):
        # pedido novo a cada volta: o urllib guarda nele os redirecionamentos já seguidos
        pedido = urllib.request.Request(url, headers={"User-Agent": CLIENTE})
        try:
            with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
                return resposta.read()
        except OSError as erro:  # cobre tempo esgotado, conexão recusada e erro HTTP
            # 4xx quer dizer pedido errado: repetir não adianta. 429 é só pedido demais.
            definitivo = isinstance(erro, HTTPError) and 400 <= erro.code < 500 and erro.code != 429
            if definitivo or tentativa == TENTATIVAS - 1:
                raise
            time.sleep(2 ** (tentativa + 1))
    raise AssertionError("inalcançável: a última tentativa devolve ou levanta erro")


def listar(desde: str, ate: str) -> list[Diario]:
    """Todos os diários do período, página por página."""
    diarios: list[Diario] = []
    while True:
        url = montar_url(desde=desde, ate=ate, tamanho=POR_PAGINA, deslocamento=len(diarios))
        resposta = json.loads(baixar(url))
        pagina = resposta["gazettes"]
        diarios += [Diario(g["date"], g["url"], g["txt_url"]) for g in pagina]
        # página vazia também encerra, para um total errado não virar laço sem fim
        if not pagina or len(diarios) >= resposta["total_gazettes"]:
            return diarios


def guardar_texto(diario: Diario, pasta: Path) -> Path:
    """Baixa o texto do diário, a não ser que já esteja no disco."""
    destino = pasta / diario.arquivo
    if destino.exists():
        return destino
    conteudo = baixar(diario.url_texto)
    pasta.mkdir(parents=True, exist_ok=True)
    # grava com outro nome e só depois renomeia: interrupção não deixa diário pela metade no cache
    parcial = destino.with_suffix(".parcial")
    parcial.write_bytes(conteudo)
    parcial.replace(destino)
    return destino


def coletar(diarios: Iterable[Diario], pasta: Path) -> dict[Diario, str]:
    """Baixa até SIMULTANEOS diários por vez. Devolve os que falharam e o motivo."""

    def tentar(diario: Diario) -> tuple[Diario, str | None]:
        try:
            guardar_texto(diario, pasta)
        except OSError as erro:
            return diario, str(erro) or type(erro).__name__
        return diario, None

    with ThreadPoolExecutor(SIMULTANEOS) as fila:
        return {diario: erro for diario, erro in fila.map(tentar, diarios) if erro is not None}


def salvar_lista(diarios: list[Diario], caminho: Path) -> None:
    """Guarda a lista, para as próximas etapas rodarem sem internet."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        json.dumps([asdict(d) for d in diarios], ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )


def ler_lista(caminho: Path) -> list[Diario]:
    return [Diario(**d) for d in json.loads(caminho.read_text(encoding="utf-8"))]
