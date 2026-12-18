"""Tabelas do banco.

Contrato e aditivo ficam em tabelas separadas porque o valor do aditivo já é o valor do contrato
depois da mudança, ou só de um período: somar os dois contaria o mesmo dinheiro duas vezes.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    # nomes previsíveis: sem isto, a migration não sabe que restrição apagar
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
        }
    )


class Diario(Base):
    __tablename__ = "diarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[date] = mapped_column(index=True)  # quando foi publicado
    url_pdf: Mapped[str]
    url_texto: Mapped[str] = mapped_column(unique=True)
    hash_texto: Mapped[str] = mapped_column(String(64))


class Orgao(Base):
    __tablename__ = "orgaos"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(unique=True)


class Empresa(Base):
    """Uma grafia de nome com um CNPJ.

    O mesmo nome pode aparecer com e sem CNPJ, e são linhas diferentes: juntar as duas seria
    supor que é a mesma empresa. Para procurar todas, use a `chave`.
    """

    __tablename__ = "empresas"
    # NULLS NOT DISTINCT: sem isto, o Postgres aceitaria a mesma empresa sem CNPJ várias vezes
    __table_args__ = (UniqueConstraint("chave", "cnpj", postgresql_nulls_not_distinct=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str]  # como saiu no diário
    chave: Mapped[str]  # sem acento, pontuação e caixa
    cnpj: Mapped[str | None] = mapped_column(String(14))


class Contrato(Base):
    """Contrato, termo de fomento, convênio: o documento que começa a relação."""

    __tablename__ = "contratos"
    __table_args__ = (
        CheckConstraint("valor > 0", name="valor_positivo"),
        # categoria sem autor não teria como ser conferida depois
        CheckConstraint(
            "num_nonnulls(categoria, classificado_por, versao_classificador) IN (0, 3)",
            name="classificacao_completa",
        ),
        Index("ix_contratos_busca", "busca", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    digest: Mapped[str] = mapped_column(String(16), unique=True)
    diario_id: Mapped[int] = mapped_column(ForeignKey("diarios.id"), index=True)
    orgao_id: Mapped[int | None] = mapped_column(ForeignKey("orgaos.id"), index=True)
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id"), index=True)
    # preenchido quando o mesmo contrato saiu de novo no diário; só o que está nulo vale
    substituido_por_id: Mapped[int | None] = mapped_column(ForeignKey("contratos.id"), index=True)
    orgao_publicado: Mapped[str | None]  # guarda a secretaria, que o nome normalizado perde
    tipo: Mapped[str | None]
    numero: Mapped[str | None]
    objeto: Mapped[str | None]
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    valor_e_teto: Mapped[bool]  # "até R$": limite, não valor pago
    data_assinatura: Mapped[date | None]
    modalidade: Mapped[str | None]
    numero_modalidade: Mapped[str | None]
    processo: Mapped[str | None]
    categoria: Mapped[str | None] = mapped_column(index=True)
    classificado_por: Mapped[str | None]
    versao_classificador: Mapped[str | None]
    # coluna calculada pelo próprio Postgres: não há como o índice ficar diferente do objeto
    busca: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('portuguese'::regconfig, texto_de_busca(objeto))", persisted=True),
        deferred=True,
    )

    diario: Mapped[Diario] = relationship()
    orgao: Mapped[Orgao | None] = relationship()
    empresa: Mapped[Empresa | None] = relationship()
    aditivos: Mapped[list[Aditivo]] = relationship(back_populates="contrato")


class Aditivo(Base):
    """Aditivo, apostilamento ou rescisão: o documento que muda um contrato."""

    __tablename__ = "aditivos"
    __table_args__ = (
        CheckConstraint("valor > 0", name="valor_positivo"),
        CheckConstraint("tipo IN ('prazo', 'valor', 'prazo_e_valor', 'outro')", name="tipo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    digest: Mapped[str] = mapped_column(String(16), unique=True)
    diario_id: Mapped[int] = mapped_column(ForeignKey("diarios.id"), index=True)
    orgao_id: Mapped[int | None] = mapped_column(ForeignKey("orgaos.id"), index=True)
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id"), index=True)
    # nulo quando o contrato original não está na base
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("contratos.id"), index=True)
    contrato_original: Mapped[str | None]  # o número citado, mesmo sem ligação
    orgao_publicado: Mapped[str | None]
    documento: Mapped[str | None]  # aditivo, apostilamento ou rescisao
    tipo: Mapped[str]
    numero: Mapped[str | None]
    objeto: Mapped[str | None]
    valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    valor_e_teto: Mapped[bool]
    data_assinatura: Mapped[date | None]
    processo: Mapped[str | None]

    diario: Mapped[Diario] = relationship()
    orgao: Mapped[Orgao | None] = relationship()
    empresa: Mapped[Empresa | None] = relationship()
    contrato: Mapped[Contrato | None] = relationship(back_populates="aditivos")
