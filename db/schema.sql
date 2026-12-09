-- =====================================================================
-- ReparaTech ERP — Schema PostgreSQL (Supabase)
--
-- Princípios:
--   * Histórico preservado: transações concluídas não são apagadas nem
--     sobrescritas; correções viram cancelamento + estorno (RN09).
--   * Estoque é um livro-razão (movimentacao_estoque). O saldo em
--     produto.saldo_atual é mantido por trigger e nunca fica negativo (RN01).
--   * Toda operação registra data/hora (timestamptz) e o usuário (RN14).
--   * Cadastros com movimentação são inativados, não excluídos (RN10).
--
-- Execução: cole no SQL Editor do Supabase ou rode `python scripts/init_db.py`.
-- O script é idempotente apenas na primeira execução (use reset para recriar).
-- =====================================================================

SET client_min_messages = warning;

-- ---------------------------------------------------------------------
-- Função utilitária: mantém atualizado_em
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_set_atualizado_em() RETURNS trigger AS $$
BEGIN
    NEW.atualizado_em := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================
-- AUTENTICAÇÃO E CONTROLE DE ACESSO
-- =====================================================================
CREATE TABLE usuario (
    id              SERIAL PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    nome            VARCHAR(120) NOT NULL,
    perfil          VARCHAR(20)  NOT NULL
                    CHECK (perfil IN ('ADMIN', 'ATENDENTE', 'TECNICO', 'FINANCEIRO')),
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    ultimo_acesso   TIMESTAMPTZ,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CHECK (email = lower(email))
);

