# Fase 4: API

```bash
docker compose up -d --wait
python -m contratos_obras carregar
python -m contratos_obras classificar
python -m contratos_obras servir
```

A documentação abre em `http://localhost:8000/docs`, com os campos já preenchidos. `--porta` muda a porta.

| Endpoint | O que devolve |
|---|---|
| `GET /contratos` | lista paginada, com filtro por categoria, órgão, período, faixa de valor e busca |
| `GET /contratos/{id}` | um contrato, com os aditivos e o link do diário |
| `GET /contratos/{id}/semelhantes` | contratos de objeto parecido |
| `GET /resumo` | quantidade e valor por categoria e mês |
| `GET /contratos.xlsx` | os mesmos filtros da lista, em Excel |
| `GET /saude` | se a API e o banco respondem |

## Contrato republicado

O diário publica o mesmo contrato de novo quando corrige algo. O contrato 27454 saiu em 09/02 com valor de R$ 20.695.560,00 e, no dia seguinte, com R$ 440.616,49. Somar os dois contaria um erro já corrigido.

Duas linhas são o mesmo contrato quando batem órgão, número, contratada e objeto. Vale a última publicação que traz valor, porque algumas saem cortadas antes dele. A antiga continua no banco, com `substituido_por` apontando para a que vale, e não entra na lista, no resumo nem na planilha. A marcação é refeita a cada carga.

Dos 1.792 contratos, 16 foram substituídos e **1.776 valem**.

O número sozinho não serve. O 27757 aparece em dois serviços diferentes, e o 28097 em dois lotes com valores próprios. Na dúvida, os dois ficam.

## Como ler os valores

- **`valor_teto` e `valor_fechado` saem separados.** "Até R$" é um limite. O total dos tetos é de R$ 2,05 bilhões e o dos valores fechados, de R$ 1,23 bilhão. Nenhum dos dois é gasto: o diário publica o contrato, e não o pagamento.
- **Aditivo não entra na soma.** O valor dele costuma ser o do contrato já alterado.
- **`sem_valor` conta o que falta.** São 291 contratos sem valor global publicado. Filtrar por valor deixa esses de fora.
- **O mês é o da publicação.** Todo contrato tem essa data. A de assinatura falta em parte deles.

## Decisões

- **Só leitura, garantido pelo banco.** Não há rota que escreva, e as conexões abrem em modo somente leitura. Se alguém criar uma rota de escrita por engano, o Postgres recusa.
- **Parâmetro desconhecido dá erro 422.** Com `categorias=obra_nova`, no plural, a API poderia ignorar o filtro e devolver tudo. A pessoa leria o total errado sem perceber.
- **Filtro válido sem resultado devolve lista vazia**, com código 200. Id que não existe dá 404.
- **Semelhantes ficam na memória.** São menos de dois mil objetos, e refazer os vetores é rápido. O índice se refaz quando a base muda.
- **Excel com no máximo 2.000 linhas.** A aba "Sobre" diz quantos contratos foram achados e quantos couberam. Texto do diário que comece com `=` fica como texto, e não vira fórmula.
- **60 pedidos por minuto e por endereço.** `LIMITE_POR_MINUTO` muda o número. `/saude` fica fora do limite, porque a hospedagem a consulta o tempo todo.
- **6 planilhas por minuto e por endereço.** Uma planilha completa gasta muito mais processador que uma consulta, e com o limite geral um visitante só ocuparia mais da metade de um núcleo. `LIMITE_EXCEL_POR_MINUTO` muda o número. A planilha também conta no limite geral.
- **XlsxWriter no lugar do openpyxl.** A planilha sai igual, célula a célula, com menos da metade do processador. O openpyxl ficou só nos testes, para abrir o arquivo e conferir.
- **Rótulo vale para objetos iguais.** O sorteio pegou um de cada grupo de objetos que só diferem em números, e o irmão recebia a regra automática. Agora recebe o rótulo. Com isso, 326 contratos têm categoria vinda de rótulo. A nota do classificador não muda, porque ela é medida só na regra.

## Testes

Todos os endpoints têm teste, com filtro inválido e resultado vazio, em PostgreSQL de verdade e sem internet. O `/docs` também foi aberto no navegador. Foi assim que apareceu um erro que os testes não viam: os exemplos estavam descritos, mas os campos abriam vazios. O teste agora confere o formato que o Swagger preenche.

## Limites conhecidos

- **Semelhança compara palavras, e não sentido.** Funciona bem com as reformas de escola, que repetem o texto. Com objeto raro, devolve pouca coisa útil: o concreto betuminoso do contrato 27788 traz serviço de motorista, com nota 0,17. Nota baixa quer dizer que não há parecido. A qualidade desta lista não foi medida.
- **Republicação com objeto diferente passa.** O 578 e o 1261 saíram com o texto cortado ou alterado e aparecem duas vezes. A cópia está sem valor, então a soma não muda, mas a contagem sim.
- **Um reajuste entrou como contrato.** É o 013/2025, duas vezes, com R$ 14.588,64 em cada.
- **O id muda com `carregar --refazer`.** Para guardar uma referência, use o número e o link do diário.
- **O limite de pedidos vale para um processo só**, na memória. Atrás de um proxy, todos os visitantes podem parecer o mesmo endereço. Isso precisa ser configurado na publicação.
- **`obra_nova` é a categoria mais fraca.** A lista traz projetos sociais no meio. Veja a [Fase 3](fase-3.md).
