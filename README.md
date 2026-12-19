# contratos-obras

API pública de consulta a contratos de obras da Prefeitura de Curitiba. Os contratos são extraídos do diário oficial, classificados com PLN e guardados em PostgreSQL.

**Em construção.** Pronto até aqui: a coleta dos diários, a extração dos campos, o banco com busca textual, a classificação e a API, que por enquanto roda só na própria máquina.

## Fonte

Os textos vêm da API pública do [Querido Diário](https://queridodiario.ok.org.br), que republica diários oficiais municipais. As medições da fonte estão em [docs/fase-0.md](docs/fase-0.md).

## Coleta e extração

```bash
python -m contratos_obras coletar --desde 2026-01-01 --ate 2026-12-15
python -m contratos_obras resumo
```

A coleta usa a internet, baixa até três diários por vez e guarda os textos em `dados/`. A API cai com frequência. Se algum diário falhar, rode o mesmo comando: só o que falta é baixado.

De cada extrato saem objeto, tipo, número, contrato original, órgão, contratada, CNPJ, modalidade, processo, data de assinatura e valor. Campo que o diário não publica fica vazio. "Até R$" é teto, marcado à parte, e não deve ser somado como gasto.

## Banco

Requer Docker, ou um PostgreSQL 15 ou mais novo com o endereço em `DATABASE_URL`.

```bash
docker compose up -d --wait
python -m contratos_obras carregar
python -m contratos_obras buscar "reforma de escola"
```

A carga cria as tabelas e pode ser repetida: a segunda vez não insere nada. Com os diários de 2026 até 15/12, são 1.792 contratos e 1.667 aditivos, apostilamentos e rescisões, em tabelas separadas. **Não some as duas:** o valor do aditivo costuma ser o do contrato já alterado.

Só 95 das alterações estão ligadas a um contrato, porque a maioria mexe em contrato de anos anteriores, fora da base. As regras e os limites estão em [docs/fase-2.md](docs/fase-2.md).

Dos contratos, 16 foram publicados de novo com alguma correção. A API mostra e soma só a publicação que vale.

## Classificação

```bash
python -m contratos_obras classificar
python -m contratos_obras medir-classificador
```

Cada contrato vira `obra_nova`, `reforma_manutencao`, `infraestrutura_viaria`, `projeto_engenharia` ou `nao_obra`. Uma regra de palavras-chave concorreu com TF-IDF e regressão logística. Ela teve F1 macro de 0,82 no teste, contra 0,73. A diferença cabe no acaso, e ficou a regra por ser mais simples.

**Os rótulos foram dados por um modelo de linguagem, o Claude.** Uma pessoa conferiu 53 dos 282 e, antes de ver o rótulo, concordou em 26. Os outros 229 não têm conferência humana. O mesmo modelo escreveu a regra, o que a favorece na comparação. A categoria mais fraca é `obra_nova`, com F1 de 0,53 em 7 casos.

O relatório completo está em [avaliacao/classificacao.md](avaliacao/classificacao.md), e as decisões em [docs/fase-3.md](docs/fase-3.md).

## API

```bash
python -m contratos_obras servir
```

Abra `http://localhost:8000/docs`. Os campos já vêm preenchidos com um exemplo. Também dá para chamar direto:

```bash
curl "http://localhost:8000/contratos?categoria=reforma_manutencao&busca=escola"
curl "http://localhost:8000/resumo?categoria=infraestrutura_viaria"
curl -o obras.xlsx "http://localhost:8000/contratos.xlsx?categoria=obra_nova"
```

A API só lê. Ela separa valor fechado de teto e aceita 60 pedidos por minuto de cada endereço, dos quais até 6 planilhas. **Nenhum valor prova pagamento:** o diário publica o contrato, e não o gasto. Os endpoints, as decisões e os limites estão em [docs/fase-4.md](docs/fase-4.md).

## Avaliação da extração

```bash
python -m contratos_obras avaliar
```

O acerto por campo, com a lista de erros, está em [avaliacao/relatorio.md](avaliacao/relatorio.md). Na medição em 30 casos que não tinham orientado as regras, a extração acertou 97,4% dos campos. O mais fraco foi o valor, com 27 de 30. Os erros foram corrigidos depois, e por isso o relatório atual, com 100% em 43 casos, já não mede texto inédito. Os casos foram conferidos por um modelo de linguagem, sem segunda conferência humana até agora. As decisões e os limites estão em [docs/fase-1.md](docs/fase-1.md).

## Desenvolvimento

Requer Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
docker compose up -d --wait
ruff check .
ruff format --check .
pytest
```

Os testes não usam a internet. Os de download sobem um servidor na própria máquina, e os do banco criam um banco à parte no PostgreSQL e o apagam no fim.

## Origem do código

O ponto de partida foi o [extrato-contratos](https://github.com/robertfxbr/extrato-contratos). De lá vieram a primeira versão de `extracao/fatiar.py`, depois reescrita para ler outros formatos, e os 13 casos de `avaliacao/gabarito.jsonl`, adaptados para os campos deste projeto. Aquele projeto extrai campos com um modelo de linguagem e não extrai o objeto do contrato. Este usa regex e parte do objeto para classificar.
