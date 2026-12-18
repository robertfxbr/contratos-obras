"""O que a API aceita e o que ela devolve."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator

from contratos_obras.banco.modelos import Aditivo, Contrato
from contratos_obras.classificacao.rotulos import CATEGORIAS

Categoria = StrEnum("Categoria", {nome: nome for nome in CATEGORIAS})
# Decimal sairia como texto no JSON; com duas casas e até 13 dígitos, o float não perde nada
Dinheiro = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
SEM_NULO = r"^[^\x00]*$"  # o Postgres recusa esse caractere, e viraria erro 500

AVISO_DE_VALORES = (
    'valor_teto soma limites ("Até R$") e não é gasto. valor_fechado soma valores de contrato, '
    "que também não provam pagamento. Aditivos ficam de fora, porque o valor deles costuma ser o "
    "do contrato já alterado."
)


class Filtros(BaseModel):
    """O /docs já abre com os exemplos preenchidos: juntos, precisam achar algum contrato.

    O Swagger só preenche com `example`. O `examples` do Pydantic aparece, mas não preenche.
    """

    # parâmetro com nome errado dá erro, em vez de devolver tudo como se estivesse filtrado
    model_config = ConfigDict(extra="forbid")

    categoria: Categoria | None = Field(
        None,
        json_schema_extra={"example": "reforma_manutencao"},
        description="Tipo de obra, ou `nao_obra`",
    )
    orgao: str | None = Field(
        None,
        json_schema_extra={"example": "municipio"},
        min_length=2,
        max_length=100,
        pattern=SEM_NULO,
        description="Parte do nome ou a sigla do órgão, com ou sem acento: `FAS`, `saude`",
    )
    de: date | None = Field(
        None,
        json_schema_extra={"example": "2026-01-01"},
        description="Publicado no diário a partir deste dia",
    )
    ate: date | None = Field(
        None,
        json_schema_extra={"example": "2026-12-31"},
        description="Publicado no diário até este dia",
    )
    valor_minimo: Decimal | None = Field(
        None,
        json_schema_extra={"example": 10000},
        ge=0,
        le=10**13,
        description="Deixa de fora contrato sem valor publicado",
    )
    valor_maximo: Decimal | None = Field(
        None,
        json_schema_extra={"example": 5000000},
        ge=0,
        le=10**13,
        description="Deixa de fora contrato sem valor publicado",
    )
    busca: str | None = Field(
        None,
        json_schema_extra={"example": "reforma escola"},
        min_length=2,
        max_length=200,
        pattern=SEM_NULO,
        description='Palavras no objeto. Aceita `"frase exata"`, `or` e `-palavra`',
    )

    @model_validator(mode="after")
    def intervalos_em_ordem(self) -> Self:
        if self.de and self.ate and self.de > self.ate:
            raise ValueError("`de` não pode ser depois de `ate`")
        if (
            self.valor_minimo is not None
            and self.valor_maximo is not None
            and self.valor_minimo > self.valor_maximo
        ):
            raise ValueError("`valor_minimo` não pode ser maior que `valor_maximo`")
        return self


# registro real da base, publicado em 09/01/2026
EXEMPLO = {
    "id": 52,
    "numero": "27348",
    "tipo": "contrato",
    "objeto": (
        "Contrato nº 27348 de prestação de serviços de engenharia, incluindo reparos e "
        "manutenções em prédios escolares e administrativos vinculados à rede municipal "
        "de ensino para atender a reforma da unidade CAIC Guilherme Lacerda Braga "
        "Sobrinho. Pregão Eletrônico nº 28/2025- SME, lote 01."
    ),
    "categoria": "reforma_manutencao",
    "orgao": "Município de Curitiba",
    "contratada": "B&B ENGENHARIA E CONSTRUÇÕES S.A",
    "valor": 868628.68,
    "valor_e_teto": False,
    "data_assinatura": "2026-01-05",
    "publicado_em": "2026-01-09",
    "diario": "https://data.queridodiario.ok.org.br/4106902/2026-01-09/6fa3fb79434ba28b72754a05421cffbfb6ca31af.pdf",
}


class FiltrosPaginados(Filtros):
    pagina: int = Field(1, ge=1, le=100_000)
    por_pagina: int = Field(20, ge=1, le=100)


class ContratoResumido(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": EXEMPLO})

    id: int
    numero: str | None
    tipo: str | None
    objeto: str | None
    categoria: Categoria | None
    orgao: str | None
    contratada: str | None
    valor: Dinheiro | None
    valor_e_teto: bool = Field(description='O diário diz "Até R$": é limite, e não gasto')
    data_assinatura: date | None
    publicado_em: date
    diario: str = Field(description="PDF do diário oficial")

    @classmethod
    def campos_de(cls, contrato: Contrato) -> dict:
        return {
            "id": contrato.id,
            "numero": contrato.numero,
            "tipo": contrato.tipo,
            "objeto": contrato.objeto,
            "categoria": contrato.categoria,
            "orgao": contrato.orgao and contrato.orgao.nome,
            "contratada": contrato.empresa and contrato.empresa.nome,
            "valor": contrato.valor,
            "valor_e_teto": contrato.valor_e_teto,
            "data_assinatura": contrato.data_assinatura,
            "publicado_em": contrato.diario.data,
            "diario": contrato.diario.url_pdf,
        }

    @classmethod
    def de_contrato(cls, contrato: Contrato) -> Self:
        return cls(**cls.campos_de(contrato))


class Pagina(BaseModel):
    total: int
    pagina: int
    por_pagina: int
    itens: list[ContratoResumido]


class AditivoPublicado(BaseModel):
    numero: str | None
    documento: str | None = Field(description="aditivo, apostilamento ou rescisao")
    tipo: str = Field(description="O que mudou: prazo, valor, prazo_e_valor ou outro")
    objeto: str | None
    valor: Dinheiro | None = Field(description="Não some ao do contrato: costuma ser o total novo")
    valor_e_teto: bool
    data_assinatura: date | None
    publicado_em: date
    diario: str

    @classmethod
    def de_aditivo(cls, aditivo: Aditivo) -> Self:
        return cls(
            numero=aditivo.numero,
            documento=aditivo.documento,
            tipo=aditivo.tipo,
            objeto=aditivo.objeto,
            valor=aditivo.valor,
            valor_e_teto=aditivo.valor_e_teto,
            data_assinatura=aditivo.data_assinatura,
            publicado_em=aditivo.diario.data,
            diario=aditivo.diario.url_pdf,
        )


class ContratoDetalhado(ContratoResumido):
    orgao_publicado: str | None = Field(description="Como saiu no diário, com a secretaria")
    contratada_cnpj: str | None
    modalidade: str | None
    numero_modalidade: str | None
    processo: str | None
    classificado_por: str | None = Field(
        description="`rotulo`, de quem leu o objeto, ou `palavras-chave`, da regra automática"
    )
    versao_classificador: str | None
    diario_texto: str = Field(description="O mesmo diário, em texto")
    substituido_por: int | None = Field(
        description="Id da publicação que vale, quando esta foi corrigida depois"
    )
    aditivos: list[AditivoPublicado]

    @classmethod
    def de_contrato(cls, contrato: Contrato) -> Self:
        aditivos = sorted(contrato.aditivos, key=lambda a: (a.diario.data, a.id))
        return cls(
            **cls.campos_de(contrato),
            orgao_publicado=contrato.orgao_publicado,
            contratada_cnpj=contrato.empresa and contrato.empresa.cnpj,
            modalidade=contrato.modalidade,
            numero_modalidade=contrato.numero_modalidade,
            processo=contrato.processo,
            classificado_por=contrato.classificado_por,
            versao_classificador=contrato.versao_classificador,
            diario_texto=contrato.diario.url_texto,
            substituido_por=contrato.substituido_por_id,
            aditivos=[AditivoPublicado.de_aditivo(a) for a in aditivos],
        )


class Semelhante(BaseModel):
    semelhanca: float = Field(description="Cosseno entre os objetos, de 0 a 1")
    contrato: ContratoResumido


class LinhaDoResumo(BaseModel):
    mes: str = Field(description="Mês da publicação, AAAA-MM")
    categoria: Categoria | None
    contratos: int
    sem_valor: int = Field(description="Contratos em que o diário não publicou o valor global")
    valor_fechado: Dinheiro
    valor_teto: Dinheiro = Field(description='Soma dos "Até R$"')


class Resumo(BaseModel):
    aviso: str
    linhas: list[LinhaDoResumo]


class Saude(BaseModel):
    situacao: str
    contratos: int
    ultimo_diario: date | None


class Erro(BaseModel):
    detail: str
