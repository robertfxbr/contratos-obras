"""Liga cada aditivo ao contrato que ele altera."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from contratos_obras.banco.modelos import Aditivo, Contrato, Diario
from contratos_obras.banco.nomes import chave_do_numero, mesma_empresa


def ligar(sessao: Session) -> int:
    """Refaz as ligações e devolve quantas mudaram.

    Órgão e número não bastam: a prefeitura tem uma numeração por fundo, e o contrato 747 do
    Fundo da Saúde não é o 747 do Fundo de Abastecimento. Por isso a contratada também tem que
    bater. Na dúvida, o aditivo fica sem ligação.
    """
    contratos: dict[tuple[int, str], list[Contrato]] = defaultdict(list)
    consulta = (
        select(Contrato)
        .join(Contrato.diario)
        .where(Contrato.numero.is_not(None), Contrato.orgao_id.is_not(None))
        .options(joinedload(Contrato.empresa))
        .order_by(Diario.data.desc(), Contrato.id.desc())
    )
    for contrato in sessao.scalars(consulta):
        contratos[contrato.orgao_id, chave_do_numero(contrato.numero)].append(contrato)

    mudaram = 0
    consulta = select(Aditivo).where(Aditivo.contrato_original.is_not(None))
    for aditivo in sessao.scalars(consulta.options(joinedload(Aditivo.empresa))):
        candidatos = contratos.get(
            (aditivo.orgao_id, chave_do_numero(aditivo.contrato_original)), []
        )
        # um contrato corrigido sai de novo no diário: vale a publicação mais recente
        escolhido = next((c.id for c in candidatos if _mesma_contratada(aditivo, c)), None)
        if aditivo.contrato_id != escolhido:
            aditivo.contrato_id = escolhido
            mudaram += 1
    sessao.flush()
    return mudaram


def _mesma_contratada(aditivo: Aditivo, contrato: Contrato) -> bool:
    if not aditivo.empresa or not contrato.empresa:
        return False
    if aditivo.empresa.cnpj and aditivo.empresa.cnpj == contrato.empresa.cnpj:
        return True
    return mesma_empresa(aditivo.empresa.nome, contrato.empresa.nome)
