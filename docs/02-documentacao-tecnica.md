# ReparaTech ERP — Documentação Técnica (1ª VA)

**Disciplina:** Sistemas de Informação e Tecnologias — UFAPE, 2026.2
**Aluno:** _(preencher)_
**Sistema publicado:** _(URL do Streamlit Community Cloud)_
**Repositório:** _(URL do GitHub)_

---

## 1. Descrição do sistema

### 1.1 Contexto

A **ReparaTech** é uma assistência técnica fictícia de pequeno porte, em Garanhuns (PE). Ela conserta smartphones, tablets e notebooks, vende acessórios e peças no balcão e compra mercadoria de distribuidores.

Antes do sistema, o controle era feito em papel e planilha, o que causava quatro problemas:

- aparelhos se perdiam na fila;
- não se sabia quais peças foram usadas em cada conserto;
- o estoque não batia;
- o dono não sabia se lucrava mais com serviços ou com a venda de produtos.

### 1.2 Objetivo

Oferecer um ERP simplificado que registre, de forma integrada e rastreável, as operações centrais da empresa: atendimento técnico, vendas, compras, estoque e financeiro. A base de dados gerada deve ser consistente e servir para a análise gerencial (BI) da 2ª VA.

### 1.3 Escopo implementado

| Área | Funcionalidades |
|---|---|
| Autenticação | Login com conta Google (OIDC), vínculo com usuário do sistema, 4 perfis de acesso, menu filtrado por perfil, log de auditoria |
| Cadastros | Clientes, aparelhos, fornecedores, produtos, serviços e tabelas auxiliares (marcas, modelos, categorias, locais de estoque, formas de pagamento, categorias financeiras). Cada um com cadastro, edição, consulta e remoção (ou inativação) |
| Operacional | Ordens de serviço: recepção → diagnóstico → orçamento → aprovação → execução → entrega; reprovação com taxa; garantia; cancelamento; linha do tempo; comprovantes de entrada e de entrega |
| Vendas | Orçamento, venda direta, desconto com alçada, parcelamento, comprovante, cancelamento com estorno |
| Compras | Pedido com itens e frete, recebimento com nota fiscal, cancelamento de pedido |
| Estoque | Saldos, alerta de reposição, extrato de movimentações (livro-razão), ajuste de inventário, conferência automática |
| Financeiro | Contas a receber e a pagar (geradas automaticamente), baixas totais ou parciais, despesas avulsas parceladas, fluxo de caixa realizado e previsto |
| Administração | Usuários e perfis, parâmetros de negócio, consulta ao log de operações |

**Fora do escopo:** emissão de nota fiscal eletrônica, integração bancária, devolução de compra ao fornecedor e folha de pagamento. A folha entra apenas como despesa lançada.

---

## 2. Módulos

### 2.1 Visão geral

```mermaid
flowchart LR
    AUT["Autenticação e<br/>Controle de Acesso"]
    CAD["Cadastros"]
    OPE["Operacional<br/>(Ordens de Serviço)"]
    VEN["Vendas"]
    COM["Compras"]
    EST["Estoque"]
    FIN["Financeiro"]
    BI["BI (2ª VA)"]

    CAD --> OPE & VEN & COM
    COM -->|entrada + custo médio| EST
    VEN -->|saída| EST
    OPE -->|saída de peças| EST
    COM -->|contas a pagar| FIN
    VEN -->|contas a receber| FIN
    OPE -->|contas a receber| FIN
    EST & FIN & OPE & VEN & COM -.-> BI
    AUT -.->|usuário em todas as operações| CAD & OPE & VEN & COM & EST & FIN
```

### 2.2 Papel de cada módulo

| Módulo | Papel | Principais entidades | Perfis com acesso |
|---|---|---|---|
| **Autenticação e controle de acesso** | Identifica o usuário pela conta Google, define o que cada perfil pode fazer e registra quem fez cada operação | `usuario`, `log_operacao`, `parametro` | Todos (gestão: Administrador) |
| **Cadastros** | Mantém as entidades que servem de base para os demais módulos | `cliente`, `aparelho`, `fornecedor`, `produto`, `servico` e tabelas auxiliares | Conforme a entidade |
| **Operacional** | Atividade principal da empresa: o conserto de aparelhos, do recebimento à entrega | `ordem_servico`, `os_servico`, `os_peca`, `os_historico_status` | Administrador, Atendente, Técnico |
| **Vendas** | Vendas de balcão de acessórios e peças | `venda`, `venda_item` | Administrador, Atendente |
| **Compras** | Aquisição de mercadoria dos fornecedores | `compra`, `compra_item` | Administrador, Financeiro |
| **Estoque** | Controla quantidade, custo e localização dos produtos por meio de um livro-razão | `movimentacao_estoque` (+ saldo em `produto`) | Todos consultam; ajuste: Administrador |
| **Financeiro** | Consolida o impacto monetário das operações | `conta_receber`, `conta_pagar`, `baixa` | Administrador, Financeiro |

