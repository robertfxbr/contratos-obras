# Fase 3: classificação

Cada contrato recebe uma de cinco categorias, pela regra de palavras-chave. Ela empatou com o modelo treinado, e na dúvida fica a mais simples.

```bash
python -m contratos_obras medir-classificador
python -m contratos_obras classificar
```

O primeiro compara os classificadores e gera [avaliacao/classificacao.md](../avaliacao/classificacao.md). O segundo grava a categoria no banco. Rode-o de novo depois de cada `carregar`.

## Quem rotulou

O Claude, um modelo de linguagem, leu os 282 objetos e seguiu o guia. O autor do projeto escolheu esse caminho e depois conferiu 53 casos. Três consequências:

- **A nota mede sobretudo concordância com o modelo.** Dos 129 casos do teste, 31 passaram por uma pessoa.
- **Quem rotulou também escreveu a regra de palavras-chave**, depois de ler os textos de treino e de teste. Isso favorece a regra na comparação. O TF-IDF só viu o treino.
- **Quem rotulou conhecia a lista de palavras do sorteio.** A planilha não dizia a faixa de cada caso, mas a lista era do mesmo autor.

Os 29 casos em que houve dúvida têm o motivo na coluna `observacao` de `avaliacao/rotulos.csv`. A conferência começou por eles.

### A conferência humana

O autor conferiu os 29 casos de dúvida e mais 24 do teste, respondendo antes de ver o rótulo. Concordou em 26 dos 53. O kappa de Cohen, que desconta o acaso, foi de 0,24, uma concordância baixa. Mais da metade eram casos escolhidos por serem difíceis, mas houve divergência também em casos simples, e boa parte girou em torno da palavra "manutenção".

Depois de ver os dois rótulos, ele preferiu o seu em 10 casos. Oito contrariavam o guia, como calibração de aparelho marcada como reforma. Nesses, o autor decidiu seguir o guia, para que casos iguais tenham a mesma resposta. Dois rótulos mudaram: os casos 21 e 47. As primeiras respostas estão em `avaliacao/rotulos_conferidos.jsonl`.

### Como conferir

```bash
python -m contratos_obras pagina-de-rotulos
python -m contratos_obras aplicar-conferencia rotulos_conferidos.jsonl
python -m contratos_obras medir-classificador --escrever
```

O primeiro comando gera `avaliacao/conferencia_rotulos.html`, que abre direto no navegador. A pessoa responde antes de ver o rótulo do modelo, e só vê quando discorda. O segundo leva as respostas para a planilha e guarda o rótulo original em `avaliacao/rotulos_conferidos.jsonl`. Com isso, o relatório mostra a concordância entre os dois.

## O resultado

| Classificador | F1 macro no teste | F1 macro na distribuição real |
|---|---|---|
| Palavras-chave | 0,82 | 0,79 |
| TF-IDF com regressão logística | 0,73 | 0,69 |

**Por que ficou a regra.** A diferença de 0,09 cabe no acaso: o intervalo de 95% vai de -0,05 a 0,24. Com notas tão próximas, vale a que se lê e se corrige sem treinar nada.

**O ponto fraco é `obra_nova`.** No teste, a regra achou 5 das 7 e chamou de obra nova outros 7 contratos. Vários são termos de fomento com frases como "construção de narrativas". Nessa categoria o TF-IDF foi melhor, com F1 de 0,67 contra 0,53. A regra não foi corrigida por esses erros: corrigir olhando o teste inflaria a nota.

**O acerto de 97,8% na distribuição real engana.** Quase todos os contratos são `nao_obra`, e acertar esses é fácil. O F1 macro trata as cinco categorias por igual.

**Stop words e stemming.** Na validação cruzada, as quatro combinações ficaram entre 0,67 e 0,70, perto demais para dizer que uma é melhor. A escolhida foi a de stemming sem filtro. No teste, a de stemming com filtro foi melhor, com 0,78, mas escolher por isso seria escolher olhando o teste.

**Nenhuma categoria foi juntada.** A menor, `obra_nova`, tem 8 casos no treino e 7 no teste. É pouco, e a nota dela pode mudar bastante com outra amostra.

## A separação

O treino tem 139 objetos, publicados antes de 1º de agosto de 2026. O teste tem 129, publicados depois. A data foi escolhida antes de medir, para deixar ao menos 8 casos de cada categoria nos dois lados. A conferência levou um caso de `obra_nova` do teste para reforma. Outros 14 são posteriores, mas parecidos com algum do treino. Eles ficam fora do teste e entram só na estimativa da distribuição real, onde repetição existe.

## O limite no CI

O CI reprova se o F1 macro da regra no teste ficar abaixo de 0,78. A primeira medição deu 0,81, e a atual, 0,82. A folga permite corrigir um rótulo ou outro.

## No banco

| Categoria | Contratos de 2026 |
|---|---|
| `obra_nova` | 23 |
| `reforma_manutencao` | 139 |
| `infraestrutura_viaria` | 31 |
| `projeto_engenharia` | 31 |
| `nao_obra` | 1568 |

Os contratos rotulados guardam o rótulo, com `classificado_por` igual a `rotulo`. O mesmo vale para os que só diferem deles em números, e são 326 ao todo. A tabela inclui os contratos republicados. Os demais recebem a regra, com `palavras-chave`. `versao_classificador` muda sozinha quando a regra ou os rótulos mudam.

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
