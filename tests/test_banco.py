from datetime import date
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import String, func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from contratos_obras import cli
from contratos_obras.banco.busca import buscar
from contratos_obras.banco.carga import TABELAS, carregar, esvaziar
from contratos_obras.banco.conexao import configurar_alembic, criar_motor
from contratos_obras.banco.modelos import Aditivo, Contrato, Diario, Empresa, Orgao
from contratos_obras.coleta import querido_diario as qd

CONTRATO = (
    "Partes: MUNICÍPIO DE CURITIBA. {empresa}. Objeto: Contrato nº {numero} de {assunto}. "
    "Data de Assinatura: 04.08.2026. Valor Global: Até R$ 1.000,50. "
)
ADITIVO = (
    "Partes: MUNICÍPIO DE CURITIBA. {empresa}. Objeto: Aditivo nº {numero} ao Contrato de "
    "prestação de serviços celebrado em 01.02.2026. Prorrogação de prazo de vigência. "
    "Data de Assinatura: 04.09.2026. Valor Global: R$ 2.000,00. "
)


def contrato(numero="100", empresa="ACME LTDA", assunto="execução de obra de pavimentação"):
    return CONTRATO.format(numero=numero, empresa=empresa, assunto=assunto)


def aditivo(numero="100/01", empresa="ACME LTDA"):
    return ADITIVO.format(numero=numero, empresa=empresa)


@pytest.fixture
def carregar_textos(sessao, tmp_path):
    """Carrega um diário por dia, a partir de 1º de agosto de 2026."""

    def carregar_textos(*textos):
        diarios = []
        for dia, conteudo in enumerate(textos, start=1):
            diario = qd.Diario(f"2026-08-{dia:02}", f"http://x/{dia}.pdf", f"http://x/{dia}.txt")
            (tmp_path / diario.arquivo).write_text(conteudo, encoding="utf-8")
            diarios.append(diario)
        return carregar(sessao, diarios, tmp_path)

    return carregar_textos


def contar(sessao, tabela):
    return sessao.scalar(select(func.count()).select_from(tabela))


def test_migrations_criam_exatamente_os_modelos(motor):
    with motor.begin() as conexao:
        command.check(configurar_alembic(conexao))  # levanta erro se sobrar diferença


def test_migrations_podem_ser_desfeitas(motor):
    with motor.begin() as conexao:
        command.downgrade(configurar_alembic(conexao), "base")
        assert inspect(conexao).get_table_names() == ["alembic_version"]
        command.upgrade(configurar_alembic(conexao), "head")
        assert len(inspect(conexao).get_table_names()) == len(TABELAS) + 1


def test_carga_guarda_os_campos_e_o_link_do_diario(sessao, carregar_textos):
    carregar_textos(contrato())

    salvo = sessao.scalars(select(Contrato)).one()
    assert salvo.diario.data == date(2026, 8, 1)
    assert salvo.diario.url_pdf == "http://x/1.pdf"
    assert salvo.orgao.nome == "Município de Curitiba"
    assert salvo.empresa.nome == "ACME LTDA"
    assert salvo.numero == "100"
    assert salvo.valor == Decimal("1000.50")
    assert salvo.valor_e_teto is True
    assert salvo.data_assinatura == date(2026, 8, 4)
    assert salvo.categoria is None


def test_segunda_carga_nao_insere_nada(sessao, carregar_textos):
    textos = (contrato() + contrato("101", "BETA S/A"), aditivo())
    primeira = carregar_textos(*textos)
    assert primeira.inseridos == {
        "diarios": 2,
        "orgaos": 1,
        "empresas": 2,
        "contratos": 2,
        "aditivos": 1,
    }

    segunda = carregar_textos(*textos)

    assert not segunda.inseridos
    assert segunda.ligacoes_alteradas == 0


def test_mesmo_extrato_em_dois_diarios_entra_uma_vez(sessao, carregar_textos):
    carregar_textos(contrato(), contrato())

    assert contar(sessao, Diario) == 2
    assert sessao.scalars(select(Contrato)).one().diario.data == date(2026, 8, 1)


def test_banco_recusa_digest_repetido(sessao, carregar_textos):
    carregar_textos(contrato())
    salvo = sessao.scalars(select(Contrato)).one()

    sessao.add(Contrato(digest=salvo.digest, diario_id=salvo.diario_id, valor_e_teto=False))
    with pytest.raises(IntegrityError, match="uq_contratos_digest"):
        sessao.flush()


def test_banco_recusa_empresa_repetida_mesmo_sem_cnpj(sessao):
    sessao.add_all([Empresa(nome="Acme", chave="ACME"), Empresa(nome="ACME", chave="ACME")])
    with pytest.raises(IntegrityError, match="uq_empresas_chave"):
        sessao.flush()


