from datetime import date
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from contratos_obras import cli
from contratos_obras.api import planilha
from contratos_obras.api.app import criar_app
from contratos_obras.api.limite import Limite
from contratos_obras.api.semelhantes import Indice
from contratos_obras.banco.carga import esvaziar
from contratos_obras.banco.conexao import criar_motor
from contratos_obras.banco.modelos import Aditivo, Contrato, Diario, Empresa, Orgao


@pytest.fixture(scope="module")
def ids(motor):
    """Base pequena e confirmada: a API abre as próprias conexões."""
    with Session(motor) as sessao:
        marco, agosto = (
            Diario(data=dia, url_pdf=f"http://x/{n}.pdf", url_texto=f"http://x/{n}", hash_texto="h")
            for n, dia in enumerate([date(2026, 3, 10), date(2026, 8, 20)])
        )
        municipio = Orgao(nome="Município de Curitiba")
        fas = Orgao(nome="Fundação de Ação Social (FAS)")
        acme = Empresa(nome="ACME LTDA", chave="ACME LTDA", cnpj="11222333000181")

        def contrato(nome, **campos):
            padrao = {"diario": marco, "orgao": municipio, "empresa": acme, "valor_e_teto": False}
            if campos.get("categoria"):
                padrao |= {"classificado_por": "palavras-chave", "versao_classificador": "1"}
            return Contrato(digest=nome, **(padrao | campos))

        criados = {
            "escola": contrato(
                "escola",
                numero="10",
                objeto="Reforma da escola Dona Lulu",
                categoria="reforma_manutencao",
                valor=1000,
            ),
            "creche": contrato(
                "creche",
                objeto="Reforma da escola e da creche",
                categoria="reforma_manutencao",
                valor=500,
                valor_e_teto=True,
                diario=agosto,
            ),
            "ponte": contrato(
                "ponte", objeto="Construção de ponte", categoria="infraestrutura_viaria", orgao=fas
            ),
            "formula": contrato("formula", objeto="=1+1 \x0b compra", categoria="nao_obra"),
            "vazio": contrato("vazio", orgao=None, empresa=None),
        }
        sessao.add_all(criados.values())
        sessao.flush()
        criados["antigo"] = contrato(
            "antigo",
            numero="10",
            objeto="Reforma da escola Dona Lulu",
            categoria="reforma_manutencao",
            valor=99999,
            substituido_por_id=criados["escola"].id,
        )
        sessao.add(criados["antigo"])
        sessao.add(
            Aditivo(
                digest="ad",
                diario=agosto,
                contrato=criados["escola"],
                tipo="prazo",
                numero="10/01",
                valor=2000,
                valor_e_teto=False,
            )
        )
        sessao.commit()
        yield {nome: contrato.id for nome, contrato in criados.items()}
    with motor.begin() as conexao:
        esvaziar(conexao)


@pytest.fixture(scope="module")
def api(motor, ids):
    return TestClient(criar_app(motor, por_minuto=10_000, excel_por_minuto=10_000))


def achados(api, ids, filtros: str) -> set[str]:
    resposta = api.get(f"/contratos?{filtros}")
    assert resposta.status_code == 200, resposta.text
    nomes = {numero: nome for nome, numero in ids.items()}
    itens = {nomes[item["id"]] for item in resposta.json()["itens"]}
    assert resposta.json()["total"] == len(itens)
    return itens


@pytest.mark.parametrize(
    ("filtros", "esperados"),
    [
        ("", {"escola", "creche", "ponte", "formula", "vazio"}),
        ("categoria=reforma_manutencao", {"escola", "creche"}),
        ("orgao=fas", {"ponte"}),
        ("orgao=municipio", {"escola", "creche", "formula"}),
        ("orgao=%25%25", set()),
        ("de=2026-08-20", {"creche"}),
        ("ate=2026-03-10&categoria=reforma_manutencao", {"escola"}),
        ("valor_minimo=1000", {"escola"}),
        ("valor_maximo=999", {"creche"}),
        ("valor_minimo=0", {"escola", "creche"}),
        ("busca=construcoes", {"ponte"}),
        ("busca=reforma -creche", {"escola"}),
        ("categoria=obra_nova", set()),
        ("busca=hospital", set()),
    ],
)
def test_filtros(api, ids, filtros, esperados):
    assert achados(api, ids, filtros) == esperados


@pytest.mark.parametrize("caminho", ["/contratos", "/contratos.xlsx", "/resumo"])
@pytest.mark.parametrize(
    "filtros",
    [
        "categoria=obra",
        "categorias=obra_nova",
        "de=ontem",
        "de=2026-09-01&ate=2026-01-01",
        "valor_minimo=-1",
        "valor_minimo=10&valor_maximo=1",
        "valor_minimo=NaN",
        "busca=a",
        "busca=a%00b",
        "orgao=a%00b",
    ],
)
def test_filtro_invalido_da_422(api, caminho, filtros):
    resposta = api.get(f"{caminho}?{filtros}")
    assert resposta.status_code == 422
    assert resposta.json()["detail"]