### 2.3 Perfis de acesso

| Perfil | O que faz |
|---|---|
| Administrador | Tudo, inclusive usuários, parâmetros, ajuste de inventário, desconto acima do limite e cancelamento de venda finalizada |
| Atendente | Recepção (abre OS, registra a decisão do cliente, entrega e devolve), vendas, cadastro de clientes e aparelhos |
| Técnico | Bancada (diagnóstico, orçamento, execução e conclusão); consulta ao estoque |
| Financeiro | Compras, fornecedores, produtos, contas a pagar e a receber, fluxo de caixa |

---

## 3. Modelo de dados

São 26 tabelas no PostgreSQL. O script completo, com restrições, triggers e views, está em [`db/schema.sql`](../db/schema.sql).

### 3.1 Diagrama entidade-relacionamento

```mermaid
erDiagram
    USUARIO ||--o{ LOG_OPERACAO : registra
    CLIENTE ||--o{ APARELHO : possui
    MARCA ||--o{ MODELO_APARELHO : tem
    MODELO_APARELHO ||--o{ APARELHO : "é modelo de"
    MODELO_APARELHO |o--o{ PRODUTO : "compatível com"
    CATEGORIA_PRODUTO ||--o{ PRODUTO : classifica
    LOCAL_ESTOQUE |o--o{ PRODUTO : armazena

    CLIENTE ||--o{ ORDEM_SERVICO : solicita
    APARELHO ||--o{ ORDEM_SERVICO : "é consertado em"
    USUARIO |o--o{ ORDEM_SERVICO : "técnico de"
    ORDEM_SERVICO |o--o{ ORDEM_SERVICO : "garantia de"
    ORDEM_SERVICO ||--o{ OS_SERVICO : contem
    SERVICO ||--o{ OS_SERVICO : "orçado em"
    ORDEM_SERVICO ||--o{ OS_PECA : utiliza
    PRODUTO ||--o{ OS_PECA : "aplicado em"
    ORDEM_SERVICO ||--o{ OS_HISTORICO_STATUS : "linha do tempo"

    CLIENTE |o--o{ VENDA : compra
    VENDA ||--|{ VENDA_ITEM : contem
    PRODUTO ||--o{ VENDA_ITEM : "vendido em"

    FORNECEDOR ||--o{ COMPRA : fornece
    COMPRA ||--|{ COMPRA_ITEM : contem
    PRODUTO ||--o{ COMPRA_ITEM : "comprado em"

    PRODUTO ||--o{ MOVIMENTACAO_ESTOQUE : movimenta
    COMPRA |o--o{ MOVIMENTACAO_ESTOQUE : origina
    VENDA |o--o{ MOVIMENTACAO_ESTOQUE : origina
    ORDEM_SERVICO |o--o{ MOVIMENTACAO_ESTOQUE : origina

    CATEGORIA_FINANCEIRA ||--o{ CONTA_RECEBER : classifica
    CATEGORIA_FINANCEIRA ||--o{ CONTA_PAGAR : classifica
    VENDA |o--o{ CONTA_RECEBER : gera
    ORDEM_SERVICO |o--o{ CONTA_RECEBER : gera
    CLIENTE |o--o{ CONTA_RECEBER : deve
    COMPRA |o--o{ CONTA_PAGAR : gera
    FORNECEDOR |o--o{ CONTA_PAGAR : "credor de"
    CONTA_RECEBER ||--o{ BAIXA : "recebida em"
    CONTA_PAGAR ||--o{ BAIXA : "paga em"
    FORMA_PAGAMENTO ||--o{ BAIXA : meio

    PRODUTO {
        int id PK
        varchar sku UK
        varchar tipo "PECA | ACESSORIO"
        numeric preco_venda
        numeric custo_medio "RN07"
        int saldo_atual "mantido por trigger, >= 0"
        int estoque_minimo
    }
    ORDEM_SERVICO {
        int id PK
        int cliente_id FK
        int aparelho_id FK
        int tecnico_id FK
        varchar status "10 estados"
        numeric valor_servicos
        numeric valor_pecas
        numeric valor_total "calculado"
        bool em_garantia
        date garantia_ate
        timestamptz data_abertura
        timestamptz data_entrega
    }
    MOVIMENTACAO_ESTOQUE {
        bigint id PK
        int produto_id FK
        varchar tipo "6 tipos"
        int quantidade "+ entrada / - saida"
        int saldo_apos
        numeric custo_unitario
        timestamptz criado_em
        int criado_por FK
    }
    CONTA_RECEBER {
        int id PK
        int venda_id FK
        int os_id FK
        int parcela
        numeric valor
        numeric valor_recebido "<= valor"
        date data_vencimento
        varchar status
    }
    BAIXA {
        bigint id PK
        int conta_receber_id FK
        int conta_pagar_id FK
        numeric valor
        timestamptz data_baixa
    }
```

