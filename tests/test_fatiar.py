from contratos_obras.extracao.fatiar import TAMANHO_MAXIMO, fatiar, limpar

CABECALHO = "DIÁRIO OFICIAL ELETRÔNICO ATOS DO MUNICÍPIO DE CURITIBA Nº 145 - ANO XV, Página 3 "
PRIMEIRO = (
    "Partes: MUNICÍPIO DE CURITIBA. ACME LTDA. Objeto: Contrato nº 1 de empreitada de obras. "
    "Valor Global: R$ 10,00. Processo: 01-1/2026-PMC. "
)
SEGUNDO = (
    "Partes: MUNICÍPIO DE CURITIBA. BETA LTDA. Objeto: Contrato nº 2 para aquisição de chá. "
    "Valor Global: R$ 20,00. Processo: 01-2/2026-PMC."
)


def test_separa_um_bloco_por_extrato():
    blocos = fatiar(PRIMEIRO + SEGUNDO)

    assert [b.texto for b in blocos] == [PRIMEIRO.strip(), SEGUNDO]


def test_a_palavra_extrato_encerra_o_bloco_anterior():
    blocos = fatiar(PRIMEIRO + "EXTRATO DE ATA sem relação com o contrato")

    assert blocos[0].texto == PRIMEIRO.strip()


def test_remove_o_cabecalho_da_pagina():
    assert limpar(PRIMEIRO + CABECALHO + SEGUNDO) == limpar(PRIMEIRO + SEGUNDO)


def test_ignora_trecho_curto():
    assert fatiar("Partes: A e B. Objeto: x.") == []


def test_ignora_assinatura_que_usa_a_palavra_partes():
    assert fatiar("assinado pelas partes: " + "Diretor Administrativo " * 10) == []


def test_marca_o_bloco_cortado():
    bloco = fatiar(PRIMEIRO + "x" * TAMANHO_MAXIMO)[0]

    assert bloco.truncado
    assert len(bloco.texto) == TAMANHO_MAXIMO


def test_digest_depende_so_do_texto_do_bloco():
    """A carga usa o digest para não duplicar; mudar de página não pode mudar a identidade."""
    sozinho = fatiar(SEGUNDO)[0]
    acompanhado = fatiar(PRIMEIRO + CABECALHO + SEGUNDO)[1]

    assert sozinho.digest == acompanhado.digest
    assert fatiar(PRIMEIRO)[0].digest != sozinho.digest
