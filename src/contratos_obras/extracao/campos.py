"""Extrai os campos de um bloco com expressões regulares.

Regra do projeto: campo não encontrado fica None. Nenhuma função daqui completa com suposição.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from contratos_obras.extracao.fatiar import Bloco
from contratos_obras.extracao.partes import separar_partes


@dataclass(frozen=True)
class Extrato:
    objeto: str | None
    tipo: str | None
    numero: str | None
    contrato_original: str | None  # só em aditivo e apostilamento: o contrato que foi alterado
    orgao: str | None
    contratada: str | None
    cnpj: str | None
    pessoa_fisica: bool
    modalidade: str | None
    numero_modalidade: str | None
    processo: str | None
    data_assinatura: date | None
    valor: Decimal | None
    valor_e_teto: bool  # o extrato diz "até R$": é limite, não valor pago

    @property
    def altera_outro(self) -> bool:
        """Aditivo, apostilamento, rescisão ou um reajuste que não diz qual dos três é."""
        return (
            self.tipo in ALTERACOES
            or self.contrato_original is not None
            or (self.tipo is None and self.objeto is not None)
        )


# Rótulos que encerram o campo anterior. "Data de Assisntura" existe no diário.
ASSINATURA = r"(?:Data d[ea] )?Ass\w{4,8}ura"
ROTULO = re.compile(
    rf"\b(?:Partes|Contrato|Contratante|Contratad[ao]|{ASSINATURA}|Data|Prazos?(?: de)?(?: \w+)?"
    r"|Per[íi]odo de vig[êe]ncia|Vig[êe]ncia|Execu[çc][ãa]o|Valor(?:es)?(?: \w+){0,3}"
    r"|Dota[çc](?:[ãa]o|[õo]es)(?: or[çc]ament[áa]rias?)?|Previs[ãa]o financeira|Recursos"
    r"|Processo(?: administrativo)?|Protocolo|Fundamento jur[íi]dico|Fundamenta[çc][ãa]o(?: legal)?"
    r"|Autoridade competente|Motivo|Lote|Interessado|CNPJ|Taxa de [^:.]{0,40})\s*:"
    # a FAS às vezes esquece os dois pontos: "Vigência O prazo de vigência..."
    r"|\bVig[êe]ncia O prazo\b",
    re.IGNORECASE,
)


def _ate_o_proximo_rotulo(texto: str, inicio: int) -> str:
    proximo = ROTULO.search(texto, inicio)
    return texto[inicio : proximo.start() if proximo else len(texto)].strip()


OBJETO = re.compile(r"\bObjeto(?: do (?:contrato|apostilamento))?\s*:\s*", re.IGNORECASE)


def extrair_objeto(texto: str) -> str | None:
    """O texto publicado depois de "Objeto:", sem reescrever nada."""
    rotulo = OBJETO.search(texto)
    return (_ate_o_proximo_rotulo(texto, rotulo.end()) or None) if rotulo else None


# "Adirtivo" e "Aditrivo" existem no diário
ADITIVO = r"\badi\w{1,3}iv"

# A ordem importa: "Aditivo ao Termo de Fomento" é aditivo, não termo de fomento.
TIPOS = (
    (
        "rescisao",
        # "extinção" sozinha também aparece em "extinção de incêndio"
        r"rescis[ãa]o|rescindir|ficam? rescindid|resili[çc][ãa]o|termo de exti\w*[çc][ãa]o"
        r"|exti\w*[çc][ãa]o (?:unilateral|consensual|amig[áa]vel|do contrato)",
    ),
    ("apostilamento", r"apostilamento|\bapostilado\b"),
    (
        "aditivo",
        # "podendo ser prorrogado" é cláusula de contrato novo, por isso o "fica" ou o começo
        rf"{ADITIVO}\w+|aditamento|altera[çc][ãa]o (?:contratual|da cl[áa]usula)"
        r"|^prorroga(?:[çc][ãa]o|d[ao])|ficam? prorrogad\w+"
        r"|prorroga[çc][ãa]o (?:a partir|por \d+|d[ao]s? (?:prazos?|vig[êe]ncia))",
    ),
    ("termo_de_fomento", r"termo (?:n[º°.]+ ?\d+ )?(?:\w+ )?de fomento"),
    ("termo_de_colaboracao", r"termo (?:n[º°.]+ ?\d+ )?(?:\w+ )?de colabora[çc][ãa]o"),
    ("outro", r"^(?:conv[êe]nio|acordo|termo n[º°.]+ ?\d+)|patroc[íi]nio|ata de registro"),
)
TAMANHO_DO_COMECO = 160
TIPO_NO_VALOR = re.compile(
    r"\bValor (?:total|global) do (aditivo|apostilamento)\s*:", re.IGNORECASE
)
# trata de um contrato que já existe, mas o extrato não diz por qual documento
MUDANCA = re.compile(
    r"reajuste|repactua[çc]|acr[ée]scimo|supress[ãa]o"
    r"|(?P<acerto>termo (?:de )?(?:indeniza|ajustes? de contas))",
    re.IGNORECASE,
)
# a FAS repete o objeto do contrato inteiro antes de dizer que é apostilamento
OBJETO_DO_ATO = re.compile(
    r"objeto d[oe] (?:presente )?(?:termo de )?(aditivo|apostilamento)", re.IGNORECASE
)


def extrair_tipo(cabecalho: str, objeto: str | None, texto: str = "") -> str | None:
    """Decide pelo cabeçalho, pelo começo do objeto e, por último, pelo rótulo do valor."""
    if not objeto:
        return None
    # "aditivo" também é produto químico: "Contrato nº 1 de aquisição de aditivo para concreto"
    if re.match(r"contrato n", objeto, re.IGNORECASE):
        return "contrato"
    mudanca = MUDANCA.match(objeto)
    if mudanca and mudanca["acerto"]:  # cita os aditivos do contrato, mas não é um deles
        return None
    for trecho in (cabecalho, objeto[:TAMANHO_DO_COMECO]):
        for tipo, padrao in TIPOS:
            if re.search(padrao, trecho, re.IGNORECASE):
                return tipo
    declarado = TIPO_NO_VALOR.search(texto) or OBJETO_DO_ATO.search(objeto)
    if declarado:
        return declarado[1].lower()
    return None if mudanca else "contrato"


# "Mais 12 meses" e o valor novo aparecem em quase todo aditivo, então não dizem o que mudou
MUDA_PRAZO = re.compile(
    r"prorrog|dila[çc][ãa]o|(?:aditivo|termo) de renova[çc][ãa]o"
    r"|renova[çc][ãa]o (?:contratual|d[aeo] (?:prazo|vig[êe]ncia|contrato)|e (?:ao )?reajuste)",
    re.IGNORECASE,
)
MUDA_VALOR = re.compile(
    r"ajustes? de valor|reajust|repactua|acr[ée]scimo|supress|reequil[íi]brio"
    r"|(?:readequa|redu)[çc][ãa]o d[eo]s? valor|aditamento de valor",
    re.IGNORECASE,
)


def extrair_tipo_de_alteracao(texto: str) -> str:
    """O que o aditivo muda: "prazo", "valor", "prazo_e_valor" ou "outro".

    "outro" quer dizer que o extrato não fala em prorrogar nem em mudar valor.
    """
    prazo, valor = MUDA_PRAZO.search(texto), MUDA_VALOR.search(texto)
    if prazo and valor:
        return "prazo_e_valor"
    return "prazo" if prazo else "valor" if valor else "outro"


N = r"n\s?[º°o.]*\s*[º°:]*\s*"  # nº, n°, n.º, Nº., n º
NUMERO = r"(\d[\d.]*(?:[/-]\d+)?)"
NUMERO_DE_CONTRATO = re.compile(
    r"(?:contrato|conv[êe]nio|acordo|termo)(?: de contrato| administrativo| FUC| URBS"
    r"| de (?!apostilamento|aditivo|rescis)\w+)?"
    # sem o "nº", só vale no formato número/ano
    rf"\s+(?:(?:[-–]\s*)?{N}{NUMERO}|(\d+/\d{{4}}))|\bC\.A\. (?:{N})?{NUMERO}"
    # "EXTRATO DE TERMO DE CONTRATO – 7065"
    r"|\bcontrato\s*[-–]\s*(\d[\d.]+\d(?:/\d+)?)(?![\dªº%])",
    re.IGNORECASE,
)
ALTERACOES = ("aditivo", "apostilamento", "rescisao")
# "Aditivo nº 26616/01" é o primeiro aditivo do contrato 26616: depois da barra vêm um ou dois
# dígitos. Com quatro, como em "08/2026", é o ano, e o número não diz qual é o contrato.
CONTRATO_BARRA_ADITIVO = re.compile(
    rf"(?:{ADITIVO}|apostilamento|rescis)[^\d.:;]{{0,60}}(?:n[.\s]*[º°]\s*)?(\d+)/(\d{{1,2}})(?![\d/])",
    re.IGNORECASE,
)
NUMERO_DE_ADITIVO = re.compile(rf"(?:{ADITIVO}o|apostilamento)\w?\s+{N}{NUMERO}", re.IGNORECASE)


def _primeiro_numero(padrao: re.Pattern[str], *trechos: str) -> str | None:
    for trecho in trechos:
        achado = padrao.search(trecho)
        if achado:
            return next(g for g in achado.groups() if g).rstrip(".")
    return None


def extrair_numeros(tipo: str | None, bloco: Bloco, objeto: str) -> tuple[str | None, str | None]:
    """Devolve o número do documento e, se ele altera outro, o número do contrato original."""
    # na COHAB o número vem num rótulo próprio, depois das partes
    achado = re.search(r"\bCONTRATO\s*:\s*(.{0,60})", bloco.texto)
    rotulo = achado[1] if achado else ""

    if tipo and tipo not in ALTERACOES:
        comeco = objeto[:TAMANHO_DO_COMECO]
        trechos = (comeco, bloco.cabecalho, f"Contrato {rotulo}")
        return _primeiro_numero(NUMERO_DE_CONTRATO, *trechos), None

    mudanca = MUDANCA.match(objeto)
    if mudanca and mudanca["acerto"]:  # não tem número próprio; os que cita são de outros atos
        return None, _primeiro_numero(NUMERO_DE_CONTRATO, objeto)

    for trecho in (objeto, bloco.cabecalho, f"aditivo {rotulo}"):
        achado = CONTRATO_BARRA_ADITIVO.search(trecho)
        if achado:
            return f"{achado[1]}/{achado[2]}", achado[1]
    numero = _primeiro_numero(NUMERO_DE_ADITIVO, objeto, bloco.cabecalho)
    original = _primeiro_numero(NUMERO_DE_CONTRATO, bloco.cabecalho, objeto, f"Contrato {rotulo}")
    # "EXTRATO DE TERMO DE CONTRATO – 113/06", com o objeto dizendo que é aditivo
    if original and not numero and re.fullmatch(r"\d+/\d{1,2}", original):
        return original, original.split("/")[0]
    return numero, original


# O diário escreve "Chamanento", "Elletrônico" e "Publico"; os padrões aceitam essas variações.
MODALIDADES = (
    ("pregao", r"preg[ãa]o(?: \w*letr\w+)?"),
    ("concorrencia", r"concorr[êe]ncia(?: \w*letr\w+| p[úu]blica)?|\bCE(?=/\d)"),
    ("chamamento_publico", r"cham\w+ p[úu]blico"),
    ("inexigibilidade", r"inexigibilidade(?: de licita[çc][ãa]o)?"),
    ("dispensa", r"dispensa(?: de licita[çc][ãa]o| eletr[ôo]nica| simplificada)?"),
    ("credenciamento", r"credenciamento"),
    ("concurso", r"concurso(?: \w+){0,4}"),
)
NUMERO_DE_MODALIDADE = r"(?P<numero>\d[\d.]*\s?/\s?\d{4})"


def extrair_modalidade(bloco: Bloco) -> tuple[str | None, str | None]:
    """Só aceita a modalidade acompanhada do número.

    Sem essa exigência, "médicos do credenciamento" dentro do objeto viraria modalidade.
    """
    achados = []
    for nome, padrao in MODALIDADES:
        com_numero = rf"(?:{padrao})[^\d.;]{{0,25}}(?:n[^\d]{{0,12}})?{NUMERO_DE_MODALIDADE}"
        for trecho in (bloco.texto, bloco.cabecalho):
            achado = re.search(com_numero, trecho, re.IGNORECASE)
            if achado:
                achados.append((trecho is bloco.cabecalho, achado.start(), nome, achado["numero"]))
    if not achados:
        return None, None
    _, _, nome, numero = min(achados)  # a primeira citada no texto; o cabeçalho é a reserva
    return nome, re.sub(r"\s", "", numero)


# O formato é 01-194766/2026-PMC, mas o diário troca, junta e esquece dígitos. O número sai como
# foi publicado, porque é assim que a pessoa vai encontrá-lo no diário.
PROCESSO = re.compile(
    r"(?:Processo|Protocolo)[^;]{0,60}?"
    r"(?P<numero>\d{2}\s?-?\s?\d[\d.]{4,7}/?\d{4}(?:\s?-\s?PMC)?)\b",
    re.IGNORECASE,
)


def extrair_processo(bloco: Bloco) -> str | None:
    for trecho in (bloco.texto, bloco.cabecalho):
        achado = PROCESSO.search(trecho)
        if achado:
            return re.sub(r"\s", "", achado["numero"])
    return None


MESES = [
    *("janeiro", "fevereiro", "março", "abril", "maio", "junho"),
    *("julho", "agosto", "setembro", "outubro", "novembro", "dezembro"),
]
UNIDADES = [
    *("um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez"),
    *("onze", "doze", "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito"),
    *("dezenove", "vinte"),
]
POR_EXTENSO = {palavra: n for n, palavra in enumerate(UNIDADES, start=1)}
POR_EXTENSO |= {"primeiro": 1, "segundo": 2, "terceiro": 3, "catorze": 14, "trinta": 30}

# "04.08.2026", "04/08/2026" e "11 de Novembro de 2026"
DATA_EM_NUMEROS = re.compile(
    rf"\b{ASSINATURA}\s*:\s*(?P<dia>\d{{1,2}})(?:[./]|º? de )(?P<mes>\d{{1,2}}|[^\W\d]+)"
    r"(?:[./]| de )(?P<ano>\d{4})\b",
    re.IGNORECASE,
)
# "Aos vinte e sete dias do mês de novembro do ano de dois mil e vinte e seis"
DATA_POR_EXTENSO = re.compile(
    rf"\b{ASSINATURA}\s*:\s*Aos? (?P<dia>[\w ]+?) dias?(?: do m[êe]s)? de (?P<mes>\w+) "
    r"(?:do ano )?de (?P<ano>dois mil [\w ]+?)\s*[.,]",
    re.IGNORECASE,
)


def _em_numero(texto: str) -> int | None:
    """ "27" e "vinte e sete" viram 27. Palavra desconhecida vira None, e não um palpite."""
    if texto.isdigit():
        return int(texto)
    if texto.lower() in MESES:
        return MESES.index(texto.lower()) + 1
    milhar = 2000 if texto.lower().startswith("dois mil") else 0
    palavras = texto.lower().removeprefix("dois mil").split()
    partes = [POR_EXTENSO.get(p) for p in palavras if p != "e"]
    return None if not partes or None in partes else milhar + sum(partes)


def extrair_data_assinatura(texto: str) -> date | None:
    """Só vale data com o rótulo de assinatura.

    A data de publicação e o rótulo solto "Data:" ficam de fora: nenhum dos dois diz que o
    contrato foi assinado naquele dia.
    """
    achado = DATA_EM_NUMEROS.search(texto) or DATA_POR_EXTENSO.search(texto)
    if not achado:
        return None
    ano, mes, dia = (_em_numero(achado[parte]) for parte in ("ano", "mes", "dia"))
    try:
        return date(ano, mes, dia)
    except (TypeError, ValueError):  # palavra desconhecida ou data que não existe
        return None


ROTULO_DE_VALOR = re.compile(
    r"\bValor(?:es)?(?P<qual> global(?: estimado| m[áa]ximo| do contrato|(?P<do_ato> do aditivo))?"
    r"| total| anual)?\s*:",
    re.IGNORECASE,
)
DINHEIRO = re.compile(
    r"(?P<ate>\bat[ée] )?R\$\s*(?P<numero>\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)", re.I
)
# "Valor Global: Até 1.201.727,04" aparece sem o R$; os centavos garantem que é dinheiro
SEM_CIFRA = re.compile(r"^(?P<ate>at[ée] )?(?P<numero>\d{1,3}(?:\.\d{3})+,\d{2})", re.IGNORECASE)
# "passa de R$ 10 para R$ 12": o valor do contrato depois do ato é o segundo
VALOR_NOVO = re.compile(r"\b(?:para|corresponder a)(?: para)? (?=(?:at[ée] )?R\$)", re.IGNORECASE)
# "Valor: o valor mensal é de R$ 10 e o valor global de R$ 120": interessa do "global" em diante
PARTE_GLOBAL = re.compile(
    r"\b(?:valor|pre[çc]o|import[âa]ncia|o) (?:total|global)\b(?! mensal)|\bo contrato passa\b",
    re.IGNORECASE,
)
VALOR_ANUAL = re.compile(r"\bvalor anual\b", re.IGNORECASE)
MENSAL = re.compile(r"^mensal|\b(?:valor|pagamento)(?: total)? mensal", re.IGNORECASE)
SO_A_DIFERENCA = re.compile(r"reajuste|acr[ée]scim|supress|redu[çc]", re.IGNORECASE)
TOTAL_NO_OBJETO = re.compile(r"no valor (?:total|global) de (?=(?:at[ée] )?R\$)", re.IGNORECASE)


def extrair_valor(texto: str) -> tuple[Decimal | None, bool]:
    """Valor global do contrato depois do ato, e se ele é um teto ("até R$").

    Valor mensal e valor do ajuste não são o valor do contrato, então não entram.
    """
    # primeiro os que dizem "global" ou "total"; o global só do aditivo é o segundo
    rotulos = sorted(
        ROTULO_DE_VALOR.finditer(texto), key=lambda r: (not r["qual"], bool(r["do_ato"]))
    )
    for rotulo in rotulos:
        trecho = _ate_o_proximo_rotulo(texto, rotulo.end())
        if not rotulo["qual"]:
            mensal = MENSAL.search(trecho)
            # sem valor mensal por perto, o anual costuma ser só uma parcela do total
            parte_global = PARTE_GLOBAL.search(trecho) or (mensal and VALOR_ANUAL.search(trecho))
            if parte_global:
                trecho = trecho[parte_global.start() :]
            elif mensal:
                continue
        novo = list(VALOR_NOVO.finditer(trecho))
        if novo:
            dinheiro = DINHEIRO.search(trecho, novo[-1].end())
        elif not rotulo["qual"] and SO_A_DIFERENCA.search(trecho):
            continue  # "Valor: reajuste de R$ 6.712,60" é só a diferença
        else:
            dinheiro = DINHEIRO.search(trecho) or SEM_CIFRA.search(trecho)
        if dinheiro:
            return _em_decimal(dinheiro["numero"]), bool(dinheiro["ate"])

    no_objeto = TOTAL_NO_OBJETO.search(texto)
    if no_objeto:
        dinheiro = DINHEIRO.match(texto, no_objeto.end())
        if dinheiro:
            return _em_decimal(dinheiro["numero"]), bool(dinheiro["ate"])
    return None, False


def _em_decimal(numero: str) -> Decimal | None:
    """Decimal e não float, porque dinheiro não pode perder centavo. Zero não é valor."""
    valor = Decimal(numero.replace(".", "").replace(",", "."))
    return valor.quantize(Decimal("0.01")) if valor else None


def extrair(bloco: Bloco) -> Extrato:
    objeto = extrair_objeto(bloco.texto)
    tipo = extrair_tipo(bloco.cabecalho, objeto, bloco.texto)
    numero, contrato_original = extrair_numeros(tipo, bloco, objeto or "")
    partes = separar_partes(bloco.texto)
    modalidade, numero_modalidade = extrair_modalidade(bloco)
    valor, valor_e_teto = extrair_valor(bloco.texto)
    return Extrato(
        objeto=objeto,
        tipo=tipo,
        numero=numero,
        contrato_original=contrato_original,
        orgao=partes.orgao,
        contratada=partes.contratada,
        cnpj=partes.cnpj,
        pessoa_fisica=partes.pessoa_fisica,
        modalidade=modalidade,
        numero_modalidade=numero_modalidade,
        processo=extrair_processo(bloco),
        data_assinatura=extrair_data_assinatura(bloco.texto),
        valor=valor,
        valor_e_teto=valor_e_teto,
    )
