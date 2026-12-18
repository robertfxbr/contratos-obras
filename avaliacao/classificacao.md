# Resultado da classificação

Gerado por `python -m contratos_obras medir-classificador --escrever`. Não edite à mão.

Os rótulos foram dados por um modelo de linguagem. Uma pessoa conferiu 53 dos 282
e respondeu antes de ver o rótulo.

- Concordância na primeira resposta: 26 de 53
- Rótulos trocados depois da conferência: 2
- Kappa de Cohen, que desconta o acaso: 0,24

- Treino: 139 objetos publicados antes de 2026-08-01
- Teste: 129 publicados depois, de grupos que o treino não viu
- Fora do teste: 14 publicados depois, de grupos que o treino viu

## Comparação

| Classificador | F1 macro, validação no treino | F1 macro, teste |
|---|---|---|
| Palavras-chave | não se aplica | 0,82 |
| TF-IDF, sem filtro de stop words, sem stemming | 0,69 | 0,68 |
| TF-IDF, sem filtro de stop words, com stemming (escolhida) | 0,70 | 0,73 |
| TF-IDF, com filtro de stop words, sem stemming | 0,67 | 0,71 |
| TF-IDF, com filtro de stop words, com stemming | 0,67 | 0,78 |

A variante do TF-IDF é escolhida pela validação, sem olhar o teste.

Palavras-chave menos TF-IDF escolhido: 0,09, com intervalo de 95% de -0,05 a 0,24. A diferença cabe no acaso.

## Por categoria, no teste

| Palavras-chave | Precisão | Revocação | F1 | Casos |
|---|---|---|---|---|
| `obra_nova` | 0,42 | 0,71 | 0,53 | 7 |
| `reforma_manutencao` | 0,95 | 0,95 | 0,95 | 19 |
| `infraestrutura_viaria` | 0,77 | 1,00 | 0,87 | 10 |
| `projeto_engenharia` | 0,82 | 0,90 | 0,86 | 10 |
| `nao_obra` | 0,96 | 0,86 | 0,90 | 83 |

| TF-IDF escolhido | Precisão | Revocação | F1 | Casos |
|---|---|---|---|---|
| `obra_nova` | 0,80 | 0,57 | 0,67 | 7 |
| `reforma_manutencao` | 0,54 | 0,68 | 0,60 | 19 |
| `infraestrutura_viaria` | 0,67 | 0,60 | 0,63 | 10 |
| `projeto_engenharia` | 0,89 | 0,80 | 0,84 | 10 |
| `nao_obra` | 0,90 | 0,89 | 0,90 | 83 |

## Matriz de confusão das palavras-chave, no teste

Linha é o rótulo, coluna é o que o classificador disse.

| | `obra_nova` | `reforma_manutencao` | `infraestrutura_viaria` | `projeto_engenharia` | `nao_obra` |
|---|---|---|---|---|---|
| `obra_nova` | 5 | 0 | 1 | 0 | 1 |
| `reforma_manutencao` | 0 | 18 | 0 | 0 | 1 |
| `infraestrutura_viaria` | 0 | 0 | 10 | 0 | 0 |
| `projeto_engenharia` | 0 | 0 | 0 | 9 | 1 |
| `nao_obra` | 7 | 1 | 2 | 2 | 71 |

## Estimativa na distribuição real

Os 143 objetos depois do corte, com os repetidos, representam 1111 contratos.
Cada um conta pelo número de contratos que representa.

| Classificador | F1 macro | Acerto |
|---|---|---|
| Palavras-chave | 0,79 | 97,8% |
| TF-IDF escolhido | 0,69 | 86,4% |

| Palavras-chave | Precisão | Revocação | F1 | Contratos |
|---|---|---|---|---|
| `obra_nova` | 0,39 | 0,71 | 0,51 | 7 |
| `reforma_manutencao` | 0,98 | 0,84 | 0,90 | 50 |
| `infraestrutura_viaria` | 0,52 | 1,00 | 0,68 | 11 |
| `projeto_engenharia` | 0,81 | 0,91 | 0,86 | 11 |
| `nao_obra` | 1,00 | 0,99 | 0,99 | 1031 |
