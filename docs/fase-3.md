# Fase 3: classificação

Em andamento. Pronto: o guia, o sorteio e a leitura dos rótulos. Falta rotular, treinar e medir.

## A amostra

```bash
python -m contratos_obras sortear-rotulos
python -m contratos_obras conferir-rotulos
```

São 282 objetos, tirados dos 1.792 contratos de 2026. As regras para decidir cada um estão em [guia-de-rotulagem.md](guia-de-rotulagem.md).

| Faixa | Na amostra | Contratos que representa | Como entrou |
|---|---|---|---|
| Com termo de obra | 132 | 182 | todos os grupos de objetos parecidos, até três de cada |
| Vizinhança de obra | 90 | 147 | sorteio entre os que falam em calha, pintura, via, demolição e afins |
| Resto | 60 | 1463 | sorteio entre todos os outros |

**Por que não um sorteio simples.** Só 182 dos 1.792 têm termo de obra. Em 282 sorteados viriam cerca de 29, pouco para cinco categorias.

**O peso.** Cada caso guarda quantos contratos da base representa. Com ele dá para calcular o resultado na distribuição real, e não só na amostra reforçada.

**Objetos parecidos.** A mesma reforma sai para dezenas de escolas, mudando só o nome. Objetos com semelhança de cosseno de 0,6 ou mais sobre TF-IDF recebem o mesmo grupo. Na separação entre treino e teste, o grupo inteiro vai para um lado só. Os que só diferem em números entram uma vez.

**O que o sorteio do resto já mostrou.** No primeiro sorteio apareceram "concreto betuminoso" e "microdrenagem", que a lista de palavras não pegava. Elas entraram na faixa de vizinhança, e a amostra foi refeita antes de qualquer rótulo.

## Quem rotula

Uma pessoa, o autor do projeto. A planilha vai sem sugestão de categoria e sem dizer a faixa, para não puxar a resposta.
