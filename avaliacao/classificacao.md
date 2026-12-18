# Resultado da classificação

Gerado por `python -m contratos_obras medir-classificador --escrever`. Não edite à mão.

Os rótulos foram dados por um modelo de linguagem, sem conferência humana. As notas
dizem o quanto cada classificador concorda com ele.

- Treino: 139 objetos publicados antes de 2026-08-01
- Teste: 129 publicados depois, de grupos que o treino não viu
- Fora do teste: 14 publicados depois, de grupos que o treino viu

## Comparação

| Classificador | F1 macro, validação no treino | F1 macro, teste |
|---|---|---|
| Palavras-chave | não se aplica | 0,81 |
| TF-IDF, sem filtro de stop words, sem stemming | 0,70 | 0,71 |
| TF-IDF, sem filtro de stop words, com stemming (escolhida) | 0,71 | 0,75 |
| TF-IDF, com filtro de stop words, sem stemming | 0,67 | 0,72 |
| TF-IDF, com filtro de stop words, com stemming | 0,68 | 0,76 |

A variante do TF-IDF é escolhida pela validação, sem olhar o teste.

Palavras-chave menos TF-IDF escolhido: 0,06, com intervalo de 95% de -0,08 a 0,20. A diferença cabe no acaso.

## Por categoria, no teste

| Palavras-chave | Precisão | Revocação | F1 | Casos |
|---|---|---|---|---|
| `obra_nova` | 0,42 | 0,62 | 0,50 | 8 |
| `reforma_manutencao` | 0,89 | 0,94 | 0,92 | 18 |
| `infraestrutura_viaria` | 0,77 | 1,00 | 0,87 | 10 |
| `projeto_engenharia` | 0,82 | 0,90 | 0,86 | 10 |
| `nao_obra` | 0,96 | 0,86 | 0,90 | 83 |

| TF-IDF escolhido | Precisão | Revocação | F1 | Casos |
|---|---|---|---|---|
| `obra_nova` | 1,00 | 0,62 | 0,77 | 8 |
| `reforma_manutencao` | 0,54 | 0,72 | 0,62 | 18 |
| `infraestrutura_viaria` | 0,67 | 0,60 | 0,63 | 10 |
| `projeto_engenharia` | 0,89 | 0,80 | 0,84 | 10 |
| `nao_obra` | 0,90 | 0,89 | 0,90 | 83 |

## Matriz de confusão das palavras-chave, no teste

Linha é o rótulo, coluna é o que o classificador disse.

| | `obra_nova` | `reforma_manutencao` | `infraestrutura_viaria` | `projeto_engenharia` | `nao_obra` |
|---|---|---|---|---|---|
| `obra_nova` | 5 | 1 | 1 | 0 | 1 |
| `reforma_manutencao` | 0 | 17 | 0 | 0 | 1 |
| `infraestrutura_viaria` | 0 | 0 | 10 | 0 | 0 |
| `projeto_engenharia` | 0 | 0 | 0 | 9 | 1 |
| `nao_obra` | 7 | 1 | 2 | 2 | 71 |

## Estimativa na distribuição real

Os 143 objetos depois do corte, com os repetidos, representam 1111 contratos.
Cada um conta pelo número de contratos que representa.

| Classificador | F1 macro | Acerto |
|---|---|---|
| Palavras-chave | 0,78 | 97,7% |
| TF-IDF escolhido | 0,71 | 86,5% |

| Palavras-chave | Precisão | Revocação | F1 | Contratos |
|---|---|---|---|---|
| `obra_nova` | 0,39 | 0,62 | 0,48 | 8 |
| `reforma_manutencao` | 0,95 | 0,84 | 0,89 | 49 |
| `infraestrutura_viaria` | 0,52 | 1,00 | 0,68 | 11 |
| `projeto_engenharia` | 0,81 | 0,91 | 0,86 | 11 |
| `nao_obra` | 1,00 | 0,99 | 0,99 | 1031 |
