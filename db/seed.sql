-- =====================================================================
-- Dados de referência (configuração inicial do sistema)
-- Não são dados transacionais: vendas, compras e OS são geradas pelo uso.
-- =====================================================================

INSERT INTO parametro (chave, valor, descricao) VALUES
    ('garantia_dias',          '90',  'Prazo de garantia dos serviços em dias (RN05)'),
    ('taxa_diagnostico',       '50.00', 'Taxa cobrada quando o orçamento é reprovado (RN04)'),
    ('desconto_max_percentual', '10', 'Desconto máximo sem autorização do administrador, em % (RN08)')
ON CONFLICT (chave) DO NOTHING;

INSERT INTO forma_pagamento (nome, tipo, a_vista, max_parcelas) VALUES
    ('Dinheiro',          'DINHEIRO',       TRUE,  1),
    ('Pix',               'PIX',            TRUE,  1),
    ('Cartão de débito',  'CARTAO_DEBITO',  TRUE,  1),
    ('Cartão de crédito', 'CARTAO_CREDITO', FALSE, 12),
    ('Boleto',            'BOLETO',         FALSE, 6),
    ('Transferência',     'TRANSFERENCIA',  TRUE,  1)
ON CONFLICT (nome) DO NOTHING;

INSERT INTO categoria_financeira (codigo, nome, tipo) VALUES
    ('RECEITA_SERVICO',   'Receita de serviços',   'RECEITA'),
    ('RECEITA_PRODUTO',   'Receita de produtos',   'RECEITA'),
    ('TAXA_DIAGNOSTICO',  'Taxa de diagnóstico',   'RECEITA'),
    ('COMPRA_MERCADORIA', 'Compra de mercadorias', 'DESPESA'),
    ('DEVOLUCAO_CLIENTE', 'Devoluções a clientes', 'DESPESA'),
    (NULL, 'Aluguel',                  'DESPESA'),
    (NULL, 'Energia e internet',       'DESPESA'),
    (NULL, 'Salários e pró-labore',    'DESPESA'),
    (NULL, 'Impostos',                 'DESPESA'),
    (NULL, 'Outras despesas',          'DESPESA')
ON CONFLICT (nome) DO NOTHING;

INSERT INTO categoria_produto (nome) VALUES
    ('Telas e displays'), ('Baterias'), ('Conectores e flex'), ('Câmeras'),
    ('Carcaças e tampas'), ('Capas'), ('Películas'), ('Carregadores e cabos'),
    ('Fones de ouvido'), ('Componentes de placa')
ON CONFLICT (nome) DO NOTHING;

INSERT INTO local_estoque (codigo, descricao) VALUES
    ('BAL-01', 'Vitrine do balcão'),
    ('P01',    'Prateleira 1 — telas'),
    ('P02',    'Prateleira 2 — baterias e conectores'),
    ('P03',    'Prateleira 3 — acessórios'),
    ('GAV-01', 'Gaveta da bancada — componentes')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO marca (nome) VALUES
    ('Samsung'), ('Apple'), ('Motorola'), ('Xiaomi'), ('Lenovo'), ('Dell'), ('LG')
ON CONFLICT (nome) DO NOTHING;

INSERT INTO modelo_aparelho (marca_id, nome, tipo)
SELECT m.id, v.nome, v.tipo
  FROM (VALUES
    ('Samsung',  'Galaxy A15',         'SMARTPHONE'),
    ('Samsung',  'Galaxy A54',         'SMARTPHONE'),
    ('Samsung',  'Galaxy S23',         'SMARTPHONE'),
    ('Samsung',  'Galaxy Tab A9',      'TABLET'),
    ('Apple',    'iPhone 11',          'SMARTPHONE'),
    ('Apple',    'iPhone 13',          'SMARTPHONE'),
    ('Apple',    'iPhone 15',          'SMARTPHONE'),
    ('Apple',    'iPad 9ª geração',    'TABLET'),
    ('Motorola', 'Moto G54',           'SMARTPHONE'),
    ('Motorola', 'Moto G84',           'SMARTPHONE'),
    ('Xiaomi',   'Redmi Note 13',      'SMARTPHONE'),
    ('Xiaomi',   'Poco X6',            'SMARTPHONE'),
    ('Lenovo',   'IdeaPad 3',          'NOTEBOOK'),
    ('Dell',     'Inspiron 15 3000',   'NOTEBOOK')
  ) AS v(marca, nome, tipo)
  JOIN marca m ON m.nome = v.marca
ON CONFLICT (marca_id, nome) DO NOTHING;

INSERT INTO servico (nome, descricao, preco, tempo_estimado_min) VALUES
    ('Troca de tela',                 'Substituição do conjunto display + touch', 120.00, 60),
    ('Troca de bateria',              'Substituição da bateria',                   80.00, 40),
    ('Troca de conector de carga',    'Substituição do flex/conector de carga',    90.00, 60),
    ('Troca de câmera',               'Substituição de câmera traseira/frontal',   90.00, 50),
    ('Troca de tampa traseira',       'Substituição da tampa/carcaça traseira',    70.00, 40),
    ('Reparo de placa',               'Microsoldagem e reparo de componentes',    250.00, 180),
    ('Limpeza por oxidação',          'Limpeza química após contato com líquido', 150.00, 120),
    ('Formatação e reinstalação',     'Restauração de software / sistema',         80.00, 90),
    ('Limpeza interna de notebook',   'Limpeza e troca de pasta térmica',         120.00, 90)
ON CONFLICT (nome) DO NOTHING;
