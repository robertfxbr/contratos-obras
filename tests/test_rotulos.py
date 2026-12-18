from pathlib import Path

import pytest

from contratos_obras import cli
from contratos_obras.classificacao.parecidos import agrupar
from contratos_obras.classificacao.rotulos import (
    Candidato,
    andamento,
    faixa_de,
    ler_amostra,
    ler_respostas,
    salvar,
    sortear,
)

ESCOLA = (
    "Contrato nº {n} de prestação de serviços de engenharia, incluindo reparos e manutenções em "
    "prédios escolares vinculados à rede municipal de ensino para atender a reforma da unidade {x}"
)
ESCOLAS = ["Dona Lulu", "Vila Zanon", "Cerro Azul", "Mirazinha Braga", "Irmãos Rebouças"]
COMIDAS = ["atum", "sagu", "refresco", "macarrão", "gelatina", "linguiça"]


def candidatos() -> list[Candidato]:
    objetos = [ESCOLA.format(n=n, x=x) for n, x in enumerate(ESCOLAS)]
    objetos += ["Construção de ponte; com acento, ponto e vírgula e ≥ 3 vãos"]
    objetos += ["Implantação da cancha de areia", "Locação de elevador de carga"]
    objetos += [f"Aquisição de {comida}" for comida in COMIDAS]
    objetos += ["Contrato nº 1 de seguro de vida", "Contrato nº 2 de seguro de vida"]
    return [Candidato(f"{i:016x}", "2026-08-01", objeto) for i, objeto in enumerate(objetos)]


@pytest.fixture
def amostra():
    return sortear(candidatos(), vizinhanca=2, resto=4, semente=1)


@pytest.fixture
def planilha(amostra, tmp_path) -> Path:
    salvar(amostra, tmp_path / "amostra.jsonl", tmp_path / "rotulos.csv")
    return tmp_path / "rotulos.csv"


def preencher(planilha: Path, respostas: dict[int, str]) -> None:
    linhas = planilha.read_text(encoding="utf-8-sig").splitlines()
    for n, resposta in respostas.items():
        linhas[n] = linhas[n].replace(f"{n};;", f"{n};{resposta};", 1)
    planilha.write_text("\n".join(linhas), encoding="utf-8-sig")


def test_mesma_obra_em_outra_escola_fica_no_mesmo_grupo():
    um, dois, outro = agrupar(
        [ESCOLA.format(n=1, x="Dona Lulu"), ESCOLA.format(n=2, x="Vila Zanon"), "Compra de atum"]
    )
    assert um == dois != outro


@pytest.mark.parametrize(
    ("objeto", "faixa"),
    [
        ("Obra de pavimentação", "termo_de_obra"),
        ("Aplicação de concreto betuminoso (CBUQ)", "vizinhanca"),
        ("Manutenção do sistema de microdrenagem", "vizinhanca"),
        ("Aquisição de atum", "resto"),
    ],
)
def test_faixa(objeto, faixa):
    assert faixa_de(objeto) == faixa


def test_sorteio_limita_repetidos_e_guarda_o_peso(amostra):
    escolas = [s for s in amostra if "reforma da unidade" in s.objeto]
    assert len(escolas) == 3
    assert sum(s.peso for s in escolas) == pytest.approx(5, abs=0.01)
    assert len({s.grupo for s in escolas}) == 1

    assert sum(s.peso for s in amostra) == pytest.approx(len(candidatos()), abs=0.01)
    assert len([s for s in amostra if "seguro de vida" in s.objeto]) <= 1
    assert [s.n for s in amostra] == list(range(1, len(amostra) + 1))


def test_sorteio_nao_depende_da_ordem_do_banco(amostra):
    assert sortear(candidatos()[::-1], vizinhanca=2, resto=4, semente=1) == amostra


def test_planilha_vai_em_branco_e_volta_preenchida(amostra, planilha):
    assert ler_amostra(planilha.with_name("amostra.jsonl")) == amostra
    vazia = ler_respostas(planilha, amostra)
    assert (vazia.categorias, vazia.problemas) == ({}, [])

    preencher(planilha, {1: "1", 2: "NAO_OBRA ", 3: "9"})

    respostas = ler_respostas(planilha, amostra)
    assert respostas.categorias == {1: "obra_nova", 2: "nao_obra"}
    assert respostas.problemas == ["caso 3: categoria '9' não existe"]


def test_le_o_arquivo_que_o_excel_grava(amostra, planilha):
    preencher(planilha, {1: "3"})
    texto = planilha.read_text(encoding="utf-8-sig")
    planilha.write_bytes(texto.replace("\n", "\r\n").encode("cp1252", "replace"))

    respostas = ler_respostas(planilha, amostra)
    assert respostas.categorias == {1: "infraestrutura_viaria"}
    assert respostas.problemas == []


def test_avisa_linha_trocada_repetida_e_perdida(amostra, planilha):
    linhas = planilha.read_text(encoding="utf-8-sig").splitlines()
    linhas[1] = "1;5;outro objeto;"
    linhas[3] = linhas[2]
    planilha.write_text("\n".join([*linhas, "999;1;x;"]), encoding="utf-8-sig")

    problemas = "\n".join(ler_respostas(planilha, amostra).problemas)

    assert "caso 1: o objeto não é o da amostra" in problemas
    assert "caso 2: aparece mais de uma vez" in problemas
    assert "caso 3: sumiu da planilha" in problemas
    assert "n '999' não existe" in problemas


def test_andamento_mostra_parecidos_que_divergem(amostra, planilha):
    um, dois = [s.n for s in amostra if "reforma da unidade" in s.objeto][:2]
    preencher(planilha, {um: "1", dois: "2"})

    texto = andamento(amostra, ler_respostas(planilha, amostra))

    assert f"2 de {len(amostra)} rotulados" in texto
    assert f"{um} obra_nova, {dois} reforma_manutencao" in texto


def test_comandos_nao_apagam_rotulo_ja_feito(url_de_teste, motor, tmp_path, monkeypatch, capsys):
    from sqlalchemy.orm import Session

    from contratos_obras.banco.carga import carregar, esvaziar
    from contratos_obras.coleta.querido_diario import Diario

    monkeypatch.setenv("DATABASE_URL", url_de_teste)
    monkeypatch.setattr(cli, "ROTULOS", tmp_path / "rotulos.csv")
    monkeypatch.setattr(cli, "AMOSTRA_DE_ROTULOS", tmp_path / "amostra.jsonl")
    diario = Diario("2026-08-01", "http://x/1.pdf", "http://x/1.txt")
    (tmp_path / diario.arquivo).write_text(
        "Partes: MUNICÍPIO DE CURITIBA. ACME LTDA. Objeto: Contrato nº 1 de obra de pavimentação "
        "da rua. Valor Global: R$ 10,00. ",
        encoding="utf-8",
    )
    try:
        with Session(motor) as sessao, sessao.begin():
            carregar(sessao, [diario], tmp_path)
        assert cli.main(["sortear-rotulos"]) == 0
        assert "1 de 1 contratos" in capsys.readouterr().out

        preencher(tmp_path / "rotulos.csv", {1: "3"})
        assert cli.main(["sortear-rotulos"]) == 1
        assert "já existe" in capsys.readouterr().err
        assert cli.main(["conferir-rotulos"]) == 0
        assert "1 de 1 rotulados" in capsys.readouterr().out
    finally:
        with motor.begin() as conexao:
            esvaziar(conexao)
