from urllib.parse import parse_qs, urlsplit

from contratos_obras.coleta.querido_diario import montar_url


def test_url_codificada_mantem_as_aspas_da_expressao():
    url = montar_url(desde="2026-01-01", ate="2026-12-15", tamanho=30, deslocamento=60)
    consulta = parse_qs(urlsplit(url).query)

    assert " " not in url and '"' not in url
    assert consulta["querystring"] == ['"extrato de contrato"']
    assert consulta["territory_ids"] == ["4106902"]
    assert consulta["size"] == ["30"]
    assert consulta["offset"] == ["60"]
