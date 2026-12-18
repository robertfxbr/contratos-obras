# Fase 2: banco

Medido em 18/12/2026, sobre os diários de 01/01 a 15/12/2026.

## Como encher o banco

```bash
docker compose up -d --wait
python -m contratos_obras carregar
```

O `carregar` cria as tabelas, se for preciso, e lê os diários que o `coletar` já deixou em `dados/`. Na primeira vez e na segunda, com os mesmos diários:

| Tabela | Primeira carga | Segunda carga |
|---|---|---|
| diarios | 186 | 0 |
| orgaos | 13 | 0 |
| empresas | 1855 | 0 |
| contratos | 1792 | 0 |
| aditivos | 1667 | 0 |

Outros 160 extratos parecem ser com pessoa física e ficam de fora.

A carga roda numa transação só. Se algo falhar no meio, o banco fica como estava. Quando uma regra de extração muda, `carregar --refazer` esvazia as tabelas e carrega tudo de novo, porque a carga comum não mexe no que já entrou.

## Contrato e aditivo em tabelas separadas

O valor publicado num aditivo costuma ser o valor do contrato depois da mudança, ou o de um novo período. Somar as duas tabelas contaria o mesmo dinheiro mais de uma vez.

Em `aditivos` entra tudo o que mexe num contrato existente: aditivo, apostilamento, rescisão e os reajustes e acertos de contas em que o diário não diz qual é o documento. A coluna `documento` guarda o nome, quando há. A coluna `tipo` diz o que mudou:

| Tipo | Quantidade | Quando |
|---|---|---|
| `prazo` | 749 | o extrato fala em prorrogar ou renovar |
| `valor` | 473 | fala em reajuste, repactuação, acréscimo ou supressão |
| `prazo_e_valor` | 288 | fala nos dois |
| `outro` | 157 | não fala em nenhum, como na troca de gestor |

O plano previa três tipos. O quarto entrou porque 288 extratos mudam as duas coisas, e escolher uma delas esconderia a outra. O acerto desta coluna ainda não foi medido contra casos conferidos.

## Ligação entre aditivo e contrato

Três coisas têm que bater: órgão, número do contrato e contratada.

Só órgão e número dariam ligação errada. O município tem uma numeração por fundo, e o contrato 747 do Fundo da Saúde é com um hospital, enquanto o 747 do Fundo de Abastecimento é com uma indústria de alimentos. A regra recusou 14 aditivos assim. Entre eles pode haver algum em que a empresa só mudou de nome, e esse fica sem ligação.

No nome da contratada, a comparação aceita erro de digitação e nome mais comprido: "Wolter Kluwer" e "Wolters Kluwer" são a mesma empresa.

| Medida | Quantidade |
|---|---|
| Aditivos, apostilamentos e rescisões | 1667 |
| Citam o número do contrato original | 1596 |
| Ligados a um contrato da base | 95 |

**São poucos porque a base só tem 2026.** A maioria altera contrato de anos anteriores, que não foi coletado. O número original fica guardado em `contrato_original`, e as ligações são refeitas a cada carga. Se diários mais antigos entrarem depois, os aditivos se ligam sozinhos.

## Busca textual

```bash
python -m contratos_obras buscar obra
python -m contratos_obras buscar '"obra de pavimentação"'
```

O dicionário português do Postgres não resolve tudo. Ele trata como palavras diferentes "pavimentação" e "pavimentacao", "construção" e "construções", "obra" e "obras", "imóvel" e "imóveis". A função `texto_de_busca`, criada na migration, tira o acento e desfaz esses plurais antes. Ela é usada no objeto e no termo buscado.

O índice é GIN, sobre uma coluna que o próprio Postgres calcula. Com isso o índice não tem como ficar diferente do objeto.

O que ela não faz: "pavimentar" não encontra "pavimentação", e erro de digitação do diário continua escondendo o contrato.

## Outras decisões

- **Digest único:** sai do texto do extrato. O mesmo texto em dois diários entra uma vez só, com o link do primeiro.
- **Órgão:** as 170 grafias viraram 13 nomes. Quase todas eram o município com uma secretaria junto. O texto publicado fica em `orgao_publicado`, para a secretaria não se perder.
- **Empresa:** é o par nome e CNPJ. Só o CNPJ não serve, porque a maioria dos extratos não traz, e um deles saiu publicado com duas empresas diferentes. Assim, 69 nomes aparecem em mais de uma linha, e quem consulta deve agrupar pela coluna `chave`.
- **CPF:** quatro extratos publicam CPF de gestor ou fiscal no objeto. A carga troca por "[CPF omitido]".
- **Categoria:** já tem coluna, junto com quem classificou e a versão. O banco recusa categoria sem esses dois. Quem preenche é a Fase 3.
- **PostgreSQL 17 na porta 5433:** muita gente já tem um PostgreSQL na 5432. A porta só atende a própria máquina.
- **Testes em PostgreSQL de verdade:** SQLite não tem busca em português nem coluna `tsvector`. Os testes criam o banco `contratos_teste` e apagam no fim.

## O que a carga mostrou da extração

Ao procurar contratos publicados depois do próprio aditivo, apareceram três. Eram uma prorrogação, uma extinção e um acerto de contas, lidos como contrato novo. A regra do tipo foi corrigida. Na Fase 3, o sorteio para rotular achou mais cinco, escritos com erro no diário, como "Adirtivo" e "Termo de Extição". Ao todo, 34 extratos do ano passaram de contrato para alteração. Os 43 casos do gabarito continuam certos, mas nenhum deles tinha esse formato: a medição da Fase 1 não teria mostrado o erro.

## Limites conhecidos

- **Republicação:** quando um contrato sai de novo com uma correção, o texto muda e os dois ficam na base. São 22 números repetidos com o mesmo órgão e a mesma contratada, em 45 linhas. A [Fase 4](fase-4.md#contrato-republicado) marca quais são republicação.
- **Data impossível:** 3 extratos trazem assinatura depois da publicação. É erro do diário, e a data ficou como saiu.
- **FAS com barra:** "7056/01" e "322/01" parecem aditivos pelo número, mas o texto se apresenta como contrato. Ficaram como contrato.
