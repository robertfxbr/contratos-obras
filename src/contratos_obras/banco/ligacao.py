"""Liga cada aditivo ao contrato que ele altera, e cada contrato à sua republicação."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from contratos_obras.banco.modelos import Aditivo, Contrato, Diario
from contratos_obras.banco.nomes import chave, chave_do_numero, mesma_empresa


def marcar_republicados(sessao: Session) -> None:
    """Deixa valendo uma publicação só de cada contrato.

    O diário republica para corrigir, às vezes o valor. São o mesmo contrato quando batem órgão,
    número, contratada e objeto: o mesmo número com outro objeto costuma ser outro lote. Vale a
    última publicação que traz valor, porque algumas saem cortadas antes dele.
    """
    publicacoes: dict[tuple, list[Contrato]] = defaultdict(list)
    consulta = (
        select(Contrato)
        .join(Contrato.diario)
        .where(Contrato.numero.is_not(None), Contrato.objeto.is_not(None))
        .order_by(Contrato.valor.is_not(None), Diario.data, Contrato.id)
    )
    for c in sessao.scalars(consulta):
        numero = chave_do_numero(c.numero)
        publicacoes[c.orgao_id, numero, c.empresa_id, chave(c.objeto)].append(c)
    for iguais in publicacoes.values():
        *antigas, vigente = iguais
        vigente.substituido_por_id = None
        for antiga in antigas:
            antiga.substituido_por_id = vigente.id
    sessao.flush()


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
        .where(
            Contrato.numero.is_not(None),
            Contrato.orgao_id.is_not(None),
            Contrato.substituido_por_id.is_(None),
        )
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
