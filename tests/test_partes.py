import pytest

from contratos_obras.extracao.cnpj import normalizar_cnpj
from contratos_obras.extracao.partes import Partes, separar_partes

PREFEITURA = "MUNICÍPIO DE CURITIBA"


@pytest.mark.parametrize(
    ("texto", "orgao", "contratada"),
    [
        (f"Partes: {PREFEITURA}. ACME LTDA. Objeto: x", PREFEITURA, "ACME LTDA"),
        (f"Partes: {PREFEITURA} ACME LTDA. Objeto: x", PREFEITURA, "ACME LTDA"),
        (
            f"Partes: {PREFEITURA} através da SECRETARIA MUNICIPAL DA EDUCAÇÃO. "
            "ORGANIZAÇÃO DA SOCIEDADE CIVIL – INSTITUTO ACME. Objeto: x",
            f"{PREFEITURA} através da SECRETARIA MUNICIPAL DA EDUCAÇÃO",
            "INSTITUTO ACME",
        ),
        (
            "Partes: Fundação Estatal de Atenção à Saúde – FEAS e a empresa Acme Ltda. Objeto: x",
            "Fundação Estatal de Atenção à Saúde – FEAS",
            "Acme Ltda",
        ),
        (
            f"PARTES: {PREFEITURA}, a COMPANHIA DE HABITAÇÃO, como gestora do fundo e a empresa "
            "ACME LTDA. PRAZOS: x",
            PREFEITURA,
            "ACME LTDA",
        ),
        (
            f"Partes: {PREFEITURA} e a COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA - COHAB-CT. "
            "ACME CONSTRUÇÕES LTDA. Objeto: x",
            f"{PREFEITURA} e a COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA - COHAB-CT",
            "ACME CONSTRUÇÕES LTDA",
        ),
        (
            f"Partes: {PREFEITURA}. COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA - COHAB-CT. "
            "Objeto: x",
            PREFEITURA,
            "COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA - COHAB-CT",
        ),
        (
            "Partes: FUNDAÇÃO DE AÇÃO SOCIAL – FAS e de outro lado a empresa ACME LTDA. Objeto: x",
            "FUNDAÇÃO DE AÇÃO SOCIAL – FAS",
            "ACME LTDA",
        ),
        (
            "Contratante: URBS – URBANIZAÇÃO DE CURITIBA S.A. na qualidade de administradora. "
            "Contratada: ACME LTDA. Objeto: x",
            "URBS – URBANIZAÇÃO DE CURITIBA S.A",
            "ACME LTDA",
        ),
        (
            "Contratante: Órgão Novo. Contratada: ACME LTDA. Objeto: x",
            "Órgão Novo",
            "ACME LTDA",
        ),
    ],
)
def test_separa_orgao_e_contratada(texto, orgao, contratada):
    partes = separar_partes(texto)

    assert (partes.orgao, partes.contratada) == (orgao, contratada)


def test_orgao_desconhecido_deixa_tudo_vazio():
    """Sem reconhecer o órgão não dá para saber onde um nome acaba e o outro começa."""
    vazio = Partes(None, None, None, False)

    assert separar_partes("Partes: ÓRGÃO NOVO ACME LTDA Objeto: x") == vazio
    assert separar_partes("texto sem rótulo") == vazio


def test_cnpj_do_orgao_nao_vira_cnpj_da_contratada():
    partes = separar_partes(
        "Partes: INSTITUTO CURITIBA DE SAÚDE - ICS, inscrito no CNPJ sob nº 03.518.900/0001-13 "
        "e a empresa ACME LTDA inscrita no CNPJ sob nº 11.222.333/0001-81. Objeto: x"
    )

    assert (partes.contratada, partes.cnpj) == ("ACME LTDA", "11222333000181")


def test_cnpj_so_passa_com_digito_verificador_certo():
    assert normalizar_cnpj("CNPJ 11.222.333/0001-81") == "11222333000181"
    assert normalizar_cnpj("CNPJ 11.222.333/0001-82") is None
    assert normalizar_cnpj("CNPJ 11.111.111/1111-11") is None
    assert normalizar_cnpj("sem número") is None


@pytest.mark.parametrize(
    ("nome", "pessoa"),
    [
        ("FULANO DE TAL", True),
        ("FULANO DE TAL, SICRANA DE TAL e BELTRANO DE TAL", True),
        ("FULANO DE TAL REFRIGERAÇÃO", False),
        ("PARANÁ EVENTOSLTDA", False),
        ("CRUZ VERMELHA", False),
        ("ACME", False),
        ("ACME 3000 X", False),
    ],
)
def test_pessoa_fisica(nome, pessoa):
    assert separar_partes(f"Partes: {PREFEITURA}. {nome}. Objeto: x").pessoa_fisica is pessoa


def test_quem_tem_cnpj_nao_e_tratado_como_pessoa_fisica():
    texto = f"Partes: {PREFEITURA}. FULANO DE TAL - CNPJ 11.222.333/0001-81 Objeto: x"

    assert not separar_partes(texto).pessoa_fisica


@pytest.mark.parametrize(
    ("depois_do_orgao", "contratada"),
    [
        ("ACME LTDA. CÂMARA MUNICIPAL DE CURITIBA - CMC", "ACME LTDA"),
        ("ACME LTDA CÂMARA MUNICIPAL DE CURITIBA - CMC", "ACME LTDA"),
        ("ACME LTDA. Torna público o contrato 18/2026", "ACME LTDA"),
        ("ACME LTDA. VALOR TOTAL DA TAXA: R$ 1,00", "ACME LTDA"),
    ],
)
def test_titulo_do_ato_vizinho_sai_do_nome(depois_do_orgao, contratada):
    partes = separar_partes(f"Partes: {PREFEITURA}. {depois_do_orgao}. Objeto: x")
    assert partes.contratada == contratada