### 3.2 Principais entidades

| Entidade | Descrição | Observações de modelagem |
|---|---|---|
| `usuario` | Pessoa que usa o sistema (vinculada a um e-mail Google) | Perfil por `CHECK`; e-mail único e em minúsculas |
| `cliente` | Pessoa física ou jurídica atendida | CPF/CNPJ único; formato validado por `CHECK` |
| `aparelho` | Aparelho de um cliente (marca/modelo, IMEI) | Um aparelho pode ter várias OS (histórico) |
| `produto` | Peça ou acessório | `saldo_atual` não pode ser negativo (`CHECK`) e só muda por movimentação |
| `servico` | Catálogo de mão de obra | Preço e tempo estimado |
| `ordem_servico` | O atendimento técnico | `valor_total` é coluna calculada; `os_origem_id` liga o retorno em garantia à OS original |
| `os_historico_status` | Cada mudança de etapa da OS, com data e usuário | Imutável; base para calcular o "tempo em cada etapa" no BI |
| `venda` / `compra` | Cabeçalho das operações comerciais | Status com datas coerentes (`CHECK`) |
| `movimentacao_estoque` | Livro-razão do estoque | Imutável; sinal coerente com o tipo; origem obrigatória (compra, venda, OS ou justificativa) |
| `conta_receber` / `conta_pagar` | Títulos financeiros (uma linha por parcela) | Valor pago nunca maior que o valor do título (`CHECK`) |
| `baixa` | Pagamento ou recebimento efetivo | Imutável; é a base do fluxo de caixa realizado |
| `log_operacao` | Auditoria de todas as ações | Detalhes em `JSONB` |

### 3.3 Decisões de modelagem

1. **Estoque como livro-razão.** O saldo é a soma das movimentações. `produto.saldo_atual` é um valor em cache, mantido por um *trigger* a cada movimentação. A view `v_conferencia_estoque` compara os dois a qualquer momento, e a tela de saldos mostra o resultado dessa conferência.
2. **Histórico preservado.** Movimentações, baixas, histórico de OS e log não aceitam `UPDATE` nem `DELETE`, porque um *trigger* recusa a operação. Uma correção é feita por estorno ou cancelamento, nunca apagando o registro (RN09). Cadastros já usados em alguma operação são inativados em vez de excluídos (RN10).
3. **Temporalidade.** Toda operação guarda `timestamptz` e o usuário. A OS guarda as datas de cada marco (abertura, aprovação, conclusão, entrega) e a linha do tempo completa.
4. **Integridade no banco, além do código.** Chaves estrangeiras, `UNIQUE`, `CHECK` e *triggers* garantem as regras críticas mesmo se a aplicação falhar. São elas: estoque não negativo, baixa limitada ao saldo e coerência entre status e datas.
5. **Instantâneo de custo.** `venda_item.custo_unitario` e `os_peca.custo_unitario` guardam o custo médio do momento da saída. Assim a margem histórica não muda quando o custo médio muda depois.
6. **Views de apoio**, também usadas pelo BI: `v_conferencia_estoque`, `v_produtos_abaixo_minimo`, `v_fluxo_caixa_realizado` e `v_fluxo_caixa_previsto`.

