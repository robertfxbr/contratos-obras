from datetime import date
from decimal import Decimal

import pytest

from contratos_obras.extracao.campos import (
    extrair,
    extrair_data_assinatura,
    extrair_modalidade,
    extrair_objeto,
    extrair_processo,
    extrair_tipo,
    extrair_tipo_de_alteracao,
    extrair_valor,
)
from contratos_obras.extracao.fatiar import Bloco


def test_extrato_completo():
    extrato = extrair(
        Bloco(
            "Partes: MUNICÍPIO DE CURITIBA. ACME CONSTRUTORA LTDA. Objeto: Contrato nº 28426 de "
            "empreitada de obras de drenagem. Concorrência Eletrônica nº CE/031/2026-SMOP/OPO. "
            "Data de Assinatura: 03.12.2026. Prazo: vigência: Será de 12 meses. "
            "Valor Global: Até R$ 1.234.567,89. Processo: 01-194766/2026-PMC."
        )
    )

    assert extrato.objeto.startswith("Contrato nº 28426 de empreitada")
    assert extrato.objeto.endswith("SMOP/OPO.")
    assert (extrato.tipo, extrato.numero, extrato.contrato_original) == ("contrato", "28426", None)
    assert (extrato.orgao, extrato.contratada) == ("MUNICÍPIO DE CURITIBA", "ACME CONSTRUTORA LTDA")
    assert (extrato.modalidade, extrato.numero_modalidade) == ("concorrencia", "031/2026")
    assert extrato.data_assinatura == date(2026, 12, 3)
    assert (extrato.valor, extrato.valor_e_teto) == (Decimal("1234567.89"), True)
    assert extrato.processo == "01-194766/2026-PMC"
    assert not extrato.pessoa_fisica


def test_campo_que_o_diario_nao_publica_fica_vazio():
    extrato = extrair(Bloco("Partes: CÂMARA MUNICIPAL DE CURITIBA e ACME LTDA. Objeto: Reforma."))

    assert extrato.objeto == "Reforma."
    vazios = ("numero", "contrato_original", "cnpj", "modalidade", "numero_modalidade")
    vazios += ("processo", "data_assinatura", "valor")
    assert [getattr(extrato, campo) for campo in vazios] == [None] * len(vazios)
    assert not extrato.valor_e_teto


def test_texto_sem_objeto():
    assert extrair_objeto("Partes: A e B.") is None
    assert extrair_tipo("", None) is None


@pytest.mark.parametrize(
    ("cabecalho", "objeto", "tipo"),
    [
        ("", "Contrato nº 1 de aquisição de aditivo para concreto", "contrato"),
        ("", "Aditivo nº 26616/01 ao Termo de fomento celebrado em 2025", "aditivo"),
        ("Contrato nº 36/2025 - 1ª Alteração Contratual", "REAJUSTE de 4,57%", "aditivo"),
        ("", "Prorrogação da vigência contratual por 12 meses", "aditivo"),
        ("", "Primeiro Termo de apostilamento ao Contrato nº 43/2026", "apostilamento"),
        ("", "Rescisão amigável do Contrato Administrativo nº 43/2022", "rescisao"),
        ("", "Termo nº 27827 de Fomento a fim de destinar recurso", "termo_de_fomento"),
        ("", "Formalizar Termo de Colaboração entre as partes", "termo_de_colaboracao"),
        ("", "Convênio nº 10 para execução do plano", "outro"),
        # é mudança em contrato que já existe, e o diário não diz de que tipo
        ("", "REAJUSTE, com base na variação do IPCA", None),
        ("", "Supressão quantitativa do objeto contratual", None),
    ],
)
def test_tipo(cabecalho, objeto, tipo):
    assert extrair_tipo(cabecalho, objeto) == tipo


