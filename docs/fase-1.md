# Fase 1: coleta e extração

Medido em 18/12/2026, sobre os diários de 01/01 a 15/12/2026.

## O que sai dos diários

```bash
python -m contratos_obras coletar --desde 2026-01-01 --ate 2026-12-15
python -m contratos_obras resumo
```

| Medida | Quantidade |
|---|---|
| Diários | 186 |
| Extratos únicos | 3619 |
| Com termo de obra no objeto | 264 |
| Valor é teto (Até R$) | 1741 |
| Parecem ser com pessoa física | 160 |

"Termo de obra" é contagem por palavra-chave. Quem decide o que é obra é a classificação, na Fase 3. O resumo também conta os campos que saíram vazios, e vazio aqui tem dois motivos possíveis: o diário não publicou, ou a regra não achou. Só a conferência à mão separa um do outro.

## Quanto acerta

A tabela por campo, com os erros, está em [avaliacao/relatorio.md](../avaliacao/relatorio.md) e sai de:

```bash
python -m contratos_obras avaliar --escrever
```

| Grupo | Casos | Acerto somando os campos |
|---|---|---|
| Casos novos, que não orientaram as regras | 30 | 97,4% |
| Casos que orientaram as regras | 13 | 99,5% |

O número que conta é o primeiro. Os campos mais fracos nos casos novos são valor (27 de 30), número, contratada e "Até R$" (28 de 30 cada). Nenhum campo foi inventado. Os erros continuam na lista, e nenhuma regra foi mudada depois da medição.

Com 30 casos, um erro a mais ou a menos muda 3,3 pontos no campo. A tabela aponta onde a extração falha, sem precisão de casa decimal.

## Quem conferiu

Os 11 campos herdados dos 13 casos antigos já vinham conferidos do projeto de origem. Todo o resto foi conferido pelo Claude, um modelo de linguagem, a pedido do autor: ele anotou as respostas lendo só o texto publicado e depois comparou com a extração. O mesmo modelo ajudou a escrever as regras, então pode repetir um engano nos dois lados. Uma segunda conferência, feita por uma pessoa, ainda não aconteceu.

## Como os 30 casos foram escolhidos

- As regras foram escritas olhando o gabarito antigo, os 30 diários mais recentes, de 29/10 a 15/12/2026, e um diário por mês.
- Os 30 casos saem de janeiro a setembro, pulando os dias já olhados.
- 10 dos 30 têm termo de obra, porque no sorteio puro viriam dois ou três. A taxa de acerto, portanto, é a desta amostra reforçada, e não uma estimativa para o diário inteiro.
- Contrato que parece ser com pessoa física não entra no sorteio. A lista foi relida antes de ir para o repositório.

```bash
python -m contratos_obras amostrar --desde 2026-01-01 --ate 2026-09-30 --fora \
  2026-01-15 2026-02-10 2026-03-20 2026-04-14 2026-05-15 \
  2026-06-16 2026-07-16 2026-08-06 2026-08-14 2026-09-21
python -m contratos_obras conferencia
```

O segundo comando cria `avaliacao/conferencia.html`, que abre direto no navegador. Os campos já vêm preenchidos com o que a extração achou, o que acelera o trabalho e também puxa quem confere a concordar. Por isso um caso só conta depois de marcado como conferido.

## Decisões

- **Formatos lidos:** "Partes:" (a maioria), "Contratante/Contratada" (URBS), rótulos em maiúsculas (Câmara) e o ato da COHAB, que traz o objeto antes das partes.
- **A Fundação Cultural fica de fora.** Ela publica em outro formato e, nos 30 diários recentes, soma cerca de 475 contratos, quase todos de artistas para a programação de Natal. Não ajudam numa consulta de obras, e muitos são com pessoa física.
- **Ata de registro de preços fica de fora.** Ela fixa preço para compras futuras, sem contratar nada.
- **Objeto sai como foi publicado**, até o próximo rótulo, sem resumo nem correção.
- **Data de assinatura** só vale com rótulo de assinatura. A data de publicação e o rótulo solto "Data:" não dizem quando o contrato foi assinado.
- **Valor** é o global. Valor mensal e valor do ajuste não entram. Em "passa de X para Y", vale Y.
- **Modalidade** só sai junto com o número. Sem ele, "credenciamento" pode ser só uma palavra do objeto.
- **Processo** sai como foi publicado, mesmo com dígito faltando, porque é assim que se encontra o contrato no diário.
- **CNPJ** só passa com dígito verificador certo. A maioria dos extratos não publica CNPJ.
- **Aditivo:** "nº 26616/01" é o primeiro aditivo do contrato 26616, e o número original fica num campo próprio.
- **Pessoa física** é suposição feita pelo nome. Serve para deixar o registro de fora, e pode errar nos dois sentidos.
