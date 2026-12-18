"""Cria as tabelas e a função usada pela busca textual."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# O dicionário português do Postgres separa "pavimentação" de "pavimentacao", "construção" de
# "construções", "obra" de "obras" e "imóvel" de "imóveis". Esta função tira o acento e desfaz
# esses plurais antes. Ela vale para o objeto e para o termo buscado, então os dois sempre batem.
# É translate, e não a extensão unaccent, porque coluna calculada só aceita função imutável.
TEXTO_DE_BUSCA = r"""
CREATE FUNCTION texto_de_busca(texto text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE
RETURN regexp_replace(regexp_replace(regexp_replace(
    translate(
        texto,
        'áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ',
        'aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC'
    ),
    'oes\M', 'ao', 'gi'),                          -- construcoes -> construcao
    '([a-z]{3}[ae])is\M', '\1l', 'gi'),            -- imoveis -> imovel
    '\m([a-z]{2,3}[aeo])s\M', '\1', 'gi'          -- obras -> obra; nas longas o Postgres acerta
)
"""


def upgrade() -> None:
    op.execute(TEXTO_DE_BUSCA)
    op.create_table(
        "diarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("url_pdf", sa.String(), nullable=False),
        sa.Column("url_texto", sa.String(), nullable=False),
        sa.Column("hash_texto", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_diarios")),
        sa.UniqueConstraint("url_texto", name=op.f("uq_diarios_url_texto")),
    )
    op.create_index(op.f("ix_diarios_data"), "diarios", ["data"], unique=False)
    op.create_table(
        "empresas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(), nullable=False),
        sa.Column("chave", sa.String(), nullable=False),
        sa.Column("cnpj", sa.String(length=14), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_empresas")),
        sa.UniqueConstraint(
            "chave", "cnpj", name=op.f("uq_empresas_chave"), postgresql_nulls_not_distinct=True
        ),
    )
    op.create_table(
        "orgaos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orgaos")),
        sa.UniqueConstraint("nome", name=op.f("uq_orgaos_nome")),
    )
    op.create_table(
        "contratos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(length=16), nullable=False),
        sa.Column("diario_id", sa.Integer(), nullable=False),
        sa.Column("orgao_id", sa.Integer(), nullable=True),
        sa.Column("empresa_id", sa.Integer(), nullable=True),
        sa.Column("orgao_publicado", sa.String(), nullable=True),
        sa.Column("tipo", sa.String(), nullable=True),
        sa.Column("numero", sa.String(), nullable=True),
        sa.Column("objeto", sa.String(), nullable=True),
        sa.Column("valor", sa.Numeric(precision=15, scale=2), nullable=True),
        sa.Column("valor_e_teto", sa.Boolean(), nullable=False),
        sa.Column("data_assinatura", sa.Date(), nullable=True),
        sa.Column("modalidade", sa.String(), nullable=True),
        sa.Column("numero_modalidade", sa.String(), nullable=True),
        sa.Column("processo", sa.String(), nullable=True),
        sa.Column("categoria", sa.String(), nullable=True),
        sa.Column("classificado_por", sa.String(), nullable=True),
        sa.Column("versao_classificador", sa.String(), nullable=True),
        sa.Column(
            "busca",
            postgresql.TSVECTOR(),
            sa.Computed(
                "to_tsvector('portuguese'::regconfig, texto_de_busca(objeto))", persisted=True
            ),
            nullable=True,
        ),
        sa.CheckConstraint(
            "num_nonnulls(categoria, classificado_por, versao_classificador) IN (0, 3)",
            name=op.f("ck_contratos_classificacao_completa"),
        ),
        sa.CheckConstraint("valor > 0", name=op.f("ck_contratos_valor_positivo")),
        sa.ForeignKeyConstraint(["diario_id"], ["diarios.id"], name=op.f("fk_contratos_diario_id")),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["empresas.id"], name=op.f("fk_contratos_empresa_id")
        ),
        sa.ForeignKeyConstraint(["orgao_id"], ["orgaos.id"], name=op.f("fk_contratos_orgao_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contratos")),
        sa.UniqueConstraint("digest", name=op.f("uq_contratos_digest")),
    )
    op.create_index(
        "ix_contratos_busca", "contratos", ["busca"], unique=False, postgresql_using="gin"
    )
    op.create_index(op.f("ix_contratos_categoria"), "contratos", ["categoria"], unique=False)
    op.create_index(op.f("ix_contratos_diario_id"), "contratos", ["diario_id"], unique=False)
    op.create_index(op.f("ix_contratos_empresa_id"), "contratos", ["empresa_id"], unique=False)
    op.create_index(op.f("ix_contratos_orgao_id"), "contratos", ["orgao_id"], unique=False)
    op.create_table(
        "aditivos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(length=16), nullable=False),
        sa.Column("diario_id", sa.Integer(), nullable=False),
        sa.Column("orgao_id", sa.Integer(), nullable=True),
        sa.Column("empresa_id", sa.Integer(), nullable=True),
        sa.Column("contrato_id", sa.Integer(), nullable=True),
        sa.Column("contrato_original", sa.String(), nullable=True),
        sa.Column("orgao_publicado", sa.String(), nullable=True),
        sa.Column("documento", sa.String(), nullable=True),
        sa.Column("tipo", sa.String(), nullable=False),
        sa.Column("numero", sa.String(), nullable=True),
        sa.Column("objeto", sa.String(), nullable=True),
        sa.Column("valor", sa.Numeric(precision=15, scale=2), nullable=True),
        sa.Column("valor_e_teto", sa.Boolean(), nullable=False),
        sa.Column("data_assinatura", sa.Date(), nullable=True),
        sa.Column("processo", sa.String(), nullable=True),
        sa.CheckConstraint(
            "tipo IN ('prazo', 'valor', 'prazo_e_valor', 'outro')", name=op.f("ck_aditivos_tipo")
        ),
        sa.CheckConstraint("valor > 0", name=op.f("ck_aditivos_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["contrato_id"], ["contratos.id"], name=op.f("fk_aditivos_contrato_id")
        ),
        sa.ForeignKeyConstraint(["diario_id"], ["diarios.id"], name=op.f("fk_aditivos_diario_id")),
        sa.ForeignKeyConstraint(
            ["empresa_id"], ["empresas.id"], name=op.f("fk_aditivos_empresa_id")
        ),
        sa.ForeignKeyConstraint(["orgao_id"], ["orgaos.id"], name=op.f("fk_aditivos_orgao_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_aditivos")),
        sa.UniqueConstraint("digest", name=op.f("uq_aditivos_digest")),
    )
    op.create_index(op.f("ix_aditivos_contrato_id"), "aditivos", ["contrato_id"], unique=False)
    op.create_index(op.f("ix_aditivos_diario_id"), "aditivos", ["diario_id"], unique=False)
    op.create_index(op.f("ix_aditivos_empresa_id"), "aditivos", ["empresa_id"], unique=False)
    op.create_index(op.f("ix_aditivos_orgao_id"), "aditivos", ["orgao_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_aditivos_orgao_id"), table_name="aditivos")
    op.drop_index(op.f("ix_aditivos_empresa_id"), table_name="aditivos")
    op.drop_index(op.f("ix_aditivos_diario_id"), table_name="aditivos")
    op.drop_index(op.f("ix_aditivos_contrato_id"), table_name="aditivos")
    op.drop_table("aditivos")
    op.drop_index(op.f("ix_contratos_orgao_id"), table_name="contratos")
    op.drop_index(op.f("ix_contratos_empresa_id"), table_name="contratos")
    op.drop_index(op.f("ix_contratos_diario_id"), table_name="contratos")
    op.drop_index(op.f("ix_contratos_categoria"), table_name="contratos")
    op.drop_index("ix_contratos_busca", table_name="contratos", postgresql_using="gin")
    op.drop_table("contratos")
    op.drop_table("orgaos")
    op.drop_table("empresas")
    op.drop_index(op.f("ix_diarios_data"), table_name="diarios")
    op.drop_table("diarios")
    op.execute("DROP FUNCTION texto_de_busca(text)")
