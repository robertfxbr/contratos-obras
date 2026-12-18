"""Consultas ao banco que os endpoints usam."""

from __future__ import annotations

from sqlalchemy import Row, Select, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from contratos_obras.api.esquemas import Filtros
from contratos_obras.banco.busca import consulta_textual
from contratos_obras.banco.modelos import Aditivo, Contrato, Diario, Orgao

PARTES = (joinedload(Contrato.diario), joinedload(Contrato.orgao), joinedload(Contrato.empresa))


def filtrar(consulta: Select, filtros: Filtros) -> Select:
    """Aplica os filtros. A consulta já precisa estar ligada ao diário.

    Publicação corrigida depois fica de fora: contaria o mesmo contrato duas vezes.
    """
    consulta = consulta.where(Contrato.substituido_por_id.is_(None))
    if filtros.categoria:
        consulta = consulta.where(Contrato.categoria == filtros.categoria.value)
    if filtros.orgao:
        procurado = func.texto_de_busca(filtros.orgao)
        consulta = consulta.join(Contrato.orgao).where(
            # strpos, e não LIKE: "%" digitado pela pessoa não vira curinga
            func.strpos(func.lower(func.texto_de_busca(Orgao.nome)), func.lower(procurado)) > 0
        )
    if filtros.de:
        consulta = consulta.where(Diario.data >= filtros.de)
    if filtros.ate:
        consulta = consulta.where(Diario.data <= filtros.ate)
    if filtros.valor_minimo is not None:
        consulta = consulta.where(Contrato.valor >= filtros.valor_minimo)
    if filtros.valor_maximo is not None:
        consulta = consulta.where(Contrato.valor <= filtros.valor_maximo)
    if filtros.busca:
        consulta = consulta.where(Contrato.busca.op("@@")(consulta_textual(filtros.busca)))
    return consulta


def contar(sessao: Session, filtros: Filtros) -> int:
    consulta = select(func.count()).select_from(Contrato).join(Contrato.diario)
    return sessao.scalar(filtrar(consulta, filtros)) or 0


def listar(sessao: Session, filtros: Filtros, *, pular: int, quantos: int) -> list[Contrato]:
    """Com busca, os mais parecidos primeiro; sem busca, os mais recentes."""
    consulta = filtrar(select(Contrato).join(Contrato.diario), filtros).options(*PARTES)
    if filtros.busca:
        relevancia = func.ts_rank(Contrato.busca, consulta_textual(filtros.busca))
        consulta = consulta.order_by(relevancia.desc())
    consulta = consulta.order_by(Diario.data.desc(), Contrato.id.desc())
    return list(sessao.scalars(consulta.offset(pular).limit(quantos)))


def detalhar(sessao: Session, id_do_contrato: int) -> Contrato | None:
    aditivos = selectinload(Contrato.aditivos).joinedload(Aditivo.diario)
    return sessao.get(Contrato, id_do_contrato, options=[*PARTES, aditivos])


def por_id(sessao: Session, ids: list[int]) -> dict[int, Contrato]:
    consulta = select(Contrato).where(Contrato.id.in_(ids)).options(*PARTES)
    return {contrato.id: contrato for contrato in sessao.scalars(consulta)}


def resumir(sessao: Session, filtros: Filtros) -> list[Row]:
    mes = func.to_char(Diario.data, "YYYY-MM").label("mes")

    def soma(condicao):
        return func.coalesce(func.sum(Contrato.valor).filter(condicao), 0)

    consulta = select(
        mes,
        Contrato.categoria,
        func.count().label("contratos"),
        func.count().filter(Contrato.valor.is_(None)).label("sem_valor"),
        soma(Contrato.valor_e_teto.is_(False)).label("valor_fechado"),
        soma(Contrato.valor_e_teto.is_(True)).label("valor_teto"),
    ).join(Contrato.diario)
    consulta = filtrar(consulta, filtros).group_by(mes, Contrato.categoria)
    return list(sessao.execute(consulta.order_by(mes, Contrato.categoria)))