@pytest.mark.parametrize("filtros", ["pagina=0", "por_pagina=0", "por_pagina=101"])
def test_pagina_invalida_da_422(api, filtros):
    assert api.get(f"/contratos?{filtros}").status_code == 422


def test_paginas_nao_repetem_nem_perdem_contrato(api):
    vistos = []
    for pagina in (1, 2, 3, 4):
        corpo = api.get(f"/contratos?por_pagina=2&pagina={pagina}").json()
        assert corpo["total"] == 5
        vistos += [item["id"] for item in corpo["itens"]]
    assert len(vistos) == len(set(vistos)) == 5


def test_lista_comeca_pelo_mais_recente_e_o_dinheiro_e_numero(api, ids):
    primeiro = api.get("/contratos").json()["itens"][0]
    assert primeiro["id"] == ids["creche"]
    assert primeiro["valor"] == 500.0
    assert primeiro["valor_e_teto"] is True
    assert primeiro["diario"] == "http://x/1.pdf"


def test_detalhe_traz_aditivos_e_link_do_diario(api, ids):
    corpo = api.get(f"/contratos/{ids['escola']}").json()
    assert corpo["diario"] == "http://x/0.pdf"
    assert corpo["contratada_cnpj"] == "11222333000181"
    assert corpo["classificado_por"] == "palavras-chave"
    assert corpo["substituido_por"] is None
    (aditivo,) = corpo["aditivos"]
    assert (aditivo["numero"], aditivo["tipo"], aditivo["diario"]) == (
        "10/01",
        "prazo",
        "http://x/1.pdf",
    )


def test_detalhe_de_publicacao_corrigida_aponta_a_que_vale(api, ids):
    corpo = api.get(f"/contratos/{ids['antigo']}").json()
    assert corpo["substituido_por"] == ids["escola"]


def test_detalhe_de_contrato_quase_vazio(api, ids):
    corpo = api.get(f"/contratos/{ids['vazio']}").json()
    assert (corpo["orgao"], corpo["objeto"], corpo["aditivos"]) == (None, None, [])


@pytest.mark.parametrize("final", ["", "/semelhantes"])
@pytest.mark.parametrize(
    ("id_pedido", "situacao"), [("999999", 404), ("0", 422), ("abc", 422), ("99999999999", 422)]
)
def test_id_que_nao_existe_ou_nao_vale(api, id_pedido, situacao, final):
    assert api.get(f"/contratos/{id_pedido}{final}").status_code == situacao


def test_semelhantes_traz_o_parecido_sem_ele_mesmo(api, ids):
    corpo = api.get(f"/contratos/{ids['escola']}/semelhantes").json()
    assert corpo[0]["contrato"]["id"] == ids["creche"]
    assert 0 < corpo[0]["semelhanca"] < 1
    assert not {ids["escola"], ids["antigo"]} & {item["contrato"]["id"] for item in corpo}
    assert len(api.get(f"/contratos/{ids['escola']}/semelhantes?limite=1").json()) == 1

    # a publicação antiga não devolve a que a substituiu
    corpo = api.get(f"/contratos/{ids['antigo']}/semelhantes").json()
    assert ids["escola"] not in {item["contrato"]["id"] for item in corpo}


def test_semelhantes_percebe_carga_refeita_com_a_mesma_quantidade(motor, ids):
    indice = Indice()
    with Session(motor) as sessao:
        escola = sessao.get(Contrato, ids["escola"])
        assert indice.procurar(sessao, escola, 1)[0][0] == ids["creche"]

        creche, ponte = (sessao.get(Contrato, ids[nome]) for nome in ("creche", "ponte"))
        creche.digest, creche.objeto = "novo", "Compra de papel"
        ponte.digest, ponte.objeto = "novo 2", "Reforma da escola e da creche"
        sessao.flush()
        assert indice.procurar(sessao, escola, 1)[0][0] == ids["ponte"]
        sessao.rollback()


def test_semelhantes_vazio_e_limite_invalido(api, ids):
    assert api.get(f"/contratos/{ids['vazio']}/semelhantes").json() == []
    assert api.get(f"/contratos/{ids['escola']}/semelhantes?limite=21").status_code == 422


def test_resumo_separa_teto_e_ignora_republicacao_e_aditivo(api):
    corpo = api.get("/resumo?categoria=reforma_manutencao").json()
    assert "não é gasto" in corpo["aviso"]
    comum = {"categoria": "reforma_manutencao", "contratos": 1, "sem_valor": 0}
    assert corpo["linhas"] == [
        comum | {"mes": "2026-03", "valor_fechado": 1000.0, "valor_teto": 0.0},
        comum | {"mes": "2026-08", "valor_fechado": 0.0, "valor_teto": 500.0},
    ]
    (ponte,) = api.get("/resumo?orgao=fas").json()["linhas"]
    assert (ponte["contratos"], ponte["sem_valor"]) == (1, 1)
    assert api.get("/resumo?busca=hospital").json()["linhas"] == []