CREATE TABLE log_operacao (
    id              BIGSERIAL PRIMARY KEY,
    usuario_id      INT REFERENCES usuario(id),
    acao            VARCHAR(40)  NOT NULL,          -- CRIAR, ATUALIZAR, INATIVAR, FINALIZAR, CANCELAR, LOGIN...
    entidade        VARCHAR(40)  NOT NULL,          -- nome da tabela/entidade afetada
    entidade_id     BIGINT,
    detalhes        JSONB,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_log_operacao_entidade ON log_operacao (entidade, entidade_id);
CREATE INDEX ix_log_operacao_criado_em ON log_operacao (criado_em);

-- Parâmetros de negócio configuráveis (taxa de diagnóstico, garantia, desconto...)
CREATE TABLE parametro (
    chave           VARCHAR(60) PRIMARY KEY,
    valor           VARCHAR(255) NOT NULL,
    descricao       VARCHAR(255) NOT NULL,
    atualizado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_por  INT REFERENCES usuario(id)
);

-- =====================================================================
-- CADASTROS
-- =====================================================================
CREATE TABLE cliente (
    id              SERIAL PRIMARY KEY,
    tipo_pessoa     CHAR(1)      NOT NULL DEFAULT 'F' CHECK (tipo_pessoa IN ('F', 'J')),
    nome            VARCHAR(150) NOT NULL,
    cpf_cnpj        VARCHAR(14)  UNIQUE,            -- só dígitos (RN11)
    telefone        VARCHAR(20),
    email           VARCHAR(255),
    endereco        VARCHAR(255),
    bairro          VARCHAR(100),
    cidade          VARCHAR(100),
    uf              CHAR(2),
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    criado_por      INT REFERENCES usuario(id),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CHECK (cpf_cnpj IS NULL OR cpf_cnpj ~ '^[0-9]{11}$|^[0-9]{14}$'),
    CHECK (cpf_cnpj IS NULL OR (tipo_pessoa = 'F') = (length(cpf_cnpj) = 11))
);

CREATE TABLE fornecedor (
    id              SERIAL PRIMARY KEY,
    razao_social    VARCHAR(150) NOT NULL,
    nome_fantasia   VARCHAR(150),
    cnpj            VARCHAR(14)  NOT NULL UNIQUE CHECK (cnpj ~ '^[0-9]{14}$'),
    telefone        VARCHAR(20),
    email           VARCHAR(255),
    contato         VARCHAR(100),
    cidade          VARCHAR(100),
    uf              CHAR(2),
    prazo_entrega_dias INT CHECK (prazo_entrega_dias >= 0),
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    criado_por      INT REFERENCES usuario(id),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE marca (
    id              SERIAL PRIMARY KEY,
    nome            VARCHAR(60) NOT NULL UNIQUE,
    ativo           BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE modelo_aparelho (
    id              SERIAL PRIMARY KEY,
    marca_id        INT         NOT NULL REFERENCES marca(id),
    nome            VARCHAR(80) NOT NULL,
    tipo            VARCHAR(20) NOT NULL
                    CHECK (tipo IN ('SMARTPHONE', 'TABLET', 'NOTEBOOK', 'OUTRO')),
    ativo           BOOLEAN     NOT NULL DEFAULT TRUE,
    UNIQUE (marca_id, nome)
);

-- Aparelho pertencente a um cliente (pode voltar várias vezes à assistência)
CREATE TABLE aparelho (
    id              SERIAL PRIMARY KEY,
    cliente_id      INT          NOT NULL REFERENCES cliente(id),
    modelo_id       INT          NOT NULL REFERENCES modelo_aparelho(id),
    imei_serie      VARCHAR(40),
    cor             VARCHAR(30),
    observacoes     TEXT,
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    criado_por      INT REFERENCES usuario(id)
);
CREATE INDEX ix_aparelho_cliente ON aparelho (cliente_id);

CREATE TABLE categoria_produto (
    id              SERIAL PRIMARY KEY,
    nome            VARCHAR(60) NOT NULL UNIQUE,
    ativo           BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE local_estoque (
    id              SERIAL PRIMARY KEY,
    codigo          VARCHAR(20)  NOT NULL UNIQUE,   -- ex.: P01-G03 (prateleira 1, gaveta 3)
    descricao       VARCHAR(100) NOT NULL,
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE
);

CREATE TABLE produto (
    id              SERIAL PRIMARY KEY,
    sku             VARCHAR(30)   NOT NULL UNIQUE,
    nome            VARCHAR(150)  NOT NULL,
    tipo            VARCHAR(10)   NOT NULL CHECK (tipo IN ('PECA', 'ACESSORIO')),
    categoria_id    INT           NOT NULL REFERENCES categoria_produto(id),
    modelo_compativel_id INT      REFERENCES modelo_aparelho(id),  -- peça específica de um modelo
    local_id        INT           REFERENCES local_estoque(id),
    unidade         VARCHAR(5)    NOT NULL DEFAULT 'UN',
    preco_venda     NUMERIC(12,2) NOT NULL CHECK (preco_venda >= 0),
    custo_medio     NUMERIC(12,4) NOT NULL DEFAULT 0 CHECK (custo_medio >= 0),   -- RN07
    saldo_atual     INT           NOT NULL DEFAULT 0 CHECK (saldo_atual >= 0),   -- RN01 (mantido por trigger)
    estoque_minimo  INT           NOT NULL DEFAULT 0 CHECK (estoque_minimo >= 0), -- RN13
    ativo           BOOLEAN       NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT REFERENCES usuario(id),
    atualizado_em   TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- Catálogo de serviços (mão de obra)
CREATE TABLE servico (
    id              SERIAL PRIMARY KEY,
    nome            VARCHAR(120)  NOT NULL UNIQUE,
    descricao       TEXT,
    preco           NUMERIC(12,2) NOT NULL CHECK (preco >= 0),
    tempo_estimado_min INT        CHECK (tempo_estimado_min > 0),
    ativo           BOOLEAN       NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    atualizado_em   TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE TABLE forma_pagamento (
    id              SERIAL PRIMARY KEY,
    nome            VARCHAR(40) NOT NULL UNIQUE,
    tipo            VARCHAR(20) NOT NULL CHECK (tipo IN
                    ('DINHEIRO', 'PIX', 'CARTAO_DEBITO', 'CARTAO_CREDITO', 'BOLETO', 'TRANSFERENCIA')),
    a_vista         BOOLEAN     NOT NULL,          -- à vista: título já nasce quitado
    max_parcelas    INT         NOT NULL DEFAULT 1 CHECK (max_parcelas BETWEEN 1 AND 24),
    ativo           BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE categoria_financeira (
    id              SERIAL PRIMARY KEY,
    -- codigo: categorias usadas nos lançamentos automáticos (não podem ser removidas)
    codigo          VARCHAR(30) UNIQUE,
    nome            VARCHAR(60) NOT NULL UNIQUE,
    tipo            VARCHAR(10) NOT NULL CHECK (tipo IN ('RECEITA', 'DESPESA')),
    ativo           BOOLEAN     NOT NULL DEFAULT TRUE
);

-- =====================================================================
-- COMPRAS
-- =====================================================================
CREATE TABLE compra (
    id              SERIAL PRIMARY KEY,
    fornecedor_id   INT           NOT NULL REFERENCES fornecedor(id),
    status          VARCHAR(12)   NOT NULL DEFAULT 'PEDIDO'
                    CHECK (status IN ('PEDIDO', 'RECEBIDA', 'CANCELADA')),
    numero_nota     VARCHAR(30),
    valor_produtos  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (valor_produtos >= 0),
    valor_frete     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (valor_frete >= 0),
    valor_total     NUMERIC(12,2) GENERATED ALWAYS AS (valor_produtos + valor_frete) STORED,
    forma_pagamento_id INT        REFERENCES forma_pagamento(id),
    parcelas        INT           NOT NULL DEFAULT 1 CHECK (parcelas >= 1),
    observacao      TEXT,
    data_pedido     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    data_recebimento TIMESTAMPTZ,
    recebido_por    INT REFERENCES usuario(id),
    cancelado_em    TIMESTAMPTZ,
    cancelado_por   INT REFERENCES usuario(id),
    motivo_cancelamento TEXT,
    CHECK ((status = 'RECEBIDA') = (data_recebimento IS NOT NULL)),
    CHECK ((status = 'CANCELADA') = (cancelado_em IS NOT NULL))
);
CREATE INDEX ix_compra_data ON compra (data_pedido);

CREATE TABLE compra_item (
    id              SERIAL PRIMARY KEY,
    compra_id       INT           NOT NULL REFERENCES compra(id),
    produto_id      INT           NOT NULL REFERENCES produto(id),
    quantidade      INT           NOT NULL CHECK (quantidade > 0),
    custo_unitario  NUMERIC(12,4) NOT NULL CHECK (custo_unitario >= 0),
    valor_total     NUMERIC(12,2) GENERATED ALWAYS AS (round(quantidade * custo_unitario, 2)) STORED,
    UNIQUE (compra_id, produto_id)
);

-- =====================================================================
-- VENDAS (balcão)
-- =====================================================================
CREATE TABLE venda (
    id              SERIAL PRIMARY KEY,
    cliente_id      INT           REFERENCES cliente(id),     -- NULL = consumidor final
    status          VARCHAR(12)   NOT NULL DEFAULT 'ORCAMENTO'
                    CHECK (status IN ('ORCAMENTO', 'FINALIZADA', 'CANCELADA')),
    subtotal        NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    desconto        NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (desconto >= 0),
    total           NUMERIC(12,2) GENERATED ALWAYS AS (subtotal - desconto) STORED,
    forma_pagamento_id INT        REFERENCES forma_pagamento(id),
    parcelas        INT           NOT NULL DEFAULT 1 CHECK (parcelas >= 1),
    observacao      TEXT,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    data_venda      TIMESTAMPTZ,                               -- momento da finalização
    finalizada_por  INT REFERENCES usuario(id),
    cancelado_em    TIMESTAMPTZ,
    cancelado_por   INT REFERENCES usuario(id),
    motivo_cancelamento TEXT,
    CHECK (desconto <= subtotal),
    CHECK (status = 'ORCAMENTO' OR forma_pagamento_id IS NOT NULL OR status = 'CANCELADA'),
    CHECK ((status = 'CANCELADA') = (cancelado_em IS NOT NULL))
);
CREATE INDEX ix_venda_data ON venda (data_venda);

CREATE TABLE venda_item (
    id              SERIAL PRIMARY KEY,
    venda_id        INT           NOT NULL REFERENCES venda(id),
    produto_id      INT           NOT NULL REFERENCES produto(id),
    quantidade      INT           NOT NULL CHECK (quantidade > 0),
    preco_unitario  NUMERIC(12,2) NOT NULL CHECK (preco_unitario >= 0),
    custo_unitario  NUMERIC(12,4),                -- custo médio no momento da venda (margem no BI)
    valor_total     NUMERIC(12,2) GENERATED ALWAYS AS (quantidade * preco_unitario) STORED,
    UNIQUE (venda_id, produto_id)
);

-- =====================================================================
-- OPERACIONAL — ORDEM DE SERVIÇO
-- =====================================================================
CREATE TABLE ordem_servico (
    id              SERIAL PRIMARY KEY,
    cliente_id      INT           NOT NULL REFERENCES cliente(id),
    aparelho_id     INT           NOT NULL REFERENCES aparelho(id),
    tecnico_id      INT           REFERENCES usuario(id),
    status          VARCHAR(25)   NOT NULL DEFAULT 'ABERTA' CHECK (status IN (
                        'ABERTA', 'EM_DIAGNOSTICO', 'AGUARDANDO_APROVACAO',
                        'APROVADA', 'EM_EXECUCAO', 'PRONTA', 'ENTREGUE',
                        'REPROVADA', 'DEVOLVIDA', 'CANCELADA')),
    -- recepção
    defeito_relatado     TEXT     NOT NULL,
    estado_aparelho      TEXT,                     -- riscos, trincas, etc.
    acessorios_deixados  TEXT,
    previsao_entrega     DATE,
    -- diagnóstico
    defeito_constatado   TEXT,
    laudo_tecnico        TEXT,
    -- valores (mantidos pela camada de serviço a partir dos itens)
    valor_servicos  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (valor_servicos >= 0),
    valor_pecas     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (valor_pecas >= 0),
    desconto        NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (desconto >= 0),
    taxa_diagnostico NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (taxa_diagnostico >= 0), -- RN04
    valor_total     NUMERIC(12,2) GENERATED ALWAYS AS
                    (valor_servicos + valor_pecas - desconto) STORED,
    -- garantia (RN05 / RN06)
    os_origem_id    INT           REFERENCES ordem_servico(id),
    em_garantia     BOOLEAN       NOT NULL DEFAULT FALSE,
    garantia_ate    DATE,
    -- pagamento (definido na entrega)
    forma_pagamento_id INT        REFERENCES forma_pagamento(id),
    parcelas        INT           NOT NULL DEFAULT 1 CHECK (parcelas >= 1),
    -- linha do tempo
    data_abertura   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    data_aprovacao  TIMESTAMPTZ,
    data_conclusao  TIMESTAMPTZ,                   -- ficou PRONTA
    data_entrega    TIMESTAMPTZ,                   -- ENTREGUE ou DEVOLVIDA
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    atualizado_em   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CHECK (desconto <= valor_servicos + valor_pecas),
    CHECK (em_garantia = (os_origem_id IS NOT NULL)),
    CHECK (os_origem_id IS NULL OR os_origem_id <> id)
);
CREATE INDEX ix_os_status ON ordem_servico (status);
CREATE INDEX ix_os_abertura ON ordem_servico (data_abertura);
CREATE INDEX ix_os_cliente ON ordem_servico (cliente_id);

CREATE TABLE os_servico (
    id              SERIAL PRIMARY KEY,
    os_id           INT           NOT NULL REFERENCES ordem_servico(id),
    servico_id      INT           NOT NULL REFERENCES servico(id),
    quantidade      INT           NOT NULL DEFAULT 1 CHECK (quantidade > 0),
    preco_unitario  NUMERIC(12,2) NOT NULL CHECK (preco_unitario >= 0),  -- 0 em garantia (RN06)
    valor_total     NUMERIC(12,2) GENERATED ALWAYS AS (quantidade * preco_unitario) STORED,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT REFERENCES usuario(id)
);

CREATE TABLE os_peca (
    id              SERIAL PRIMARY KEY,
    os_id           INT           NOT NULL REFERENCES ordem_servico(id),
    produto_id      INT           NOT NULL REFERENCES produto(id),
    quantidade      INT           NOT NULL CHECK (quantidade > 0),
    preco_unitario  NUMERIC(12,2) NOT NULL CHECK (preco_unitario >= 0),
    custo_unitario  NUMERIC(12,4),                 -- preenchido ao aplicar (baixa de estoque)
    valor_total     NUMERIC(12,2) GENERATED ALWAYS AS (quantidade * preco_unitario) STORED,
    aplicada        BOOLEAN       NOT NULL DEFAULT FALSE,
    aplicada_em     TIMESTAMPTZ,
    aplicada_por    INT REFERENCES usuario(id),
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT REFERENCES usuario(id),
    CHECK (aplicada = (aplicada_em IS NOT NULL))
);

-- Linha do tempo da OS (RN03 / RN14) — base do "tempo em cada etapa" no BI
CREATE TABLE os_historico_status (
    id              BIGSERIAL PRIMARY KEY,
    os_id           INT           NOT NULL REFERENCES ordem_servico(id),
    status_anterior VARCHAR(25),
    status_novo     VARCHAR(25)   NOT NULL,
    observacao      TEXT,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT           NOT NULL REFERENCES usuario(id)
);
CREATE INDEX ix_os_hist_os ON os_historico_status (os_id, criado_em);

-- =====================================================================
-- ESTOQUE — livro-razão de movimentações
-- =====================================================================
CREATE TABLE movimentacao_estoque (
    id              BIGSERIAL PRIMARY KEY,
    produto_id      INT           NOT NULL REFERENCES produto(id),
    tipo            VARCHAR(20)   NOT NULL CHECK (tipo IN (
                        'ENTRADA_COMPRA', 'SAIDA_VENDA', 'SAIDA_OS',
                        'ESTORNO_VENDA', 'ESTORNO_OS', 'AJUSTE_INVENTARIO')),
    quantidade      INT           NOT NULL CHECK (quantidade <> 0),  -- positiva = entrada, negativa = saída
    saldo_apos      INT,                                             -- preenchido pelo trigger
    custo_unitario  NUMERIC(12,4),
    compra_id       INT REFERENCES compra(id),
    venda_id        INT REFERENCES venda(id),
    os_id           INT REFERENCES ordem_servico(id),
    observacao      TEXT,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    -- sinal coerente com o tipo
    CHECK (
        (tipo IN ('ENTRADA_COMPRA', 'ESTORNO_VENDA', 'ESTORNO_OS') AND quantidade > 0) OR
        (tipo IN ('SAIDA_VENDA', 'SAIDA_OS') AND quantidade < 0) OR
        (tipo = 'AJUSTE_INVENTARIO')
    ),
    -- origem coerente com o tipo
    CHECK (tipo <> 'ENTRADA_COMPRA' OR compra_id IS NOT NULL),
    CHECK (tipo NOT IN ('SAIDA_VENDA', 'ESTORNO_VENDA') OR venda_id IS NOT NULL),
    CHECK (tipo NOT IN ('SAIDA_OS', 'ESTORNO_OS') OR os_id IS NOT NULL),
    CHECK (tipo <> 'AJUSTE_INVENTARIO' OR observacao IS NOT NULL)
);
CREATE INDEX ix_mov_produto ON movimentacao_estoque (produto_id, criado_em);
CREATE INDEX ix_mov_data ON movimentacao_estoque (criado_em);

-- Trigger: atualiza o saldo do produto a cada movimentação.
-- O CHECK (saldo_atual >= 0) do produto garante a RN01 mesmo se a
-- camada de serviço falhar; o UPDATE trava a linha do produto, evitando
-- condição de corrida entre duas vendas simultâneas.
CREATE OR REPLACE FUNCTION fn_movimentacao_atualiza_saldo() RETURNS trigger AS $$
DECLARE
    v_novo_saldo INT;
BEGIN
    UPDATE produto
       SET saldo_atual = saldo_atual + NEW.quantidade,
           atualizado_em = now()
     WHERE id = NEW.produto_id
    RETURNING saldo_atual INTO v_novo_saldo;

    NEW.saldo_apos := v_novo_saldo;
    RETURN NEW;
EXCEPTION
    WHEN check_violation THEN
        RAISE EXCEPTION 'Estoque insuficiente para o produto % (RN01)', NEW.produto_id
            USING ERRCODE = 'check_violation';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_movimentacao_saldo
    BEFORE INSERT ON movimentacao_estoque
    FOR EACH ROW EXECUTE FUNCTION fn_movimentacao_atualiza_saldo();

-- Movimentações são imutáveis (histórico)
CREATE OR REPLACE FUNCTION fn_bloqueia_alteracao() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Registros de % são imutáveis; use um estorno (RN09)', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_movimentacao_imutavel
    BEFORE UPDATE OR DELETE ON movimentacao_estoque
    FOR EACH ROW EXECUTE FUNCTION fn_bloqueia_alteracao();

-- =====================================================================
-- FINANCEIRO
-- =====================================================================
CREATE TABLE conta_receber (
    id              SERIAL PRIMARY KEY,
    descricao       VARCHAR(200)  NOT NULL,
    categoria_id    INT           NOT NULL REFERENCES categoria_financeira(id),
    cliente_id      INT           REFERENCES cliente(id),
    venda_id        INT           REFERENCES venda(id),
    os_id           INT           REFERENCES ordem_servico(id),
    forma_pagamento_id INT        REFERENCES forma_pagamento(id),
    parcela         INT           NOT NULL DEFAULT 1,
    total_parcelas  INT           NOT NULL DEFAULT 1,
    valor           NUMERIC(12,2) NOT NULL CHECK (valor > 0),
    valor_recebido  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (valor_recebido >= 0),
    data_emissao    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    data_vencimento DATE          NOT NULL,
    status          VARCHAR(10)   NOT NULL DEFAULT 'ABERTA'
                    CHECK (status IN ('ABERTA', 'PARCIAL', 'QUITADA', 'CANCELADA')),
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    cancelado_em    TIMESTAMPTZ,
    cancelado_por   INT REFERENCES usuario(id),
    motivo_cancelamento TEXT,
    CHECK (valor_recebido <= valor),                                  -- RN12
    CHECK (parcela BETWEEN 1 AND total_parcelas),
    CHECK (num_nonnulls(venda_id, os_id) <= 1),
    CHECK ((status = 'CANCELADA') = (cancelado_em IS NOT NULL))
);
CREATE INDEX ix_cr_vencimento ON conta_receber (data_vencimento);
CREATE INDEX ix_cr_status ON conta_receber (status);

CREATE TABLE conta_pagar (
    id              SERIAL PRIMARY KEY,
    descricao       VARCHAR(200)  NOT NULL,
    categoria_id    INT           NOT NULL REFERENCES categoria_financeira(id),
    fornecedor_id   INT           REFERENCES fornecedor(id),
    compra_id       INT           REFERENCES compra(id),           -- NULL = despesa avulsa
    forma_pagamento_id INT        REFERENCES forma_pagamento(id),
    parcela         INT           NOT NULL DEFAULT 1,
    total_parcelas  INT           NOT NULL DEFAULT 1,
    valor           NUMERIC(12,2) NOT NULL CHECK (valor > 0),
    valor_pago      NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (valor_pago >= 0),
    data_emissao    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    data_vencimento DATE          NOT NULL,
    status          VARCHAR(10)   NOT NULL DEFAULT 'ABERTA'
                    CHECK (status IN ('ABERTA', 'PARCIAL', 'QUITADA', 'CANCELADA')),
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    cancelado_em    TIMESTAMPTZ,
    cancelado_por   INT REFERENCES usuario(id),
    motivo_cancelamento TEXT,
    CHECK (valor_pago <= valor),                                      -- RN12
    CHECK (parcela BETWEEN 1 AND total_parcelas),
    CHECK ((status = 'CANCELADA') = (cancelado_em IS NOT NULL))
);
CREATE INDEX ix_cp_vencimento ON conta_pagar (data_vencimento);
CREATE INDEX ix_cp_status ON conta_pagar (status);

-- Baixa = pagamento (conta_pagar) ou recebimento (conta_receber).
-- É a base do fluxo de caixa realizado.
CREATE TABLE baixa (
    id              BIGSERIAL PRIMARY KEY,
    conta_receber_id INT          REFERENCES conta_receber(id),
    conta_pagar_id  INT           REFERENCES conta_pagar(id),
    valor           NUMERIC(12,2) NOT NULL CHECK (valor > 0),
    forma_pagamento_id INT        NOT NULL REFERENCES forma_pagamento(id),
    data_baixa      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    observacao      TEXT,
    criado_em       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    criado_por      INT           NOT NULL REFERENCES usuario(id),
    CHECK (num_nonnulls(conta_receber_id, conta_pagar_id) = 1)
);
CREATE INDEX ix_baixa_data ON baixa (data_baixa);

-- Trigger: cada baixa atualiza o valor pago/recebido e o status do título.
-- O CHECK (valor_recebido <= valor) impede baixa acima do saldo (RN12).
CREATE OR REPLACE FUNCTION fn_baixa_atualiza_titulo() RETURNS trigger AS $$
BEGIN
    IF NEW.conta_receber_id IS NOT NULL THEN
        UPDATE conta_receber
           SET valor_recebido = valor_recebido + NEW.valor,
               status = CASE WHEN valor_recebido + NEW.valor >= valor THEN 'QUITADA' ELSE 'PARCIAL' END
         WHERE id = NEW.conta_receber_id AND status IN ('ABERTA', 'PARCIAL');
    ELSE
        UPDATE conta_pagar
           SET valor_pago = valor_pago + NEW.valor,
               status = CASE WHEN valor_pago + NEW.valor >= valor THEN 'QUITADA' ELSE 'PARCIAL' END
         WHERE id = NEW.conta_pagar_id AND status IN ('ABERTA', 'PARCIAL');
    END IF;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Título não está em aberto';
    END IF;
    RETURN NEW;
EXCEPTION
    WHEN check_violation THEN
        RAISE EXCEPTION 'Valor da baixa maior que o saldo em aberto (RN12)'
            USING ERRCODE = 'check_violation';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_baixa_titulo
    BEFORE INSERT ON baixa
    FOR EACH ROW EXECUTE FUNCTION fn_baixa_atualiza_titulo();

CREATE TRIGGER tg_baixa_imutavel
    BEFORE UPDATE OR DELETE ON baixa
    FOR EACH ROW EXECUTE FUNCTION fn_bloqueia_alteracao();

-- Históricos também são imutáveis
CREATE TRIGGER tg_os_historico_imutavel
    BEFORE UPDATE OR DELETE ON os_historico_status
    FOR EACH ROW EXECUTE FUNCTION fn_bloqueia_alteracao();

CREATE TRIGGER tg_log_imutavel
    BEFORE UPDATE OR DELETE ON log_operacao
    FOR EACH ROW EXECUTE FUNCTION fn_bloqueia_alteracao();

-- atualizado_em automático
CREATE TRIGGER tg_usuario_upd    BEFORE UPDATE ON usuario       FOR EACH ROW EXECUTE FUNCTION fn_set_atualizado_em();
CREATE TRIGGER tg_cliente_upd    BEFORE UPDATE ON cliente       FOR EACH ROW EXECUTE FUNCTION fn_set_atualizado_em();
CREATE TRIGGER tg_fornecedor_upd BEFORE UPDATE ON fornecedor    FOR EACH ROW EXECUTE FUNCTION fn_set_atualizado_em();
CREATE TRIGGER tg_produto_upd    BEFORE UPDATE ON produto       FOR EACH ROW EXECUTE FUNCTION fn_set_atualizado_em();
CREATE TRIGGER tg_servico_upd    BEFORE UPDATE ON servico       FOR EACH ROW EXECUTE FUNCTION fn_set_atualizado_em();
CREATE TRIGGER tg_os_upd         BEFORE UPDATE ON ordem_servico FOR EACH ROW EXECUTE FUNCTION fn_set_atualizado_em();

-- =====================================================================
-- VIEWS (consultas de apoio; base para o BI da 2ª VA)
-- =====================================================================

-- Conferência: saldo calculado pelo livro-razão x saldo mantido no produto
CREATE VIEW v_conferencia_estoque WITH (security_invoker = true) AS
SELECT p.id AS produto_id, p.sku, p.nome, p.saldo_atual,
       COALESCE(SUM(m.quantidade), 0)::INT AS saldo_movimentacoes,
       p.saldo_atual = COALESCE(SUM(m.quantidade), 0) AS consistente
  FROM produto p
  LEFT JOIN movimentacao_estoque m ON m.produto_id = p.id
 GROUP BY p.id;

CREATE VIEW v_produtos_abaixo_minimo WITH (security_invoker = true) AS
SELECT p.id, p.sku, p.nome, p.saldo_atual, p.estoque_minimo, l.codigo AS local
  FROM produto p
  LEFT JOIN local_estoque l ON l.id = p.local_id
 WHERE p.ativo AND p.saldo_atual <= p.estoque_minimo;

-- Fluxo de caixa realizado (entradas positivas, saídas negativas)
CREATE VIEW v_fluxo_caixa_realizado WITH (security_invoker = true) AS
SELECT b.id AS baixa_id, b.data_baixa, b.valor AS valor_absoluto,
       CASE WHEN b.conta_receber_id IS NOT NULL THEN b.valor ELSE -b.valor END AS valor,
       CASE WHEN b.conta_receber_id IS NOT NULL THEN 'ENTRADA' ELSE 'SAIDA' END AS tipo,
       cf.nome AS categoria, fp.nome AS forma_pagamento,
       COALESCE(cr.descricao, cp.descricao) AS descricao
  FROM baixa b
  LEFT JOIN conta_receber cr ON cr.id = b.conta_receber_id
  LEFT JOIN conta_pagar   cp ON cp.id = b.conta_pagar_id
  JOIN categoria_financeira cf ON cf.id = COALESCE(cr.categoria_id, cp.categoria_id)
  JOIN forma_pagamento fp ON fp.id = b.forma_pagamento_id;

-- Fluxo de caixa previsto (títulos em aberto por vencimento)
CREATE VIEW v_fluxo_caixa_previsto WITH (security_invoker = true) AS
SELECT 'ENTRADA' AS tipo, id AS titulo_id, descricao, data_vencimento,
       (valor - valor_recebido) AS valor_aberto
  FROM conta_receber WHERE status IN ('ABERTA', 'PARCIAL')
UNION ALL
SELECT 'SAIDA', id, descricao, data_vencimento, -(valor - valor_pago)
  FROM conta_pagar WHERE status IN ('ABERTA', 'PARCIAL');

-- =====================================================================
-- SEGURANÇA NO SUPABASE
-- O app conecta como dono das tabelas (bypassa RLS). Habilitar RLS sem
-- políticas bloqueia o acesso pela API pública (anon/authenticated) do
-- Supabase, que de outra forma exporia todas as tabelas do schema public.
-- =====================================================================
DO $$
DECLARE t RECORD;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
    END LOOP;
END $$;
