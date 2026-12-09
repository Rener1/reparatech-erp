-- Remove TODOS os objetos do ERP (dados incluídos). Use só em desenvolvimento.
-- Não usa DROP SCHEMA public para preservar as permissões que o Supabase configura.
DROP VIEW IF EXISTS v_fluxo_caixa_previsto, v_fluxo_caixa_realizado,
                    v_produtos_abaixo_minimo, v_conferencia_estoque CASCADE;
DROP TABLE IF EXISTS baixa, conta_pagar, conta_receber, movimentacao_estoque,
                     os_historico_status, os_peca, os_servico, ordem_servico,
                     venda_item, venda, compra_item, compra,
                     categoria_financeira, forma_pagamento, servico, produto,
                     local_estoque, categoria_produto, aparelho, modelo_aparelho, marca,
                     fornecedor, cliente, parametro, log_operacao, usuario CASCADE;
DROP FUNCTION IF EXISTS fn_set_atualizado_em, fn_movimentacao_atualiza_saldo,
                        fn_bloqueia_alteracao, fn_baixa_atualiza_titulo CASCADE;
