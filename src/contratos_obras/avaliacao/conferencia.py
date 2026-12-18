"""Monta a amostra e a página em que uma pessoa confere os campos extraídos.

A página já vem preenchida com o que a extração achou. É mais rápido do que digitar tudo, mas
puxa quem confere a concordar; por isso cada caso só vale depois de marcado como conferido.
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path

from contratos_obras.avaliacao.medir import CAMPOS, Caso, como_json
from contratos_obras.coleta.querido_diario import Diario
from contratos_obras.extracao.campos import extrair
from contratos_obras.extracao.fatiar import Bloco, fatiar
from contratos_obras.extracao.termos import tem_termo_de_obra


def sortear(
    diarios: list[Diario], pasta: Path, *, quantidade: int, de_obra: int, semente: int
) -> list[Caso]:
    """Sorteia blocos, garantindo `de_obra` com termo de obra, que no sorteio puro seriam raros.

    Contrato com pessoa física não entra: o gabarito é público.
    """
    obras: list[Caso] = []
    outros: list[Caso] = []
    vistos: set[str] = set()
    for diario in sorted(diarios, key=lambda d: d.arquivo):
        texto = (pasta / diario.arquivo).read_text(encoding="utf-8", errors="replace")
        for bloco in fatiar(texto):
            extrato = extrair(bloco)
            if bloco.digest in vistos or extrato.pessoa_fisica:
                continue
            vistos.add(bloco.digest)
            caso = Caso(
                id=f"cwb-{diario.data}-{bloco.digest[:6]}",
                fonte=diario.url_texto,
                texto=bloco.texto,
                cabecalho=bloco.cabecalho,
                esperado={},
            )
            (obras if tem_termo_de_obra(extrato.objeto) else outros).append(caso)

    sorteio = random.Random(semente)
    escolhidos = sorteio.sample(obras, min(de_obra, len(obras)))
    escolhidos += sorteio.sample(outros, min(quantidade - len(escolhidos), len(outros)))
    return sorted(escolhidos, key=lambda c: c.id)


def salvar_casos(casos: list[Caso], caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    linhas = (json.dumps(asdict(caso), ensure_ascii=False) for caso in casos)
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def pagina(casos: list[Caso]) -> str:
    """HTML único, sem servidor: abre direto no navegador."""
    dados = [
        asdict(caso) | {"extraido": como_json(extrair(Bloco(caso.texto, caso.cabecalho)))}
        for caso in casos
    ]
    # "</" dentro do JSON fecharia a tag script antes da hora
    em_json = json.dumps({"campos": CAMPOS, "casos": dados}, ensure_ascii=False)
    modelo = files("contratos_obras.avaliacao").joinpath("conferencia.html")
    return modelo.read_text(encoding="utf-8").replace("__DADOS__", em_json.replace("</", "<\\/"))
