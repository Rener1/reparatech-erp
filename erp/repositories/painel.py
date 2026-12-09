"""Consultas de resumo para a tela inicial."""
from __future__ import annotations

from erp.db import consultar, consultar_um


def resumo() -> dict:
    return consultar_um("""
        SELECT
          (SELECT count(*) FROM ordem_servico
            WHERE status NOT IN ('ENTREGUE', 'DEVOLVIDA', 'CANCELADA'))          AS os_em_andamento,
          (SELECT count(*) FROM ordem_servico WHERE status = 'PRONTA')           AS os_prontas,
          (SELECT count(*) FROM v_produtos_abaixo_minimo)                        AS produtos_abaixo_minimo,
          (SELECT COALESCE(sum(valor - valor_recebido), 0) FROM conta_receber
            WHERE status IN ('ABERTA', 'PARCIAL') AND data_vencimento < current_date) AS receber_vencido,
          (SELECT COALESCE(sum(valor - valor_pago), 0) FROM conta_pagar
            WHERE status IN ('ABERTA', 'PARCIAL') AND data_vencimento < current_date) AS pagar_vencido
    """)


def produtos_abaixo_minimo() -> list[dict]:
    return consultar("SELECT sku, nome, saldo_atual, estoque_minimo, local "
                     "FROM v_produtos_abaixo_minimo ORDER BY nome")