@pytest.mark.parametrize(
    ("texto", "cabecalho", "numero", "original"),
    [
        ("Objeto: Aditivo nº 26616/01 ao Contrato celebrado em 2025.", "", "26616/01", "26616"),
        (
            "Objeto: Quarto Termo Aditivo ao Contrato Administrativo nº 34/2024.",
            "",
            None,
            "34/2024",
        ),
        ("Objeto: Terceiro Termo Aditivo ao C.A. 068/2023.", "", None, "068/2023"),
        ("Objeto: Projeto.", "Aditivo nº 08/2026 Contrato nº 431/2023", "08/2026", "431/2023"),
        (
            "Objeto: Reajuste.",
            "EXTRATO DE ADITIVO DO TERMO DE COLABORAÇÃO Nº 328/01",
            "328/01",
            "328",
        ),
        ("Objeto: O presente Termo Aditivo prorroga. CONTRATO: nº 293/5", "", "293/5", "293"),
        ("Objeto: Elevadores.", "EXTRATO DO CONTRATO FUC Nº. 678/2026", "678/2026", None),
        ("CONTRATO: Nº 434 – COHAB-CT. OBJETO: Assessoramento.", "", "434", None),
        ("Objeto: Acolhimento.", "EXTRATO DE CONTRATO – Nº 371/FMAS", "371", None),
        ("Objeto: Climatização.", "EXTRATO DE TERMO DE CONTRATO – 7065. Protocolo", "7065", None),
        ("Objeto: Limpeza.", "EXTRATO DE TERMO DE CONTRATO – 212/05 Protocolo", "212/05", None),
        ("Objeto: Reajuste do Contrato nº 140/2024.", "", None, "140/2024"),
        (
            "Objeto: Reajuste.",
            "EXTRATO DO TERMO DE APOSTILAMENTO N.º 04 AO CONTRATO FUC N.º 490/2023",
            "04",
            "490/2023",
        ),
        (
            "Objeto: Termo Aditivo de prazo.",
            "TERMO DE CONTRATO – 113/06 Protocolo",
            "113/06",
            "113",
        ),
    ],
)
def test_numeros(texto, cabecalho, numero, original):
    extrato = extrair(Bloco(texto, cabecalho))

    assert (extrato.numero, extrato.contrato_original) == (numero, original)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Data de Assinatura: 04.08.2026.", date(2026, 8, 4)),
        ("Data da assinatura: 4/8/2026", date(2026, 8, 4)),
        ("Data de Assisntura: 11.12.2026.", date(2026, 12, 11)),
        ("ASSINATURA : 11 de Novembro de 2026.", date(2026, 11, 11)),
        (
            "Assinatura: Aos vinte e sete dias do mês de novembro "
            "do ano de dois mil e vinte e seis.",
            date(2026, 11, 27),
        ),
        ("Assinatura: Ao terceiro dia de dezembro de dois mil e vinte e seis.", date(2026, 12, 3)),
        ("Data: 09/12/2026", None),
        ("Curitiba, 6 de agosto de 2026.", None),
        ("Contrato celebrado em 05.06.2025.", None),
        ("Data de Assinatura: 31.02.2026.", None),
        ("Assinatura: Aos tantos dias do mês de novembro do ano de dois mil e vinte e seis.", None),
    ],
)
def test_data_de_assinatura(texto, esperado):
    assert extrair_data_assinatura(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "valor", "teto"),
    [
        ("Valor Global: R$ 32.220,50 (trinta e dois mil)", "32220.50", False),
        ("Valor Mensal: Até R$ 100,00 Valor Global: Até R$ 1.200,00.", "1200.00", True),
        ("Valor Global: Até 1.201.727,04.", "1201727.04", True),
        ("VALOR GLOBAL: 10.788.956,17 (dez milhões)", "10788956.17", False),
        ("Valor Global: passa de R$ 523.000,00 para até R$ 547.214,90.", "547214.90", True),
        ("Objeto: plano no valor total de até R$ 50.000,00.", "50000.00", True),
        ("Valor: R$ 10,00. Valor Global: R$ 120,00.", "120.00", False),
        ("Valor Mensal: R$ 100,00.", None, False),
        ("Valor do Ajuste: -R$ 223.419,24.", None, False),
        ("Valor: o contrato sofre reajuste de R$ 6.712,60.", None, False),
        ("Valor total: Comodato.", None, False),
        ("Valor Global: R$ 0,00.", None, False),
        ("Valor global estimado: Até R$ 486.408,00, conforme uso.", "486408.00", True),
        ("Valor Global Máximo: de R$ 22.973.999,40.", "22973999.40", False),
        ("Valor Mensal: R$ 1,00. Valor Global do Aditivo: Até R$ 1.600,73.", "1600.73", True),
        (
            "Valor Global do Aditivo: R$ 300,00. Valor Global do Contrato: Até R$ 900,00.",
            "900.00",
            True,
        ),
        ("Valor: Mensal de até R$ 10,00 e o valor global de até R$ 120,00.", "120.00", True),
        (
            "Valor: O valor mensal passa de R$ 9,00 para R$ 10,00 e o valor global passa de "
            "R$ 108,00 para até R$ 120,00.",
            "120.00",
            True,
        ),
        ("Valor: O pagamento mensal será de R$ 10,00 e o global de R$ 120,00.", "120.00", False),
        ("Valor: O valor mensal do aluguel é de R$ 10,00.", None, False),
        (
            "Valor: O preço global estimativo totaliza o valor de R$ 120,00, sendo R$ 10,00 "
            "o valor mensal.",
            "120.00",
            False,
        ),
        ("Valor: R$ 120,00 para o atendimento mensal de 13 pessoas.", "120.00", False),
        ("Valor: R$ 10,00 ao mês, pelo valor mensal, e valor anual em R$ 120,00.", "120.00", False),
        (
            "Valor: totaliza R$ 57,00, sendo R$ 7,00 o valor anual em parcelas de R$ 1,00.",
            "57.00",
            False,
        ),
    ],
)
def test_valor(texto, valor, teto):
    assert extrair_valor(texto) == (Decimal(valor) if valor else None, teto)


