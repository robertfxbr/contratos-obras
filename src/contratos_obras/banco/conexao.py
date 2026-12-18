"""Endereço do banco e aplicação das migrations."""

from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, make_url

# o banco do compose.yaml: só atende nesta máquina
URL_LOCAL = "postgresql://contratos:contratos@127.0.0.1:5433/contratos"
MIGRACOES = Path(__file__).parent / "migracoes"


def criar_motor(url: str | None = None) -> Engine:
    """Usa a URL dada, a variável DATABASE_URL ou o banco local, nesta ordem."""
    # hospedagens entregam "postgres://", que o SQLAlchemy não aceita
    endereco = (url or os.environ.get("DATABASE_URL") or URL_LOCAL).replace(
        "postgres://", "postgresql://", 1
    )
    return create_engine(
        make_url(endereco).set(drivername="postgresql+psycopg"),
        connect_args={"connect_timeout": 5},
    )


def configurar_alembic(conexao: Connection) -> Config:
    config = Config()
    config.set_main_option("script_location", MIGRACOES.as_posix())
    config.attributes["conexao"] = conexao
    return config


def migrar(motor: Engine) -> None:
    """Deixa as tabelas na última versão. Não faz nada se já estiverem."""
    with motor.begin() as conexao:
        command.upgrade(configurar_alembic(conexao), "head")
