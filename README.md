# contratos-obras

API pública de consulta a contratos de obras da Prefeitura de Curitiba. Os contratos são extraídos do diário oficial, classificados com PLN e guardados em PostgreSQL.

**Em construção.** Pronto até aqui: a estrutura, o corte do diário em blocos e a conferência da fonte de dados. Ainda não há banco, classificador nem API.

## Fonte

Os textos vêm da API pública do [Querido Diário](https://queridodiario.ok.org.br), que republica diários oficiais municipais. O que foi medido na fonte, e o que isso muda no projeto, está em [docs/fase-0.md](docs/fase-0.md).

Para refazer a medição (usa a internet e guarda os diários em `dados/cache`):

```bash
python scripts/conferir_fonte.py
python scripts/conferir_fonte.py --por-mes
```

## Desenvolvimento

Requer Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
ruff check .
ruff format --check .
pytest
```

Os testes não usam a internet. Os de download sobem um servidor na própria máquina.

## Origem do código

`src/contratos_obras/extracao/fatiar.py` veio do [extrato-contratos](https://github.com/robertfxbr/extrato-contratos), com as mesmas regras de corte. Aquele projeto extrai campos com um modelo de linguagem e não extrai o objeto do contrato. Este usa regex e parte do objeto para classificar.
