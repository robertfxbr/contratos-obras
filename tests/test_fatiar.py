from contratos_obras.extracao.fatiar import fatiar, limpar

CABECALHO = "DIÁRIO OFICIAL ELETRÔNICO ATOS DO MUNICÍPIO DE CURITIBA Nº 145 - ANO XV, Página 3 "
PRIMEIRO = (
    "Partes: MUNICÍPIO DE CURITIBA. ACME LTDA. Objeto: Contrato nº 1 de empreitada de obras. "
    "Valor Global: R$ 10,00. Processo: 01-1/2026-PMC. "
)
SEGUNDO = (
    "Partes: MUNICÍPIO DE CURITIBA. BETA LTDA. Objeto: Contrato nº 2 para aquisição de chá. "
    "Valor Global: R$ 20,00. Processo: 01-2/2026-PMC."
)
COHAB = (
    "AVISO DE PUBLICAÇÃO Nº 75 A COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA – COHAB-CT, conforme "
    "Protocolo: 01-000001/2026, RESOLVE TORNAR público os extratos de Contrato. {extratos}"
    "Companhia de Habitação Popular de Curitiba, 13 de novembro de 2026. Fulano : Diretor "
)


def textos(diario: str) -> list[str]:
    return [bloco.texto for bloco in fatiar(diario)]


def test_separa_um_bloco_por_extrato():
    assert textos(PRIMEIRO + SEGUNDO) == [PRIMEIRO.strip(), SEGUNDO]


def test_a_palavra_extrato_encerra_o_bloco_anterior():
    assert textos(PRIMEIRO + "EXTRATO DE ATA sem relação") == [PRIMEIRO.strip()]


def test_remove_o_cabecalho_da_pagina():
    assert limpar(PRIMEIRO + CABECALHO + SEGUNDO) == limpar(PRIMEIRO + SEGUNDO)


def test_assinatura_do_ato_fica_fora_do_bloco():
    """Ela traz a data de publicação e o nome de quem assina, que não são dados do contrato."""
    assinatura = "Procuradoria Geral do Município, 6 de agosto de 2026. Fulana : Gestora "

    assert textos(PRIMEIRO + assinatura + SEGUNDO) == [PRIMEIRO.strip(), SEGUNDO]


def test_errata_fica_fora_do_bloco():
    errata = "ERRATA Onde se lê: Objeto: Contrato nº 9. Leia-se: Objeto: Contrato nº 8."

    assert textos(PRIMEIRO + errata) == [PRIMEIRO.strip()]


def test_ignora_trecho_curto():
    assert fatiar("Partes: A e B. Objeto: x.") == []


def test_ignora_ata_de_registro_de_precos():
    ata = "assinada pelas partes: Diretor ACME LTDA Contratada Ata nº 1. Objeto: compra de soro. "
    itens = "Partes: MUNICÍPIO DE CURITIBA EMPRESA: ACME Item 1: ESTEIRA Valor: R$ 1,00 OBJETO: x. "

    assert fatiar(ata * 2 + itens * 2) == []


def test_urbs_usa_contratante_e_contratada():
    urbs = (
        "Contratante: URBS – URBANIZAÇÃO DE CURITIBA S.A. Contratada: ACME LTDA. "
        "Objeto: Serviços comuns de engenharia. Valor: R$ 10,00. "
    )
    bloco = fatiar("EXTRATO DO CONTRATO URBS Nº. 972/2026 " + urbs + "EXTRATO DE ATA")[0]

    assert bloco.texto == urbs.strip()
    assert bloco.cabecalho == "EXTRATO DO CONTRATO URBS Nº. 972/2026"


def test_camara_escreve_os_rotulos_em_maiusculas():
    camara = "PARTES: CÂMARA MUNICIPAL DE CURITIBA e ACME LTDA. OBJETO: Reforma da sede. "
    diario = "constantes abaixo. EXTRATO DE CONTRATO 2026 – Contrato nº 36/2025 " + camara
    bloco = fatiar(diario + "VALOR: R$ 6.000,00.")[0]

    assert bloco.cabecalho == "EXTRATO DE CONTRATO 2026 – Contrato nº 36/2025"


def test_cohab_poe_o_objeto_antes_das_partes():
    um = (
        "CONTRATO: Nº 431. OBJETO: Análise de projeto. PARTES: COHAB-CT e ACME LTDA. PRAZO: 1 mês. "
    )
    dois = (
        "CONTRATO: Nº 432. OBJETO: Obra no Cajuru. PARTES: COHAB-CT e BETA LTDA. PRAZO: 2 meses. "
    )

    assert textos(PRIMEIRO + COHAB.format(extratos=um + dois) + SEGUNDO) == [
        PRIMEIRO.strip(),
        um.strip(),
        dois.strip(),
        SEGUNDO,
    ]


def test_cohab_sem_partes_nao_vira_bloco():
    assert fatiar(COHAB.format(extratos="OBJETO: aviso qualquer sobre um edital. " * 3)) == []


def test_digest_depende_so_do_conteudo():
    """A carga usa o digest para não duplicar; mudar de página não pode mudar a identidade."""
    sozinho = fatiar(SEGUNDO)[0]
    acompanhado = fatiar(PRIMEIRO + CABECALHO + SEGUNDO)[1]

    assert sozinho.digest == acompanhado.digest
    assert fatiar(PRIMEIRO)[0].digest != sozinho.digest


def test_digest_separa_aditivos_que_so_diferem_no_cabecalho():
    corpo = (
        "PARTES: CÂMARA MUNICIPAL DE CURITIBA e ACME LTDA. OBJETO: Prorrogação por mais 12 meses. "
    )
    diario = f"EXTRATO DE CONTRATO nº 1/2025 {corpo}EXTRATO DE CONTRATO nº 2/2025 {corpo}"
    um, dois = fatiar(diario)

    assert um.texto == dois.texto
    assert um.digest != dois.digest


def test_cabecalho_nao_herda_o_contrato_publicado_antes():
    diario = (
        "Contrato n.º 474/2026 da FEAS. INSTITUTO DE PESQUISA E PLANEJAMENTO URBANO DE CURITIBA - "
        "IPPUC TORNA público o extrato de contrato Dispensa n.º 08/2026 Processo 01-000001/2026 "
        "Partes: Instituto de Pesquisa e Planejamento Urbano de Curitiba – IPPUC e ACME LTDA. "
        "Objeto: Projeto de um viaduto."
    )

    assert fatiar(diario)[0].cabecalho == "Dispensa n.º 08/2026 Processo 01-000001/2026"
