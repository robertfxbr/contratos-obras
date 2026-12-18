# Avaliação da extração

Gerado por `python -m contratos_obras avaliar --escrever`. Não edite à mão.

**Errou**: extraiu um valor diferente. **Faltou**: estava no texto e saiu vazio. **Inventou**: o texto não trazia e saiu preenchido.

## Casos novos, que não orientaram as regras

30 casos, **97.4%** de acerto somando os campos.

| Campo | Acerto | Acertos / conferidos | Errou | Faltou | Inventou |
|---|---|---|---|---|---|
| `objeto` | 100.0% | 30/30 | 0 | 0 | 0 |
| `tipo` | 96.7% | 29/30 | 1 | 0 | 0 |
| `numero` | 93.3% | 28/30 | 0 | 2 | 0 |
| `contrato_original` | 100.0% | 30/30 | 0 | 0 | 0 |
| `orgao` | 96.7% | 29/30 | 1 | 0 | 0 |
| `contratada` | 93.3% | 28/30 | 2 | 0 | 0 |
| `cnpj` | 100.0% | 30/30 | 0 | 0 | 0 |
| `pessoa_fisica` | 100.0% | 30/30 | 0 | 0 | 0 |
| `modalidade` | 100.0% | 30/30 | 0 | 0 | 0 |
| `numero_modalidade` | 100.0% | 30/30 | 0 | 0 | 0 |
| `processo` | 100.0% | 30/30 | 0 | 0 | 0 |
| `data_assinatura` | 100.0% | 30/30 | 0 | 0 | 0 |
| `valor` | 90.0% | 27/30 | 1 | 2 | 0 |
| `valor_e_teto` | 93.3% | 28/30 | 2 | 0 | 0 |

| Caso | Campo | Tipo | Esperado | Obtido |
|---|---|---|---|---|
| `cwb-2026-01-07-51085c` | `numero` | faltou | 371 | (vazio) |
| `cwb-2026-01-07-51085c` | `valor` | faltou | 486408.00 | (vazio) |
| `cwb-2026-01-07-51085c` | `valor_e_teto` | errou | True | False |
| `cwb-2026-02-02-417b41` | `contratada` | errou | W TRADING SOLUTIONS EIRELI - ME | de outro lado a empresa W TRADING SOLUTIONS EIRELI - ME |
| `cwb-2026-02-02-417b41` | `valor` | errou | 873506.28 | 72792.19 |
| `cwb-2026-05-06-9859da` | `numero` | faltou | 7065 | (vazio) |
| `cwb-2026-05-06-9859da` | `contratada` | errou | ENCLIMAR ENGENHARIA DE CLIMATIZAÇÃO LTDA | de outro lado a empresa ENCLIMAR ENGENHARIA DE CLIMATIZAÇÃO LTDA |
| `cwb-2026-06-08-083a9e` | `tipo` | errou | aditivo | contrato |
| `cwb-2026-07-20-34e64d` | `orgao` | errou | MUNICÍPIO DE CURITIBA e a COMPANHIA DE HABITAÇÃO POPULAR DE CURITIBA - COHAB-CT | MUNICÍPIO DE CURITIBA |
| `cwb-2026-07-21-673102` | `valor` | faltou | 1600261.73 | (vazio) |
| `cwb-2026-07-21-673102` | `valor_e_teto` | errou | True | False |

## Casos que orientaram as regras

13 casos, **99.5%** de acerto somando os campos.

| Campo | Acerto | Acertos / conferidos | Errou | Faltou | Inventou |
|---|---|---|---|---|---|
| `objeto` | 92.3% | 12/13 | 1 | 0 | 0 |
| `tipo` | 100.0% | 13/13 | 0 | 0 | 0 |
| `numero` | 100.0% | 13/13 | 0 | 0 | 0 |
| `contrato_original` | 100.0% | 13/13 | 0 | 0 | 0 |
| `orgao` | 100.0% | 13/13 | 0 | 0 | 0 |
| `contratada` | 100.0% | 13/13 | 0 | 0 | 0 |
| `cnpj` | 100.0% | 13/13 | 0 | 0 | 0 |
| `pessoa_fisica` | 100.0% | 13/13 | 0 | 0 | 0 |
| `modalidade` | 100.0% | 13/13 | 0 | 0 | 0 |
| `numero_modalidade` | 100.0% | 13/13 | 0 | 0 | 0 |
| `processo` | 100.0% | 13/13 | 0 | 0 | 0 |
| `data_assinatura` | 100.0% | 13/13 | 0 | 0 | 0 |
| `valor` | 100.0% | 13/13 | 0 | 0 | 0 |
| `valor_e_teto` | 100.0% | 13/13 | 0 | 0 | 0 |

| Caso | Campo | Tipo | Esperado | Obtido |
|---|---|---|---|---|
| `cwb-2026-08-06-06` | `objeto` | errou | Aditivo nº 27668/01 ao Contrato de prestação de serviços celebrado em 23.06.2026. Pregão Eletrônico nº 021/2026 – SMM... | Aditivo nº 27668/01 ao Contrato de prestação de serviços celebrado em 23.06.2026. Pregão Eletrônico nº 021/2026 – SMM... |
