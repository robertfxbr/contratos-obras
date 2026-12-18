"""Leva os diários baixados para o banco.

Rodar de novo não duplica: cada extrato tem um digest, calculado do texto, e o banco só aceita
cada digest uma vez.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from contratos_obras.banco.ligacao import ligar, marcar_republicados
from contratos_obras.banco.modelos import Aditivo, Contrato, Diario, Empresa, Orgao
from contratos_obras.banco.nomes import chave, nome_do_orgao, sem_cpf
from contratos_obras.coleta import querido_diario as qd
from contratos_obras.extracao.campos import Extrato, extrair, extrair_tipo_de_alteracao
from contratos_obras.extracao.fatiar import Bloco, fatiar

TABELAS = (Diario, Orgao, Empresa, Contrato, Aditivo)


@dataclass
class Resultado:
    inseridos: Counter[str] = field(default_factory=Counter)
    pessoa_fisica: int = 0  # extratos que ficaram de fora
    ligacoes_alteradas: int = 0
    sem_texto: list[str] = field(default_factory=list)  # diários da lista que não estão no disco


def esvaziar(sessao: Session) -> None:
    """Para quando a regra de extração muda: a carga comum não mexe no que já entrou."""
    nomes = ", ".join(tabela.__tablename__ for tabela in TABELAS)
    sessao.execute(text(f"TRUNCATE {nomes} RESTART IDENTITY"))


def carregar(sessao: Session, diarios: Iterable[qd.Diario], pasta: Path) -> Resultado:
    """Insere o que falta e liga os aditivos. Quem chama decide quando confirmar a transação."""
    resultado = Resultado()
    cadastro = _Cadastro(sessao, resultado.inseridos)
    # do mais antigo para o mais novo, para a mesma entrada gerar sempre o mesmo banco
    for publicado in sorted(diarios, key=lambda d: (d.data, d.url_texto)):
        arquivo = pasta / publicado.arquivo
        if not arquivo.exists():
            resultado.sem_texto.append(publicado.data)
            continue
        conteudo = arquivo.read_bytes()
        diario = cadastro.diario(publicado, conteudo)
        for bloco in fatiar(conteudo.decode("utf-8", errors="replace")):
            extrato = extrair(bloco)
            if extrato.pessoa_fisica:
                resultado.pessoa_fisica += 1
            else:
                cadastro.extrato(diario, bloco, extrato)
    sessao.flush()
    marcar_republicados(sessao)
    resultado.ligacoes_alteradas = ligar(sessao)
    return resultado


class _Cadastro:
    """Sabe o que já está no banco e cria só o que falta."""

    def __init__(self, sessao: Session, inseridos: Counter[str]) -> None:
        self.sessao = sessao
        self.inseridos = inseridos
        self.diarios = {d.url_texto: d for d in sessao.scalars(select(Diario))}
        self.orgaos = {o.nome: o for o in sessao.scalars(select(Orgao))}
        self.empresas = {(e.chave, e.cnpj): e for e in sessao.scalars(select(Empresa))}
        self.digests = {*sessao.scalars(select(Contrato.digest))}
        self.digests |= {*sessao.scalars(select(Aditivo.digest))}

    def _novo(self, registro):
        self.sessao.add(registro)
        self.inseridos[registro.__tablename__] += 1
        return registro

    def diario(self, publicado: qd.Diario, conteudo: bytes) -> Diario:
        if publicado.url_texto not in self.diarios:
            self.diarios[publicado.url_texto] = self._novo(
                Diario(
                    data=date.fromisoformat(publicado.data),
                    url_pdf=publicado.url_pdf,
                    url_texto=publicado.url_texto,
                    hash_texto=hashlib.sha256(conteudo).hexdigest(),
                )
            )
        return self.diarios[publicado.url_texto]

    def orgao(self, publicado: str | None) -> Orgao | None:
        if publicado is None:
            return None
        nome = nome_do_orgao(publicado)
        if nome not in self.orgaos:
            self.orgaos[nome] = self._novo(Orgao(nome=nome))
        return self.orgaos[nome]

    def empresa(self, nome: str | None, cnpj: str | None) -> Empresa | None:
        if nome is None:
            return None
        nome = sem_cpf(nome)
        identidade = (chave(nome), cnpj)
        if identidade not in self.empresas:
            self.empresas[identidade] = self._novo(
                Empresa(nome=nome, chave=identidade[0], cnpj=cnpj)
            )
        return self.empresas[identidade]

    def extrato(self, diario: Diario, bloco: Bloco, extrato: Extrato) -> None:
        if bloco.digest in self.digests:
            return
        self.digests.add(bloco.digest)
        comuns = {
            "digest": bloco.digest,
            "diario": diario,
            "orgao": self.orgao(extrato.orgao),
            "empresa": self.empresa(extrato.contratada, extrato.cnpj),
            "orgao_publicado": extrato.orgao,
            "numero": extrato.numero,
            "objeto": sem_cpf(extrato.objeto) if extrato.objeto else None,
            "valor": extrato.valor,
            "valor_e_teto": extrato.valor_e_teto,
            "data_assinatura": extrato.data_assinatura,
            "processo": extrato.processo,
        }
        if extrato.altera_outro:
            self._novo(
                Aditivo(
                    **comuns,
                    documento=extrato.tipo,
                    tipo=extrair_tipo_de_alteracao(bloco.texto),
                    contrato_original=extrato.contrato_original,
                )
            )
        else:
            self._novo(
                Contrato(
                    **comuns,
                    tipo=extrato.tipo,
                    modalidade=extrato.modalidade,
                    numero_modalidade=extrato.numero_modalidade,
                )
            )
