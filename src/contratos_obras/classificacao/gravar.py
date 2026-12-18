"""Grava a categoria de cada contrato no banco."""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from contratos_obras.banco.modelos import Contrato
from contratos_obras.classificacao.palavras import VERSAO, classificar_por_palavras


def classificar_contratos(sessao: Session, rotulados: dict[str, str]) -> None:
    """Usa o rótulo de quem foi rotulado (digest -> categoria) e a regra nos demais.

    Sem objeto não há o que classificar: a categoria fica nula.
    """
    conteudo = json.dumps(rotulados, sort_keys=True).encode()
    versao_dos_rotulos = hashlib.sha256(conteudo).hexdigest()[:8]
    for contrato in sessao.scalars(select(Contrato).where(Contrato.objeto.is_not(None))):
        if contrato.digest in rotulados:
            contrato.categoria = rotulados[contrato.digest]
            contrato.classificado_por = "rotulo"
            contrato.versao_classificador = versao_dos_rotulos
        else:
            contrato.categoria = classificar_por_palavras(contrato.objeto)
            contrato.classificado_por = "palavras-chave"
            contrato.versao_classificador = VERSAO