def abrir(resposta):
    assert resposta.status_code == 200
    assert "contratos.xlsx" in resposta.headers["content-disposition"]
    return load_workbook(BytesIO(resposta.content))


def test_planilha_tem_os_mesmos_filtros(api):
    livro = abrir(api.get("/contratos.xlsx?categoria=reforma_manutencao"))
    cabecalho, *linhas = livro["Contratos"].iter_rows(values_only=True)
    assert [linha[cabecalho.index("valor")] for linha in linhas] == [500, 1000]
    assert [linha[cabecalho.index("valor_e_teto")] for linha in linhas] == ["sim", "não"]
    sobre = dict(livro["Sobre"].iter_rows(values_only=True))
    assert sobre["Filtro: categoria"] == "reforma_manutencao"


def test_planilha_nao_vira_formula_e_aceita_vazio(api):
    celulas = abrir(api.get("/contratos.xlsx?categoria=nao_obra"))["Contratos"][2]
    (objeto,) = [c for c in celulas if str(c.value).startswith("=1+1")]
    assert objeto.data_type == "s"
    (publicado_em,) = [c for c in celulas if c.is_date]
    assert publicado_em.value.date() == date(2026, 3, 10)
    assert abrir(api.get("/contratos.xlsx?busca=hospital"))["Contratos"].max_row == 1


def test_planilha_avisa_quando_corta(api, monkeypatch):
    monkeypatch.setattr(planilha, "LIMITE", 2)
    sobre = dict(abrir(api.get("/contratos.xlsx"))["Sobre"].iter_rows(values_only=True))
    assert (sobre["Contratos encontrados"], sobre["Contratos na planilha"]) == (5, 2)


def test_saude(api):
    assert api.get("/saude").json() == {
        "situacao": "ok",
        "contratos": 5,
        "ultimo_diario": "2026-08-20",
    }


def test_banco_fora_do_ar_da_503():
    api = TestClient(criar_app(criar_motor("postgresql://x:x@127.0.0.1:1/x")))
    resposta = api.get("/saude")
    assert resposta.status_code == 503
    assert "127.0.0.1" not in resposta.text


def test_so_leitura(api, motor):
    assert api.post("/contratos").status_code == 405
    with (
        pytest.raises(DBAPIError, match="read-only"),
        Session(api.app.state.motor) as sessao,
    ):
        sessao.execute(text("DELETE FROM aditivos"))


def test_limite_de_pedidos(motor, ids):
    api = TestClient(criar_app(motor, por_minuto=2))
    situacoes = [api.get("/resumo").status_code for _ in range(5)]
    assert situacoes.count(429) >= 1
    barrado = next(r for r in (api.get("/resumo") for _ in range(5)) if r.status_code == 429)
    assert 1 <= int(barrado.headers["retry-after"]) <= 60
    assert api.get("/saude").status_code == 200


def test_excel_tem_limite_proprio(motor, ids):
    api = TestClient(criar_app(motor, por_minuto=10_000, excel_por_minuto=1))
    respostas = [api.get("/contratos.xlsx") for _ in range(4)]
    barrado = next(r for r in respostas if r.status_code == 429)
    assert barrado.json()["detail"] == "limite de 1 planilhas por minuto"
    assert api.get("/contratos").status_code == 200  # as consultas continuam


def test_limite_conta_por_endereco_e_zera_no_minuto_seguinte():
    agora = [130.0]
    limite = Limite(1, relogio=lambda: agora[0])
    assert limite.espera("a") == 0
    assert limite.espera("a") == 50
    assert limite.espera("b") == 0
    agora[0] = 180.0
    assert limite.espera("a") == 0


def test_documentacao_tem_exemplo_em_todo_filtro(api):
    assert api.get("/", follow_redirects=False).headers["location"] == "/docs"
    assert api.get("/docs").status_code == 200
    caminhos = api.get("/openapi.json").json()["paths"]
    assert set(caminhos) == {
        "/contratos",
        "/contratos.xlsx",
        "/contratos/{id}",
        "/contratos/{id}/semelhantes",
        "/resumo",
        "/saude",
    }
    for caminho, operacoes in caminhos.items():
        for parametro in operacoes["get"].get("parameters", []):
            # "examples" não serve: o Swagger mostra, mas não preenche o campo
            assert {"example", "default"} & set(parametro["schema"]), (caminho, parametro["name"])


def test_comando_servir_so_atende_esta_maquina(monkeypatch):
    chamadas = []
    monkeypatch.setattr(cli.uvicorn, "run", lambda *a, **k: chamadas.append((a, k)))
    assert cli.main(["servir", "--porta", "9000"]) == 0
    ((_, opcoes),) = chamadas
    assert opcoes["port"] == 9000
    assert "host" not in opcoes  # o padrão do uvicorn é 127.0.0.1