---

## 4. Integração entre módulos

### 4.1 Matriz de impactos

| Operação (módulo de origem) | Estoque | Financeiro | Outros |
|---|---|---|---|
| Receber compra (Compras) | Entrada de cada item; recálculo do custo médio com o frete rateado | Contas a pagar, parceladas | Log |
| Finalizar venda (Vendas) | Saída de cada item; custo registrado no item | Contas a receber; à vista já nasce quitada | Comprovante, log |
| Cancelar venda finalizada (Vendas) | Estorno de cada item | Cancela as parcelas abertas; o valor já recebido vira **devolução ao cliente** (saída de caixa) | Log |
| Iniciar conserto (Operacional) | Saída das peças do orçamento | — | Histórico da OS |
| Entregar OS (Operacional) | — | Contas a receber de serviços e peças (nenhuma se estiver em garantia) | Início da garantia, comprovante |
| Devolver OS reprovada (Operacional) | — | Conta a receber da taxa de diagnóstico | Comprovante |
| Cancelar OS em execução (Operacional) | Estorno das peças aplicadas | — | Histórico |
| Ajuste de inventário (Estoque) | Movimentação de ajuste com justificativa | — | Log |
| Baixa de título (Financeiro) | — | Atualiza o valor pago e o status do título; entra no fluxo de caixa | Log |
| Despesa avulsa (Financeiro) | — | Contas a pagar mensais | Log |

### 4.2 Como as operações multi-módulo são executadas

Cada operação que afeta mais de um módulo roda numa **única transação** do banco: ou tudo é gravado, ou nada é. Exemplo do recebimento de uma compra (`erp/services/compras.py`):

```python
with transacao() as conn:
    compra = repo.bloquear(conn, compra_id)          # trava o pedido (SELECT ... FOR UPDATE)
    for item in itens:                               # ESTOQUE
        estoque.entrada_compra(conn, ..., custo_com_frete_rateado, ...)
    repo.marcar_recebida(conn, ...)                  # COMPRAS
    financeiro.gerar_pagar(conn, ...)                # FINANCEIRO
    auditoria.registrar(conn, ...)                   # AUDITORIA
# commit no fim do bloco; qualquer erro desfaz tudo (rollback)
```

O módulo de origem nunca escreve direto nas tabelas dos outros módulos. Ele chama as funções de serviço do módulo dono da informação, como `estoque.saida()` e `financeiro.gerar_receber()`, passando a mesma conexão. Assim as regras de cada módulo ficam num lugar só.

### 4.3 Fluxo principal: ordem de serviço

```mermaid
sequenceDiagram
    actor A as Atendente
    actor T as Técnico
    participant OS as Operacional
    participant E as Estoque
    participant F as Financeiro

    A->>OS: abrir(cliente, aparelho, defeito)
    T->>OS: iniciar_diagnostico()
    T->>OS: registrar_orcamento(serviços, peças)
    A->>OS: registrar_decisao(aprovado)
    T->>OS: iniciar_execucao()
    OS->>E: saida(peças) — RN01
    T->>OS: concluir()
    A->>OS: entregar(forma de pagamento, parcelas)
    OS->>F: gerar_receber(valor_total) — à vista já quitado
    Note over OS: garantia_ate = entrega + 90 dias (RN05)
```

### 4.4 Estados da ordem de serviço

```mermaid
stateDiagram-v2
    [*] --> ABERTA
    ABERTA --> EM_DIAGNOSTICO
    EM_DIAGNOSTICO --> AGUARDANDO_APROVACAO: orçamento
    AGUARDANDO_APROVACAO --> EM_DIAGNOSTICO: revisão
    AGUARDANDO_APROVACAO --> APROVADA
    AGUARDANDO_APROVACAO --> REPROVADA
    APROVADA --> EM_EXECUCAO: peças saem do estoque
    EM_EXECUCAO --> PRONTA
    PRONTA --> ENTREGUE: gera conta a receber
    REPROVADA --> DEVOLVIDA: cobra taxa de diagnóstico
    ABERTA --> CANCELADA
    EM_DIAGNOSTICO --> CANCELADA
    AGUARDANDO_APROVACAO --> CANCELADA
    APROVADA --> CANCELADA
    EM_EXECUCAO --> CANCELADA: estorna peças
    ENTREGUE --> [*]
    DEVOLVIDA --> [*]
    CANCELADA --> [*]
```

