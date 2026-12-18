"""Confere os números da fonte citados em docs/fase-0.md.

Uso:
    python scripts/conferir_fonte.py              # os 30 diários mais recentes
    python scripts/conferir_fonte.py --por-mes    # um diário por mês

O período termina numa data fixa para o resultado não mudar conforme saem diários novos.
Este script é uma sonda. O coletor de verdade entra na Fase 1.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from contratos_obras.coleta.querido_diario import montar_url
from contratos_obras.extracao.fatiar import Bloco, fatiar, limpar

DESDE, ATE = "2026-01-01", "2026-12-15"
CACHE = Path(__file__).resolve().parents[1] / "dados" / "cache"
SIMULTANEOS = 3
TENTATIVAS = 5

VALOR = re.compile(r"R\$\s*[\d.]+,\d\d")
TETO = re.compile(r"Até R\$", re.IGNORECASE)
OBJETO = re.compile(
    r"Objeto\s*:?\s*(.*?)(?=Data de Assinatura|Assinatura:|Prazo|Valor|Dota[cç]|Processo:|$)",
    re.IGNORECASE,
)
# palavras que sugerem obra; é contagem grosseira, sem conferência humana
TERMO_DE_OBRA = re.compile(
    r"\b(obras?(?! de arte)|reforma|paviment|constru[cç][aã]o|engenharia|drenagem|edifica"
    r"|revitaliza|requalifica)",
    re.IGNORECASE,
)
# "mão de obra" e o nome da Secretaria de Obras não dizem nada sobre o objeto
FALSO_TERMO = re.compile(r"m[ãa]o de obra|Secretaria[^.]*Obras[^.]*", re.IGNORECASE)

# contratos que não começam com "Partes:", pelo trecho que aparece antes de "Objeto:"
OUTROS_FORMATOS = {
    "Câmara e outros (PARTES/OBJETO em maiúsculas)": re.compile(r"PARTES:"),
    "Fundação Cultural": re.compile(
        r"FUNDA[ÇC][ÃA]O CULTURAL DE CURITIBA e .{3,150}Contrato[^.]{0,80}n[º°]"
    ),
    "URBS e outros (Contratante/Contratada)": re.compile(r"Contratante:.*Contratad[ao]:"),
    "COHAB (CONTRATO: Nº)": re.compile(r"CONTRATO:\s*N[º°]"),
}


def baixar(url: str) -> bytes:
    """Lê do disco se já baixou; senão tenta algumas vezes, esperando mais a cada falha."""
    arquivo = CACHE / hashlib.sha256(url.encode()).hexdigest()[:20]
    if arquivo.exists():
        return arquivo.read_bytes()
    for tentativa in range(TENTATIVAS):
        # pedido novo a cada volta: o urllib guarda nele os redirecionamentos já seguidos
        pedido = urllib.request.Request(url, headers={"User-Agent": "contratos-obras/0.1"})
        try:
            with urllib.request.urlopen(pedido, timeout=60) as resposta:
                conteudo = resposta.read()
            break
        except OSError:  # cobre tempo esgotado, conexão recusada e erro HTTP
            if tentativa == TENTATIVAS - 1:
                raise
            time.sleep(2**tentativa)
    CACHE.mkdir(parents=True, exist_ok=True)
    arquivo.write_bytes(conteudo)
    return conteudo


def listar_diarios() -> list[dict]:
    diarios: list[dict] = []
    while True:
        url = montar_url(desde=DESDE, ate=ATE, tamanho=100, deslocamento=len(diarios))
        pagina = json.loads(baixar(url))
        diarios += pagina["gazettes"]
        if not pagina["gazettes"] or len(diarios) >= pagina["total_gazettes"]:
            return diarios


def um_por_mes(diarios: list[dict]) -> list[dict]:
    """O diário do meio de cada mês, escolhido pela posição na lista."""
    meses: dict[str, list[dict]] = {}
    for diario in diarios:
        meses.setdefault(diario["date"][:7], []).append(diario)
    return [meses[mes][len(meses[mes]) // 2] for mes in sorted(meses)]


def objeto_de_obra(bloco: Bloco) -> str | None:
    """O objeto do bloco, se tiver termo de obra. Não é classificação, é contagem."""
    achado = OBJETO.search(bloco.texto)
    objeto = achado.group(1).strip() if achado else ""
    return objeto if TERMO_DE_OBRA.search(FALSO_TERMO.sub("", objeto)) else None


def contar_distintos(objetos: list[str], limite: float = 0.75) -> int:
    """Quantos objetos sobram depois de juntar os quase idênticos."""
    representantes: list[str] = []
    for objeto in objetos:
        # os números mudam de contrato para contrato, então não contam na comparação
        texto = re.sub(r"\W+", " ", re.sub(r"\d+", "0", objeto.lower()))[:220]
        if all(SequenceMatcher(None, texto, r).ratio() <= limite for r in representantes):
            representantes.append(texto)
    return len(representantes)


def fora_dos_blocos(texto: str) -> dict[str, int]:
    """Conta contratos em formatos que o fatiador não reconhece."""
    limpo = limpar(texto)
    blocos = fatiar(texto)
    contagem = dict.fromkeys(OUTROS_FORMATOS, 0)
    anterior = 0
    for marca in re.finditer(r"Objeto\s*:", limpo, re.IGNORECASE):
        antes = limpo[max(anterior, marca.start() - 350) : marca.start()]
        anterior = marca.end()
        if any(b.inicio <= marca.start() < b.fim for b in blocos):
            continue
        for nome, padrao in OUTROS_FORMATOS.items():
            if padrao.search(antes):
                contagem[nome] += 1
                break
    return contagem


def medir(textos: list[str]) -> dict[str, int]:
    unicos: dict[str, Bloco] = {}
    fora = dict.fromkeys(OUTROS_FORMATOS, 0)
    for texto in textos:
        for bloco in fatiar(texto):
            unicos.setdefault(bloco.digest, bloco)
        for nome, quantidade in fora_dos_blocos(texto).items():
            fora[nome] += quantidade

    obras = [o for b in unicos.values() if (o := objeto_de_obra(b)) is not None]
    return {
        "Diários lidos": len(textos),
        "Blocos únicos": len(unicos),
        "Blocos com valor em R$": sum(bool(VALOR.search(b.texto)) for b in unicos.values()),
        'Blocos com "Até R$"': sum(bool(TETO.search(b.texto)) for b in unicos.values()),
        "Blocos com termo de obra": len(obras),
        "Objetos de obra sem os quase idênticos": contar_distintos(obras),
        **{f"Fora do fatiador: {nome}": n for nome, n in fora.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Confere os números da fonte de dados.")
    parser.add_argument("--por-mes", action="store_true", help="um diário por mês")
    parser.add_argument("--quantidade", type=int, default=30, help="diários mais recentes")
    opcoes = parser.parse_args()

    diarios = listar_diarios()
    amostra = um_por_mes(diarios) if opcoes.por_mes else diarios[: opcoes.quantidade]
    with ThreadPoolExecutor(SIMULTANEOS) as fila:
        brutos = list(fila.map(lambda d: baixar(d["txt_url"]), amostra))

    datas = sorted(d["date"] for d in amostra)
    print(f"Diários no período {DESDE} a {ATE}: {len(diarios)}")
    print(f"Amostra de {datas[0]} a {datas[-1]}\n")
    print("| Medida | Valor |\n|---|---|")
    for nome, valor in medir([b.decode("utf-8", "replace") for b in brutos]).items():
        print(f"| {nome} | {valor} |")


if __name__ == "__main__":
    main()
