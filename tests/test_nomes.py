import pytest

from contratos_obras.banco.nomes import chave_do_numero, mesma_empresa, nome_do_orgao, sem_cpf


@pytest.mark.parametrize(
    ("publicado", "nome"),
    [
        ("MUNICÍPIO DE CURITIBA, por meio da SECRETARIA X", "Município de Curitiba"),
        ("INSTITUTO CURITIBA DE SAÚIDE - ICS", "Instituto Curitiba de Saúde (ICS)"),
        ("Fundação de Ação Social – FAS", "Fundação de Ação Social (FAS)"),
        ("Órgão Novo", "Órgão Novo"),
    ],
)
def test_nome_do_orgao(publicado, nome):
    assert nome_do_orgao(publicado) == nome


@pytest.mark.parametrize(
    ("um", "outro"), [("1.182/2024", "1182/2024"), ("030/2026", "30/2026"), ("393-1", "393/1")]
)
def test_numeros_iguais_escritos_de_outro_jeito(um, outro):
    assert chave_do_numero(um) == chave_do_numero(outro)


@pytest.mark.parametrize(
    ("um", "outro", "mesma"),
    [
        ("Wolter Kluwer Brasil Tecnologia Ltda", "Wolters Kluwer Brasil Tecnologia Ltda", True),
        ("4ID Médicos Associados", "4ID MÉDICOS AS-SOCIADOS", True),
        ("PANIFICADORA DOCE PÃO LTDA", "PANIFICADORA DOCE PÃO LTDA – ME", True),
        ("LIGGA TELECOMUNICAÇÕES S/A e LIGGA SERVIÇOS", "LIGGA TELECOMUNICAÇÕES S.A.", True),
        ("PLANSERVICE SERVIÇOS EIRELI", "DENTAL MED SUL LTDA", False),
        ("LTDA", "ACME LTDA", False),
    ],
)
def test_mesma_empresa(um, outro, mesma):
    assert mesma_empresa(um, outro) is mesma


def test_sem_cpf_nao_mexe_em_outros_numeros():
    assert (
        sem_cpf("CPF 111.222.333-44 e CPF 11122233344") == "CPF [CPF omitido] e CPF [CPF omitido]"
    )
    texto = "Processo 01-194766/2026, CNPJ 11.222.333/0001-81, R$ 111.222.333,44"
    assert sem_cpf(texto) == texto