@pytest.mark.parametrize(
    ("texto", "cabecalho", "esperado"),
    [
        ("Pregão Eletrônico nº 49/2026 – SMSAN.", "", ("pregao", "49/2026")),
        ("Chamanento Público nº 04/2023.", "", ("chamamento_publico", "04/2023")),
        ("reforma. CE/001/2026 – SMOP/OPE", "", ("concorrencia", "001/2026")),
        ("Objeto: chá.", "Dispensa de Licitação nº 1041/2026", ("dispensa", "1041/2026")),
        ("médicos do credenciamento firmado com a empresa", "", (None, None)),
    ],
)
def test_modalidade_exige_numero(texto, cabecalho, esperado):
    assert extrair_modalidade(Bloco(texto, cabecalho)) == esperado


@pytest.mark.parametrize(
    ("texto", "cabecalho", "esperado"),
    [
        ("Processo: 01-194766/2026-PMC.", "", "01-194766/2026-PMC"),
        ("Processo: 01-28063/2025-PMC.", "", "01-28063/2025-PMC"),
        ("Processo: 01250735/2026-PMC.", "", "01250735/2026-PMC"),
        ("Objeto: chá.", "Protocolo: 35-000443/2025", "35-000443/2025"),
        ("Objeto: chá. Dotação: 27001.23122.0008", "", None),
    ],
)
def test_processo_sai_como_foi_publicado(texto, cabecalho, esperado):
    assert extrair_processo(Bloco(texto, cabecalho)) == esperado


@pytest.mark.parametrize("tipo", ["aditivo", "apostilamento"])
def test_tipo_pelo_rotulo_do_valor(tipo):
    """O Instituto de Turismo só diz que é aditivo no rótulo do valor."""
    bloco = Bloco(
        f"Objeto: REAJUSTE pelo IPCA. Valor Total do {tipo}: R$ 2,00. Valor Global: R$ 9,00."
    )

    assert (extrair(bloco).tipo, extrair(bloco).valor) == (tipo, Decimal("9.00"))


@pytest.mark.parametrize(
    ("objeto", "tipo"),
    [
        (
            "1.1 PRORROGAÇÃO DO PRAZO DE VIGÊNCIA, por mais 12 meses, do Contrato nº 8/2023",
            "aditivo",
        ),
        ("Prorrogado o prazo de vigência do Contrato nº 140/2023", "aditivo"),
        ("Locação de servidor por 4 meses, podendo ser prorrogado por igual período", "contrato"),
        ("EXTINÇÃO UNILATERAL do Contrato Administrativo nº 014/2026", "rescisao"),
        ("As partes resolvem rescindir amigavelmente o Contrato nº 478/2023", "rescisao"),
        ("Instalação de sistema de extinção de incêndio", "contrato"),
        ("Adirtivo nº 1077/02 FMS ao Contrato de prestação de serviços", "aditivo"),
        ("O presente aditamento tem por objeto prorrogar o prazo", "aditivo"),
        ("Termo de Extição Unilateral ao Contrato nº 1190", "rescisao"),
        ("Fica rescindido de comum acordo o Contrato nº 084", "rescisao"),
        ("Fornecimento de adesivo para piso", "contrato"),
        ("Fica apostilado ao Contrato nº 254/2023", "apostilamento"),
        (
            f"Prestação de serviços {'de hotelaria ' * 15}. O objeto do presente apostilamento é x",
            "apostilamento",
        ),
        ("Termo de Ajustes de Contas ao Contrato nº 24249", None),
    ],
)
def test_mudanca_de_contrato_antigo_nao_vira_contrato_novo(objeto, tipo):
    assert extrair_tipo("", objeto) == tipo


def test_acerto_de_contas_nao_herda_numero_de_outro_ato():
    extrato = extrair(
        Bloco(
            "Partes: MUNICÍPIO DE CURITIBA. ACME S/A. Objeto: Termo Indenizatório ao Contrato nº "
            "26368, retificando valores dos Termos Aditivos nº 26368/02 e 26368/03."
        )
    )
    assert (extrato.tipo, extrato.numero, extrato.contrato_original) == (None, None, "26368")


@pytest.mark.parametrize(
    ("texto", "tipo"),
    [
        ("Prorrogação de prazo de vigência. Valor Global: R$ 10,00", "prazo"),
        ("Aditivo de renovação de prazo ao contrato", "prazo"),
        ("Ajustes de valores. Prazo: vigência: 12 meses", "valor"),
        ("Prorrogação de prazo e ajustes de valores", "prazo_e_valor"),
        ("Designação de novos responsáveis pela gestão", "outro"),
    ],
)
def test_tipo_de_alteracao(texto, tipo):
    assert extrair_tipo_de_alteracao(texto) == tipo
