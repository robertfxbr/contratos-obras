# Fase 0: o que a fonte mostrou

Medido em 18/12/2026, sobre os diários de 01/01 a 15/12/2026. As tabelas saem de `scripts/conferir_fonte.py`, que existe só na tag `fase-0`, junto com o fatiador que gerou estes números:

```bash
git checkout fase-0
python scripts/conferir_fonte.py
git checkout main
```

Na Fase 1 o fatiador passou a ler outros formatos, e os números atuais estão em [fase-1.md](fase-1.md).

## Os 30 diários mais recentes

`python scripts/conferir_fonte.py`

| Medida | Valor |
|---|---|
| Diários no período com "extrato de contrato" | 186 |
| Blocos únicos na amostra | 764 |
| Blocos com valor em R$ | 615 |
| Blocos com "Até R$" | 373 |
| Blocos com termo de obra | 47 |
| Objetos de obra sem os quase idênticos | 27 |

"Termo de obra" é contagem por palavra-chave, sem conferência humana. Inclui erros conhecidos, como locação de imóvel com "área construída".

## Um diário por mês

`python scripts/conferir_fonte.py --por-mes`

| Medida | Valor |
|---|---|
| Diários lidos | 12 |
| Blocos únicos | 230 |
| Blocos com valor em R$ | 197 |
| Blocos com termo de obra | 30 |
| Objetos de obra sem os quase idênticos | 23 |

A proporção de termos de obra foi de 13%, contra 6% na amostra recente. Um terço desses 30 blocos saiu do diário de 08/12, então 12 diários não bastam para fixar a taxa do ano. A conclusão é só que ela varia bastante conforme o dia.

## Contratos que o fatiador não lê

O corte procura "Partes:". Nos 30 diários recentes, estes contratos usam outro formato e ficaram de fora:

| Formato | Contratos |
|---|---|
| Fundação Cultural | 475 |
| Contratante/Contratada (URBS e outros) | 25 |
| PARTES/OBJETO em maiúsculas (Câmara e outros) | 16 |
| CONTRATO: Nº (COHAB) | 2 |

A contagem é aproximada, feita por padrão de texto. Nos 12 diários espalhados pelo ano, a Fundação Cultural aparece 7 vezes. O volume do fim do ano vem da programação de Natal.

## O que muda no plano

- **Poucos exemplos distintos de obra.** Os 47 candidatos viram 27 quando os quase idênticos são agrupados. Categoria rara pode ficar sem exemplos suficientes para teste.
- **O gabarito herdado não tem o campo objeto.** Os 13 casos precisam desse campo conferido à mão antes de medir a extração.
- **"Até R$" é teto.** Aparece em 373 blocos e precisa de uma coluna própria no banco, para ninguém somar teto como gasto.
- **A API falha com frequência.** O download repete cada pedido até 5 vezes, com espera crescente.
