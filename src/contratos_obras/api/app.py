"""API de consulta. Só lê: a carga e a classificação são feitas pela linha de comando."""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from contratos_obras.api import consultas, planilha
from contratos_obras.api.esquemas import (
    AVISO_DE_VALORES,
    ContratoDetalhado,
    ContratoResumido,
    Erro,
    Filtros,
    FiltrosPaginados,
    LinhaDoResumo,
    Pagina,
    Resumo,
    Saude,
    Semelhante,
)
from contratos_obras.api.limite import Limite
from contratos_obras.api.semelhantes import Indice
from contratos_obras.banco.conexao import criar_motor
from contratos_obras.banco.modelos import Contrato, Diario

DESCRICAO = """
Contratos publicados no diário oficial da Prefeitura de Curitiba em 2026, classificados por tipo de
obra. Os textos vêm do [Querido Diário](https://queridodiario.ok.org.br).

**Antes de somar valores:** "Até R$" é um limite, e não gasto (`valor_e_teto`). O valor de um
aditivo costuma ser o do contrato já alterado, e não deve ser somado a ele.

**A classificação é automática e erra.** Confira no link do diário antes de usar um caso.

Campo que o diário não publicou vem nulo.
"""
TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NAO_ACHADO = {404: {"model": Erro, "description": "Não há contrato com esse id"}}
MAIOR_ID = 2**31 - 1  # acima disso o Postgres daria erro, e não "não achei"


def abrir_sessao(pedido: Request) -> Iterator[Session]:
    with Session(pedido.app.state.motor) as sessao:
        yield sessao


Sessao = Annotated[Session, Depends(abrir_sessao)]
IdDoContrato = Annotated[int, Path(ge=1, le=MAIOR_ID, json_schema_extra={"example": 52})]


def achar(sessao: Session, id_do_contrato: int) -> Contrato:
    contrato = consultas.detalhar(sessao, id_do_contrato)
    if contrato is None:
        raise HTTPException(404, f"não há contrato com o id {id_do_contrato}")
    return contrato


def criar_app(
    motor: Engine | None = None,
    por_minuto: int | None = None,
    excel_por_minuto: int | None = None,
) -> FastAPI:
    app = FastAPI(title="Contratos de obras de Curitiba", version="1.0.0", description=DESCRICAO)
    # o próprio Postgres recusa escrita nestas conexões
    app.state.motor = (motor or criar_motor()).execution_options(postgresql_readonly=True)
    app.state.indice = Indice()
    limite = Limite(por_minuto or int(os.environ.get("LIMITE_POR_MINUTO", "60")))
    # uma planilha completa custa muitas vezes o que custa uma consulta
    limite_do_excel = Limite(
        excel_por_minuto or int(os.environ.get("LIMITE_EXCEL_POR_MINUTO", "6"))
    )

    @app.middleware("http")
    async def limitar(pedido: Request, seguir):
        # a hospedagem consulta /saude o tempo todo
        if pedido.url.path != "/saude":
            endereco = pedido.client.host if pedido.client else ""
            limites = {"pedidos": limite}
            if pedido.url.path == "/contratos.xlsx":
                limites["planilhas"] = limite_do_excel
            for nome, aplicado in limites.items():
                espera = aplicado.espera(endereco)
                if espera:
                    return JSONResponse(
                        {"detail": f"limite de {aplicado.por_minuto} {nome} por minuto"},
                        status_code=429,
                        headers={"Retry-After": str(espera)},
                    )
        return await seguir(pedido)

    @app.exception_handler(OperationalError)
    def banco_fora_do_ar(pedido: Request, erro: OperationalError) -> JSONResponse:
        return JSONResponse({"detail": "o banco não respondeu; tente de novo"}, status_code=503)

    @app.get("/", include_in_schema=False)
    def inicio() -> RedirectResponse:
        return RedirectResponse("/docs")

    @app.get("/contratos", tags=["contratos"], summary="Lista e filtra contratos")
    def listar(filtros: Annotated[FiltrosPaginados, Query()], sessao: Sessao) -> Pagina:
        """Mais recentes primeiro. Com `busca`, os mais parecidos primeiro."""
        achados = consultas.listar(
            sessao,
            filtros,
            pular=(filtros.pagina - 1) * filtros.por_pagina,
            quantos=filtros.por_pagina,
        )
        return Pagina(
            total=consultas.contar(sessao, filtros),
            pagina=filtros.pagina,
            por_pagina=filtros.por_pagina,
            itens=[ContratoResumido.de_contrato(c) for c in achados],
        )

    @app.get(
        "/contratos.xlsx",
        tags=["contratos"],
        summary="Baixa os contratos em Excel",
        response_class=Response,
        responses={200: {"content": {TIPO_XLSX: {}}, "description": "Planilha do Excel"}},
    )
    def exportar(filtros: Annotated[Filtros, Query()], sessao: Sessao) -> Response:
        """Os mesmos filtros da lista, até 2.000 linhas e 6 planilhas por minuto.

        A aba "Sobre" diz quantos contratos foram achados.
        """
        achados = consultas.listar(sessao, filtros, pular=0, quantos=planilha.LIMITE)
        conteudo = planilha.gerar(
            [ContratoResumido.de_contrato(c) for c in achados],
            filtros,
            consultas.contar(sessao, filtros),
        )
        return Response(
            conteudo,
            media_type=TIPO_XLSX,
            headers={"Content-Disposition": 'attachment; filename="contratos.xlsx"'},
        )

    @app.get(
        "/contratos/{id}", tags=["contratos"], summary="Mostra um contrato", responses=NAO_ACHADO
    )
    def mostrar(id: IdDoContrato, sessao: Sessao) -> ContratoDetalhado:
        """Com os aditivos que estão na base e o link do diário."""
        return ContratoDetalhado.de_contrato(achar(sessao, id))

    @app.get(
        "/contratos/{id}/semelhantes",
        tags=["contratos"],
        summary="Contratos de objeto parecido",
        responses=NAO_ACHADO,
    )
    def semelhantes(
        id: IdDoContrato, sessao: Sessao, limite: Annotated[int, Query(ge=1, le=20)] = 5
    ) -> list[Semelhante]:
        """Compara as palavras do objeto, e não o sentido."""
        pares = app.state.indice.procurar(sessao, achar(sessao, id), limite)
        contratos = consultas.por_id(sessao, [outro for outro, _ in pares])
        return [
            Semelhante(
                semelhanca=round(nota, 3), contrato=ContratoResumido.de_contrato(contratos[outro])
            )
            for outro, nota in pares
        ]

    @app.get("/resumo", tags=["resumo"], summary="Quantidade e valor por categoria e mês")
    def resumo(filtros: Annotated[Filtros, Query()], sessao: Sessao) -> Resumo:
        """O valor sai em duas colunas, porque limite e valor fechado não se somam."""
        linhas = consultas.resumir(sessao, filtros)
        return Resumo(
            aviso=AVISO_DE_VALORES, linhas=[LinhaDoResumo(**linha._mapping) for linha in linhas]
        )

    @app.get(
        "/saude",
        tags=["saúde"],
        summary="Diz se a API e o banco respondem",
        responses={503: {"model": Erro, "description": "O banco não respondeu"}},
    )
    def saude(sessao: Sessao) -> Saude:
        valem = select(func.count()).where(Contrato.substituido_por_id.is_(None))
        return Saude(
            situacao="ok",
            contratos=sessao.scalar(valem) or 0,
            ultimo_diario=sessao.scalar(select(func.max(Diario.data))),
        )

    return app
