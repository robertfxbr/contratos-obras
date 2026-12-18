"""Busca textual no objeto do contrato."""

from __future__ import annotations

from sqlalchemy import Select, func, select

from contratos_obras.banco.modelos import Contrato


def buscar(termo: str) -> Select[tuple[Contrato]]:
    """Contratos que citam o termo, do mais parecido para o menos.

    `websearch_to_tsquery` entende aspas, "or" e "-palavra", e não dá erro de sintaxe com o que a
    pessoa digitar.
    """
    consulta = func.websearch_to_tsquery("portuguese", func.texto_de_busca(termo))
    return (
        select(Contrato)
        .where(Contrato.busca.op("@@")(consulta))
        .order_by(func.ts_rank(Contrato.busca, consulta).desc(), Contrato.id)
    )