def test_banco_recusa_categoria_sem_autor(sessao, carregar_textos):
    carregar_textos(contrato())
    sessao.scalars(select(Contrato)).one().categoria = "obra_nova"
    with pytest.raises(IntegrityError, match="classificacao_completa"):
        sessao.flush()


def test_grafias_do_orgao_viram_um_so(sessao, carregar_textos):
    com_secretaria = contrato("101").replace(
        "CURITIBA.", "CURITIBA através da SECRETARIA MUNICIPAL DA SAÚDE."
    )
    carregar_textos(contrato() + com_secretaria)

    assert contar(sessao, Orgao) == 1
    publicados = set(sessao.scalars(select(Contrato.orgao_publicado)))
    assert "MUNICÍPIO DE CURITIBA através da SECRETARIA MUNICIPAL DA SAÚDE" in publicados


def test_pessoa_fisica_e_cpf_ficam_de_fora(sessao, carregar_textos):
    gestor = "obras, com o gestor Fulano de Tal, CPF nº 111.222.333-44"
    resultado = carregar_textos(contrato(assunto=gestor) + contrato("101", "FULANO DE TAL"))

    assert resultado.pessoa_fisica == 1
    objeto = sessao.scalars(select(Contrato)).one().objeto
    assert "111.222" not in objeto
    assert "[CPF omitido]" in objeto


def test_aditivo_liga_mesmo_publicado_antes_do_contrato(sessao, carregar_textos):
    carregar_textos(aditivo(), contrato())

    salvo = sessao.scalars(select(Aditivo)).one()
    assert salvo.contrato.numero == "100"
    assert salvo.contrato.aditivos == [salvo]
    assert (salvo.documento, salvo.tipo) == ("aditivo", "prazo")


def test_aditivo_sem_contrato_na_base_fica_sem_ligacao(sessao, carregar_textos):
    carregar_textos(contrato(), aditivo("999/01"))

    salvo = sessao.scalars(select(Aditivo)).one()
    assert salvo.contrato is None
    assert salvo.contrato_original == "999"


def test_mesmo_numero_com_outra_empresa_nao_liga(sessao, carregar_textos):
    # o contrato 747 existe no Fundo da Saúde e no de Abastecimento
    carregar_textos(contrato("747", "GAMA ALIMENTOS LTDA"), aditivo("747/21", "HOSPITAL DELTA"))

    assert sessao.scalars(select(Aditivo)).one().contrato is None


def test_aditivo_passa_para_a_publicacao_mais_recente(sessao, carregar_textos):
    carregar_textos(contrato(), aditivo())
    antigo = sessao.scalars(select(Aditivo)).one().contrato_id

    resultado = carregar_textos(contrato(), aditivo(), contrato(assunto="obra corrigida"))

    assert resultado.ligacoes_alteradas == 1
    assert sessao.scalars(select(Aditivo)).one().contrato_id != antigo


@pytest.mark.parametrize(
    ("segunda", "valor_que_vale"),
    [
        (contrato().replace("1.000,50", "9.000,00"), Decimal("9000.00")),
        # saiu cortado antes do valor: continua valendo o que tem valor
        (contrato().split(" Valor Global")[0], Decimal("1000.50")),
    ],
)
def test_republicacao_deixa_um_contrato_so_valendo(
    sessao, carregar_textos, segunda, valor_que_vale
):
    carregar_textos(contrato(), segunda, aditivo())

    vigente = sessao.scalars(select(Contrato).where(Contrato.substituido_por_id.is_(None))).one()
    antigo = sessao.scalars(select(Contrato).where(Contrato.substituido_por_id.is_not(None))).one()
    assert vigente.valor == valor_que_vale
    assert antigo.substituido_por_id == vigente.id
    assert sessao.scalars(select(Aditivo)).one().contrato_id == vigente.id


def test_mesmo_numero_com_outro_objeto_nao_e_republicacao(sessao, carregar_textos):
    carregar_textos(contrato(assunto="obra, lote 1"), contrato(assunto="obra, lote 2"))
    assert set(sessao.scalars(select(Contrato.substituido_por_id))) == {None}


def test_reajuste_sem_tipo_nao_vira_contrato(sessao, carregar_textos):
    reajuste = contrato().replace("Contrato nº 100 de", "Reajuste do Contrato nº 100 de")
    carregar_textos(reajuste)

    assert contar(sessao, Contrato) == 0
    salvo = sessao.scalars(select(Aditivo)).one()
    assert (salvo.documento, salvo.tipo, salvo.contrato_original) == (None, "valor", "100")