As transições permitidas ficam no dicionário `TRANSICOES` (`erp/services/ordens_servico.py`). Qualquer outra é recusada (RN03).

---

## 5. Regras de negócio

A coluna "Onde é garantida" indica a camada responsável. **S** significa a camada de serviço (Python) e **BD** significa o banco de dados (restrição ou *trigger*).

| ID | Regra | Justificativa | Onde é garantida |
|---|---|---|---|
| RN01 | Não é possível vender nem aplicar em OS uma quantidade maior que o saldo | Evita vender o que não existe | S (`estoque.saida`) + BD (`CHECK saldo_atual >= 0`, *trigger* com trava de linha) |
| RN02 | A OS só entra em execução depois que o orçamento é aprovado | O cliente precisa autorizar o custo | S (`iniciar_execucao`) |
| RN03 | O status da OS segue o fluxo definido | Rastreabilidade do processo | S (`TRANSICOES`) + histórico imutável |
| RN04 | Orçamento reprovado gera taxa de diagnóstico (parâmetro) | Remunera o tempo de bancada | S (`registrar_decisao`, `devolver`) |
| RN05 | Garantia de 90 dias após a entrega (parâmetro) | CDC, art. 26, II | S (`entregar`, `abrir`) |
| RN06 | OS de garantia não cobra mão de obra nem peças | Cumprimento da garantia | S (`registrar_orcamento`) |
| RN07 | Recebimento de compra recalcula o custo médio ponderado, com frete rateado | Margem real por produto | S (`estoque.custo_medio_ponderado`, `compras.ratear_frete`) |
| RN08 | Desconto acima do limite (padrão 10%) só com administrador | Controle de margem | S (`comercial.validar_desconto`) |
| RN09 | Operações concluídas não são editadas; correção por cancelamento com estorno | Histórico para auditoria e BI | S + BD (*triggers* de imutabilidade) |
| RN10 | Cadastro já usado é inativado em vez de excluído | Integridade referencial | S (`remover_ou_inativar` com SAVEPOINT) + BD (FK) |
| RN11 | CPF/CNPJ únicos e com dígitos verificadores válidos | Evita cadastros duplicados ou errados | S (`validacao.documento`) + BD (`UNIQUE`, `CHECK`) |
| RN12 | Baixa não pode passar do saldo do título; baixa parcial é permitida | Consistência financeira | S (`financeiro.baixar`) + BD (`CHECK`, *trigger*) |
| RN13 | Produto no estoque mínimo ou abaixo dele gera alerta | Apoio à reposição | BD (view) + telas |
| RN14 | Toda operação registra usuário e data/hora | Rastreabilidade | S (`auditoria.registrar`) + colunas `criado_por`/`criado_em` |
| RN15 | Cada perfil acessa só as suas funções | Controle de acesso | Interface (menu) + S (`exigir_perfil`) |
| RN16 | Produto só é removido ou inativado com saldo zero | Não esconder mercadoria física | S |
| RN17 | Saldo e custo médio não são editáveis no cadastro | Todo valor de estoque tem origem rastreável | S + interface |
| RN18 | Categorias financeiras do sistema não são removidas nem mudam de tipo | Preserva a integração com o financeiro | S |
| RN19 | Dinheiro, Pix e débito são sempre à vista | Coerência com o meio de pagamento | S |
| RN20 | IMEI com dígito verificador válido (Luhn); cliente com telefone | Identificação correta; canal de contato | S |
| RN21 | Venda a prazo exige cliente identificado | Saber a quem cobrar | S |
| RN22 | Cancelar venda finalizada só com administrador | Movimenta estoque e dinheiro | S |
| RN23 | Compra só é cancelada antes do recebimento | Depois, a mercadoria e a dívida já existem | S |
| RN24 | Títulos de venda, OS ou compra só são cancelados pela origem | Coerência entre os módulos | S |
| RN25 | Nenhuma operação com data futura ou anterior à etapa anterior do processo | Cronologia confiável para o BI | S (`tempo.momento_operacao`, `_transicionar`) |
| RN26 | As peças saem do estoque ao iniciar o conserto e voltam se a OS for cancelada | O estoque reflete a bancada | S |

