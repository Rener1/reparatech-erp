# 1. Definição do negócio

> Rascunho da etapa 0. Serve de base para as seções "Descrição do sistema", "Módulos", "Integração" e "Regras de negócio" da documentação técnica.

## 1.1 A empresa

**ReparaTech Assistência Técnica** (nome fictício, pode mudar) é uma assistência técnica de pequeno porte que:

- **conserta** smartphones, tablets e notebooks (troca de tela, bateria, conector de carga, reparo de placa, limpeza após contato com líquido, software);
- **vende no balcão** acessórios (capas, películas, carregadores, cabos, fones) e peças avulsas;
- **compra** peças e acessórios de distribuidores.

A equipe tem atendentes (recepção e balcão), técnicos (bancada), uma pessoa no financeiro e o dono, que atua como administrador.

**Problema que o sistema resolve:** hoje o controle é feito em papel e planilha. Aparelhos se perdem na fila, não se sabe quais peças foram usadas em cada conserto, o estoque não bate e o dono não sabe se lucra mais com serviço ou com venda.

## 1.2 Perfis de usuário (controle de acesso)

Todos entram com a conta Google. O e-mail é vinculado a um perfil cadastrado no sistema. Um e-mail sem cadastro não acessa nada.

| Perfil | Acesso |
|---|---|
| Administrador | Tudo, inclusive usuários e ajustes de estoque |
| Atendente | Cadastros de clientes e aparelhos, vendas, abertura e entrega de OS |
| Técnico | Diagnóstico, orçamento e execução de OS; consulta ao estoque |
| Financeiro | Compras, contas a pagar e a receber, fluxo de caixa |

## 1.3 Processos de negócio

### P1 — Ordem de Serviço (módulo **Operacional**)

É a atividade principal da empresa.

```
Recepção → Diagnóstico → Orçamento → Aprovação ─┬─ Aprovado → Execução → Teste → Pronto → Entregue
                                                 └─ Reprovado → Devolução (cobra taxa de diagnóstico)
```

1. **Recepção:** o atendente registra o cliente, o aparelho (marca, modelo, IMEI ou nº de série), o defeito relatado, o estado físico e os acessórios deixados. A OS é aberta.
2. **Diagnóstico:** o técnico avalia o aparelho e registra o defeito constatado.
3. **Orçamento:** o técnico lança os serviços (mão de obra, a partir do catálogo) e as peças necessárias. O sistema calcula o total e verifica se há estoque.
4. **Aprovação:** o cliente aprova ou reprova. Se reprovar, a OS vai direto para a devolução e é cobrada a taxa de diagnóstico.
5. **Execução:** as peças aplicadas **saem do estoque**.
6. **Pronto / Entrega:** na entrega, o sistema gera a **conta a receber** e começa a contar a **garantia de 90 dias**.
7. **Garantia:** se o mesmo defeito voltar dentro do prazo, é aberta uma nova OS vinculada à original, sem cobrar mão de obra. As peças usadas viram custo da empresa.

Cada mudança de status é gravada em um histórico com data, hora e usuário.

### P2 — Vendas de balcão

Orçamento (opcional) → Venda → Faturamento → Comprovante

- Itens vendidos **saem do estoque**.
- Gera **conta a receber**. Se o pagamento é à vista (dinheiro ou Pix), a conta já nasce quitada. No cartão parcelado, gera uma conta por parcela.

### P3 — Compras

Pedido de compra ao fornecedor → Recebimento → Conferência

- O recebimento gera **entrada no estoque** e atualiza o **custo médio** do produto.
- O recebimento gera **conta a pagar** com vencimento ou parcelas.
- Um pedido cancelado antes do recebimento não gera nenhum efeito.

### P4 — Estoque

O saldo de cada produto é calculado a partir das **movimentações**. Tipos de movimentação:

| Tipo | Origem |
|---|---|
| Entrada por compra | Compras (recebimento) |
| Saída por venda | Vendas |
| Saída por OS | Operacional (execução) |
| Estorno | Cancelamento de venda ou OS |
| Ajuste de inventário | Administrador (contagem física) |

Cada produto tem uma localização (prateleira ou gaveta) e um estoque mínimo, que dispara um alerta de reposição.

### P5 — Financeiro

- **Contas a receber:** geradas por vendas e OS.
- **Contas a pagar:** geradas por compras e por despesas avulsas (aluguel, energia, internet), lançadas manualmente.
- **Baixa** (pagamento ou recebimento): total ou parcial, com data, forma de pagamento e usuário.
- **Fluxo de caixa:** o realizado (baixas) e o previsto (títulos em aberto por vencimento).
- Toda conta tem uma **categoria** (receita de serviço, receita de produto, compra de mercadoria, despesa fixa…), o que permite separar serviço de produto no BI.

## 1.4 Matriz de integração (evento → impacto)

| Evento | Estoque | Financeiro | Outros |
|---|---|---|---|
| Compra recebida | + entrada, recalcula custo médio | + conta a pagar | — |
| Venda finalizada | − saída | + conta a receber (ou recebida) | Comprovante |
| Venda cancelada | + estorno | Cancela ou estorna a conta a receber | — |
| Peça aplicada na OS | − saída | — | Custo da OS |
| OS entregue | — | + conta a receber (serviço + peças) | Inicia garantia |
| OS reprovada e devolvida | — | + conta a receber (taxa de diagnóstico) | — |
| OS em garantia entregue | — | Sem cobrança de mão de obra | Vincula à OS original |
| Ajuste de inventário | ± ajuste | — | Registro de quem ajustou |
| Despesa avulsa | — | + conta a pagar | — |

