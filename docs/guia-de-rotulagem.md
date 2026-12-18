# Guia de rotulagem

Como decidir a categoria de cada objeto em `avaliacao/rotulos.csv`. Os exemplos foram inventados ou adaptados, para não antecipar a resposta de nenhum caso da amostra.

## Como preencher

1. Abra `avaliacao/rotulos.csv` no Excel ou no LibreOffice.
2. Escreva na coluna `categoria` o número ou o nome da categoria. `3` e `infraestrutura_viaria` valem a mesma coisa.
3. Se ficou em dúvida, escolha a mais provável e anote o motivo em `observacao`.
4. Salve no mesmo formato, CSV. Não precisa terminar de uma vez, nem seguir a ordem.

Não mude as colunas `n` e `objeto`. Para ver quanto falta e se há algo errado:

```bash
python -m contratos_obras conferir-rotulos
```

## As categorias

| Nº | Categoria | O que entra |
|---|---|---|
| 1 | `obra_nova` | Construir ou ampliar o que não existia: prédio, praça, quadra, rede de drenagem, muro de contenção |
| 2 | `reforma_manutencao` | Reformar, consertar ou conservar o que já existe e faz parte do imóvel ou do espaço: telhado, pintura, piso, elétrica, quadra, praça, galeria |
| 3 | `infraestrutura_viaria` | Obra nova ou conserto em via pública: pavimentação, calçada, ponte, viaduto, trincheira, passarela, estação de ônibus, sinalização de rua |
| 4 | `projeto_engenharia` | O que se entrega é papel: projeto, estudo, sondagem, laudo, fiscalização de obra, consultoria de engenharia ou arquitetura |
| 5 | `nao_obra` | Todo o resto |

## Como decidir

Pergunte nesta ordem e pare no primeiro "sim":

1. **O contrato entrega só papel ou consultoria de engenharia?** É `4`.
2. **Alguém vai construir, reformar ou consertar algo fixo no lugar?** Se não, é `5`.
3. **O que muda é a própria via: pista, calçada, ponte, estação, sinalização?** É `3`, tanto faz se é novo ou conserto. Drenagem que só passa por baixo da rua segue para a próxima pergunta.
4. **O resultado é algo que não existia?** É `1`. Se já existia, é `2`.

Decida pelo que será feito, e não pelas palavras. "Serviço comum de engenharia" aparece em contrato de poda de árvore.

## Casos de fronteira

| Situação | Categoria | Por quê |
|---|---|---|
| Projeto e execução no mesmo contrato | a da execução | o resultado final é a obra |
| Várias coisas no mesmo contrato | a principal | a que dá nome ao contrato ou vem primeiro |
| Implantar drenagem numa rua, sem refazer a rua | `1` | a obra é a rede, não a via |
| Pavimentar uma rua, com drenagem incluída | `3` | o principal é a via |
| Desentupir ou recuperar drenagem que já existe, mesmo em rua | `2` | conserva o que existe |
| Ampliar um prédio | `1` | a parte nova não existia |
| Reformar e ampliar ao mesmo tempo | `2` | na dúvida, vale o que já existia |
| Quadra nova numa praça antiga | `1` | a quadra não existia |
| Implantar algo novo e reformar a praça inteira | `2` | o principal é a praça |
| Só demolição | `2` | mexe no que existe, sem construir |
| Revitalizar | `2` em prédio, quadra e praça; `3` em rua | não cria nada novo |
| Calha, forro, piso, divisória: instalar ou trocar | `2` | passa a fazer parte do imóvel |
| Elevador, ar-condicionado, semáforo, câmera: instalar ou manter | `5` | é equipamento, mesmo preso no prédio |
| Pintar ou implantar faixa e placa de rua | `3` | faz parte da via |
| Comprar material de construção, sem instalar | `5` | é compra |
| Poda, jardinagem, roçada, limpeza, coleta de entulho | `5` | é conservação de rotina, sem obra |
| Segurança do trabalho, seguro, locação de imóvel | `5` | a área construída só descreve o imóvel |
| Termo de fomento ou convênio que paga uma reforma | `2` | vale o que será feito, e não o tipo de documento |
| Termo de fomento sem dizer que há obra | `5` | não suponha pelo nome do projeto |
| Assessoria para aprovar projeto ou licitar obra | `4` | é trabalho técnico sobre a obra |
| Objeto curto demais para saber | `5`, com observação | o classificador só vai ter o mesmo texto |

## Se mudar de ideia

As regras acima são uma proposta, e quem rotula decide. Se uma delas não servir, mude aqui primeiro e só depois nos rótulos, para os casos iguais receberem a mesma resposta. O comando `conferir-rotulos` lista objetos parecidos que ficaram com categorias diferentes.