Os parâmetros (prazo de garantia, taxa de diagnóstico e desconto máximo) podem ser alterados pelo administrador na tela **Parâmetros**, sem mudar código.

---

## 6. Arquitetura

### 6.1 Tecnologias

| Camada | Tecnologia | Motivo |
|---|---|---|
| Interface | Streamlit (`st.navigation`, formulários, `data_editor`) | Exigência da disciplina; interface web em Python |
| Autenticação | `st.login` com Google (OpenID Connect) | Exigência; não armazenamos senhas |
| Acesso a dados | SQLAlchemy Core + psycopg2, com SQL explícito | O SQL fica visível e documentável; transações e travas de linha (`FOR UPDATE`) sob controle |
| Banco | PostgreSQL no Supabase | Exigência; *triggers*, `CHECK`, JSONB e views |
| Hospedagem | Streamlit Community Cloud + GitHub | Exigência; deploy contínuo a partir do repositório |

### 6.2 Camadas

```
app.py                     login → usuário do sistema → menu por perfil
views/        INTERFACE    uma página por funcionalidade; só exibe e coleta dados
erp/services/ NEGÓCIO      regras (RNxx), permissões, transações, integração entre módulos
erp/repositories/ DADOS    SQL de cada entidade, sem regra de negócio
erp/db.py                  conexão, transação, fuso horário
db/schema.sql BANCO        tabelas, restrições, triggers, views
```

Uma ação segue sempre o mesmo caminho: **página → service → repository → banco**. As páginas nunca executam SQL, e os services não dependem do Streamlit. Por isso as regras foram testadas sem interface, e o mesmo código foi usado pelo simulador de operação.

### 6.3 Decisões de arquitetura

- **Regras em duas linhas de defesa.** A camada de serviço valida e dá mensagens claras ao usuário. O banco garante as invariantes críticas mesmo se houver erro no código ou acesso concorrente.
- **Concorrência.** Operações que leem e alteram saldos travam a linha (`SELECT … FOR UPDATE`), o que impede duas vendas simultâneas da última unidade.
- **Segurança no Supabase.** *Row Level Security* habilitado em todas as tabelas e views com `security_invoker`. A API pública do Supabase não expõe dados; só a aplicação, que conecta como dona das tabelas, tem acesso. As credenciais ficam em `st.secrets`, fora do Git.
- **Fuso horário.** A conexão usa `America/Recife`, já que o servidor e o banco rodam em UTC. Vencimentos e relatórios usam a data local.
- **Configuração sem código.** Os parâmetros de negócio ficam em tabela, e as permissões ficam declaradas no menu (`erp/ui/navegacao.py`).

### 6.4 Organização de arquivos

```
├── app.py
├── erp/
│   ├── db.py, tempo.py, perfis.py, excecoes.py, validacao.py
│   ├── repositories/   aparelhos, auditoria, auxiliares, base, clientes, compras, estoque,
│   │                   financeiro, fornecedores, ordens_servico, painel, parametros,
│   │                   produtos, servicos, usuarios, vendas
│   ├── services/       aparelhos, auxiliares, cadastro_base, clientes, comercial, compras,
│   │                   estoque, financeiro, fornecedores, ordens_servico, parametros,
│   │                   produtos, servicos, usuarios, vendas
│   └── ui/             componentes, comprovantes, navegacao, operacoes, titulos
├── views/              admin/, cadastros/, compras/, estoque/, financeiro/, operacional/,
│                       vendas/, inicio.py
├── db/                 schema.sql, seed.sql, reset.sql
├── scripts/            init_db.py, simular_operacao.py
└── docs/               definição do negócio, documentação técnica
```

---

## 7. Dados gerados para a 2ª VA

Toda operação gera registros datados e ligados entre si. Com isso dá para responder, por exemplo:

- **Faturamento e margem** por mês, separando serviço e produto (`conta_receber` por categoria; custo em `venda_item` e `os_peca`).
- **Tempo médio de reparo** e tempo em cada etapa (`os_historico_status`).
- **Taxa de aprovação de orçamentos** e **taxa de retorno em garantia** por técnico (`ordem_servico.em_garantia`, `os_origem_id`).
- **Defeitos mais frequentes** por marca e modelo.
- **Giro de estoque**, rupturas e peças mais usadas (`movimentacao_estoque`).
- **Inadimplência** e **fluxo de caixa** previsto × realizado (`conta_receber`, `baixa`).
