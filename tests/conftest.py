"""Os testes do banco rodam em PostgreSQL de verdade, num banco só deles."""

import os

import pytest
from sqlalchemy import make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from contratos_obras.banco.conexao import URL_LOCAL, criar_motor, migrar

BANCO_DE_TESTE = "contratos_teste"


@pytest.fixture(scope="session")
def url_de_teste() -> str:
    """Cria um banco vazio e o apaga no fim. O banco com os dados carregados não é tocado."""
    servidor = make_url(os.environ.get("DATABASE_URL") or URL_LOCAL)
    administracao = criar_motor(servidor.render_as_string(hide_password=False))
    apagar = text(f"DROP DATABASE IF EXISTS {BANCO_DE_TESTE} WITH (FORCE)")
    # criar e apagar banco não pode ser dentro de transação
    try:
        conexao = administracao.connect().execution_options(isolation_level="AUTOCOMMIT")
    except OperationalError:
        pytest.fail("PostgreSQL fora do ar. Suba com: docker compose up -d --wait", pytrace=False)
    with conexao:
        conexao.execute(apagar)
        conexao.execute(text(f"CREATE DATABASE {BANCO_DE_TESTE}"))
        yield servidor.set(database=BANCO_DE_TESTE).render_as_string(hide_password=False)
        conexao.execute(apagar)


@pytest.fixture(scope="session")
def motor(url_de_teste):
    motor = criar_motor(url_de_teste)
    migrar(motor)
    yield motor
    motor.dispose()


@pytest.fixture
def sessao(motor):
    """Cada teste roda numa transação que é desfeita no fim."""
    with Session(motor) as sessao:
        yield sessao
        sessao.rollback()
