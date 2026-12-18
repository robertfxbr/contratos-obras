"""Contratos de objeto parecido, por cosseno sobre TF-IDF."""

from __future__ import annotations

from threading import Lock

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session

from contratos_obras.banco.modelos import Contrato
from contratos_obras.classificacao.parecidos import criar_vetorizador


class Indice:
    """Guarda os vetores na memória e refaz quando a base muda.

    São poucos milhares de objetos: calcular tudo leva menos tempo que manter vetores no banco.
    """

    def __init__(self) -> None:
        self._trava = Lock()
        self._versao: str | None = None

    def _atualizar(self, sessao: Session) -> None:
        valem = (Contrato.substituido_por_id.is_(None), Contrato.objeto.is_not(None))
        # contar não basta: refazer a carga pode trocar os ids e manter a quantidade
        marca = func.concat(Contrato.id, ":", Contrato.digest)
        versao = sessao.scalar(
            select(func.md5(func.string_agg(marca, aggregate_order_by(",", Contrato.id)))).where(
                *valem
            )
        )
        if versao == self._versao:
            return
        linhas = sessao.execute(select(Contrato.id, Contrato.objeto).where(*valem)).all()
        self._ids = [linha.id for linha in linhas]
        self._vetorizador = criar_vetorizador()
        self._vetores = self._vetorizador.fit_transform([linha.objeto for linha in linhas])
        self._versao = versao

    def procurar(self, sessao: Session, contrato: Contrato, limite: int) -> list[tuple[int, float]]:
        """Os ids mais parecidos, com a semelhança. Quem não tem palavra em comum não entra."""
        if not contrato.objeto:
            return []
        with self._trava:
            self._atualizar(sessao)
            ids, vetores, vetorizador = self._ids, self._vetores, self._vetorizador
        notas = (vetores @ vetorizador.transform([contrato.objeto]).T).toarray().ravel()
        o_mesmo = {contrato.id, contrato.substituido_por_id}
        pares = [(i, float(n)) for i, n in zip(ids, notas, strict=True) if n > 0]
        pares = sorted((p for p in pares if p[0] not in o_mesmo), key=lambda p: (-p[1], p[0]))
        return pares[:limite]