@pytest.mark.parametrize(
    ("singular", "plural"),
    [
        ("obra", "obras"),
        ("rua", "ruas"),
        ("imóvel", "imóveis"),
        ("construção", "construções"),
        ("municipal", "municipais"),
        ("praça", "praças"),
        ("ponte", "pontes"),
    ],
)
def test_busca_junta_singular_e_plural(sessao, singular, plural):
    def radical(palavra):
        return sessao.scalar(
            select(func.to_tsvector("portuguese", func.texto_de_busca(palavra)).cast(String))
        )

    assert radical(singular) == radical(plural) == radical(plural.upper())


@pytest.mark.parametrize(
    "termo", ["pavimentação", "pavimentacao", "PAVIMENTAÇÕES", "pavimentacoes", "obras", "obra"]
)
def test_busca_ignora_acento_caixa_e_plural(sessao, carregar_textos, termo):
    carregar_textos(contrato() + contrato("101", assunto="fornecimento de merenda"))

    assert [c.numero for c in sessao.scalars(buscar(termo))] == ["100"]


def test_busca_aceita_frase_exclusao_e_texto_quebrado(sessao, carregar_textos):
    carregar_textos(contrato() + contrato("101", assunto="reforma e pavimentação"))

    def numeros(termo):
        return {c.numero for c in sessao.scalars(buscar(termo))}

    assert numeros('"obra de pavimentação"') == {"100"}
    assert numeros("pavimentação -reforma") == {"100"}
    assert numeros("obra or reforma") == {"100", "101"}
    assert numeros("' & ( !") == set()


def test_busca_usa_o_indice(sessao):
    # com a tabela vazia o Postgres prefere ler tudo; desligar isso mostra se o índice serve
    sessao.execute(text("SET LOCAL enable_seqscan = off"))
    plano = "\n".join(
        sessao.scalars(
            text(
                "EXPLAIN SELECT id FROM contratos "
                "WHERE busca @@ websearch_to_tsquery('portuguese', 'obra')"
            )
        )
    )

    assert "ix_contratos_busca" in plano


def test_esvaziar_apaga_tudo(sessao, carregar_textos):
    carregar_textos(contrato(), aditivo())
    esvaziar(sessao)
    assert [contar(sessao, tabela) for tabela in TABELAS] == [0] * len(TABELAS)


@pytest.mark.parametrize("prefixo", ["postgres://", "postgresql://", "postgresql+psycopg://"])
def test_aceita_o_endereco_das_hospedagens(prefixo):
    url = criar_motor(f"{prefixo}u:s@servidor/banco?sslmode=require").url
    assert url.drivername == "postgresql+psycopg"
    assert url.query == {"sslmode": "require"}


def test_comandos_carregar_e_buscar(url_de_teste, motor, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", url_de_teste)
    dados = ["--dados", str(tmp_path)]
    assert cli.main([*dados, "carregar"]) == 1
    assert "rode antes o comando coletar" in capsys.readouterr().err

    diario = qd.Diario("2026-08-01", "http://x/1.pdf", "http://x/1.txt")
    ausente = qd.Diario("2026-08-02", "http://x/2.pdf", "http://x/2.txt")
    qd.salvar_lista([diario], tmp_path / "diarios.json")
    (tmp_path / "textos").mkdir()
    (tmp_path / "textos" / diario.arquivo).write_text(contrato() + aditivo(), encoding="utf-8")
    try:
        assert cli.main([*dados, "carregar"]) == 0
        saida = capsys.readouterr().out
        assert "| contratos | 1 | 1 |" in saida
        assert "ligados a um contrato da base: 1" in saida

        assert cli.main([*dados, "carregar"]) == 0
        assert "| contratos | 0 | 1 |" in capsys.readouterr().out

        assert cli.main([*dados, "carregar", "--refazer"]) == 0
        assert "| contratos | 1 | 1 |" in capsys.readouterr().out

        assert cli.main(["buscar", "pavimentacao"]) == 0
        assert "1 contratos com 'pavimentacao'" in capsys.readouterr().out

        qd.salvar_lista([diario, ausente], tmp_path / "diarios.json")
        assert cli.main([*dados, "carregar"]) == 1
        assert "sem o texto do diário de 2026-08-02" in capsys.readouterr().err
    finally:  # o comando confirma a transação, então a limpeza é à mão
        with motor.begin() as conexao:
            esvaziar(conexao)


def test_banco_fora_do_ar_explica_o_que_fazer(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:s@127.0.0.1:1/x")
    assert cli.main(["buscar", "obra"]) == 1
    assert "docker compose up" in capsys.readouterr().err