## 1.5 Regras de negócio

| ID | Regra | Justificativa |
|---|---|---|
| RN01 | Não é possível vender nem aplicar em OS uma quantidade maior que o saldo em estoque | Evita estoque negativo e venda do que não existe |
| RN02 | Uma OS só vai para **Execução** depois que o orçamento é aprovado | O cliente precisa autorizar o custo |
| RN03 | As transições de status da OS seguem o fluxo definido (não é possível pular etapas) | Garante rastreabilidade do processo |
| RN04 | A OS reprovada gera cobrança da taxa de diagnóstico (valor configurável, pode ser zero) | Remunera o tempo de bancada |
| RN05 | A garantia é de 90 dias a partir da entrega | Prazo do CDC (art. 26, II) para serviços duráveis |
| RN06 | Uma OS de garantia, dentro do prazo e vinculada à original, não cobra mão de obra | Cumprimento da garantia |
| RN07 | O recebimento de uma compra atualiza o custo médio ponderado do produto | Permite calcular a margem real |
| RN08 | Desconto acima de 10% só pode ser dado pelo Administrador | Controle de margem |
| RN09 | Uma venda ou OS concluída não é editada; a correção é feita por cancelamento com estorno | Preserva o histórico para auditoria e BI |
| RN10 | Cadastros com movimentação não são excluídos, apenas inativados | Integridade referencial e histórico |
| RN11 | CPF/CNPJ de clientes e fornecedores é único e validado | Evita cadastros duplicados |
| RN12 | A baixa de uma conta não pode passar do saldo em aberto; a baixa parcial é permitida | Consistência financeira |
| RN13 | Um produto abaixo do estoque mínimo gera alerta | Apoio à reposição |
| RN14 | Toda operação registra o usuário autenticado e a data e hora | Rastreabilidade (requisito do projeto) |
| RN15 | O usuário só acessa as funções permitidas ao seu perfil | Controle de acesso |
| RN16 | Um produto só pode ser removido ou inativado com saldo zero | Evita "esconder" mercadoria que ainda está fisicamente no estoque |
| RN17 | Saldo e custo médio não são editados no cadastro; mudam apenas por movimentações (compra, venda, OS, inventário) | Todo valor de estoque tem uma origem rastreável |
| RN18 | Categorias financeiras usadas nos lançamentos automáticos não podem ser removidas nem mudar de tipo | Garante a integração Vendas/OS/Compras → Financeiro |
| RN19 | Dinheiro, Pix e cartão de débito são sempre à vista (1 parcela) | Coerência com o funcionamento real desses meios |
| RN20 | Um IMEI (15 dígitos) tem o dígito verificador conferido (algoritmo de Luhn); o cliente precisa ter telefone | Evita erro de digitação na identificação do aparelho; o telefone é o canal para avisar que o aparelho está pronto |
| RN21 | Venda a prazo (cartão de crédito, boleto) exige cliente identificado | Sem cliente não há a quem cobrar |
| RN22 | Cancelar uma venda já finalizada é exclusivo do administrador | Cancelamento movimenta estoque e dinheiro: exige alçada |
| RN23 | Uma compra só pode ser cancelada antes do recebimento | Depois de recebida, a mercadoria já entrou e a dívida já existe |
| RN24 | Títulos gerados por venda, OS ou compra só são cancelados pela operação de origem | Mantém financeiro e operação sempre coerentes |
| RN25 | Nenhuma operação pode ter data futura, nem anterior à etapa anterior do mesmo processo | Preserva a cronologia usada nas análises temporais |
| RN26 | As peças do orçamento saem do estoque ao iniciar o conserto; se a OS for cancelada, voltam por estorno | O estoque reflete o que está fisicamente na bancada |

## 1.6 Entidades previstas (base para o MER)

- **Cadastros:** usuario, cliente, fornecedor, marca, modelo_aparelho, aparelho (do cliente), categoria_produto, produto, servico (catálogo de mão de obra), local_estoque, forma_pagamento, categoria_financeira
- **Compras:** compra, compra_item
- **Vendas:** venda, venda_item
- **Operacional:** ordem_servico, os_servico, os_peca, os_historico_status
- **Estoque:** movimentacao_estoque
- **Financeiro:** conta_pagar, conta_receber, baixa (pagamento ou recebimento)
- **Auditoria:** log_operacao

## 1.7 Indicadores que a base deve permitir (prévia da 2ª VA)

Servem para conferir se estamos gravando os dados certos desde já:

- Faturamento mensal (serviço × produto) e margem
- Ticket médio de OS e de venda
- Tempo médio de reparo (abertura → entrega) e tempo em cada etapa
- Taxa de aprovação de orçamentos
- Taxa de retorno em garantia, por técnico e por tipo de serviço
- Produtividade por técnico
- Defeitos mais comuns por marca e modelo
- Peças mais usadas, giro de estoque, produtos abaixo do mínimo
- Inadimplência e fluxo de caixa previsto × realizado
