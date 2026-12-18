"""Chamado pelo Alembic, tanto pelo comando `alembic` quanto pela carga."""

from alembic import context

from contratos_obras.banco.conexao import criar_motor
from contratos_obras.banco.modelos import Base


def rodar(conexao) -> None:
    context.configure(connection=conexao, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


recebida = context.config.attributes.get("conexao")
if recebida is not None:
    rodar(recebida)
else:
    with criar_motor().begin() as nova:
        rodar(nova)
