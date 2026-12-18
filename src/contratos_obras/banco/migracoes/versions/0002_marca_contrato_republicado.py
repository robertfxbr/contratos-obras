"""Marca o contrato que saiu de novo no diário, com uma correção."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("contratos", sa.Column("substituido_por_id", sa.Integer(), nullable=True))
    op.create_index(
        op.f("ix_contratos_substituido_por_id"), "contratos", ["substituido_por_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_contratos_substituido_por_id"),
        "contratos",
        "contratos",
        ["substituido_por_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_contratos_substituido_por_id"), "contratos", type_="foreignkey")
    op.drop_index(op.f("ix_contratos_substituido_por_id"), table_name="contratos")
    op.drop_column("contratos", "substituido_por_id")
