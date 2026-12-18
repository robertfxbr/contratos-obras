"""Grava a categoria de cada contrato no banco."""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from contratos_obras.banco.modelos import Contrato
from contratos_obras.classificacao.palavras import VERSAO, classificar_por_palavras
from contratos_obras.classificacao.parecidos import sem_numeros


def classificar_contratos(sessao: Session, rotulados: dict[str, str]) -> None:
    """Usa o rótulo do objeto rotulado (objeto -> categoria) e a regra nos demais.

    O rótulo vale para todo objeto que só difere em números: o sorteio pegou um de cada.
    Sem objeto não há o que classificar: a categoria fica nula.
    """
    rotulados = {sem_numeros(objeto): categoria for objeto, categoria in rotulados.items()}
    conteudo = json.dumps(rotulados, sort_keys=True).encode()
    versao_dos_rotulos = hashlib.sha256(conteudo).hexdigest()[:8]
    for contrato in sessao.scalars(select(Contrato).where(Contrato.objeto.is_not(None))):
        rotulo = rotulados.get(sem_numeros(contrato.objeto))
        if rotulo:
            contrato.categoria = rotulo
            contrato.classificado_por = "rotulo"
            contrato.versao_classificador = versao_dos_rotulos
        else:
            contrato.categoria = classificar_por_palavras(contrato.objeto)
            contrato.classificado_por = "palavras-chave"
            contrato.versao_classificador = VERSAO
