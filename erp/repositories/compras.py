from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar


def inserir(conn: Connection, dados: dict) -> int:
    return consultar_um(
        """INSERT INTO compra (fornecedor_id, valor_produtos, valor_frete, forma_pagamento_id,
               parcelas, observacao, data_pedido, criado_por)
           VALUES (:fornecedor_id, :valor_produtos, :valor_frete, :forma_pagamento_id,
               :parcelas, :observacao, :data_pedido, :criado_por)
           RETURNING id""", dados, conn)["id"]


def inserir_item(conn: Connection, compra_id: int, produto_id: int, quantidade: int,
                 custo_unitario) -> None:
    executar("""INSERT INTO compra_item (compra_id, produto_id, quantidade, custo_unitario)
                VALUES (:c, :p, :q, :custo)""",
             {"c": compra_id, "p": produto_id, "q": quantidade, "custo": custo_unitario}, conn)


def bloquear(conn: Connection, compra_id: int) -> dict | None:
    return consultar_um("SELECT * FROM compra WHERE id = :id FOR UPDATE", {"id": compra_id}, conn)


def itens(compra_id: int, conn: Connection | None = None) -> list[dict]:
    return consultar(
        """SELECT i.id, i.produto_id, p.sku, p.nome AS produto, i.quantidade, i.custo_unitario,
                  i.valor_total
             FROM compra_item i JOIN produto p ON p.id = i.produto_id
            WHERE i.compra_id = :id ORDER BY p.nome""", {"id": compra_id}, conn)


def marcar_recebida(conn: Connection, compra_id: int, numero_nota: str | None,
                    momento: datetime, usuario_id: int) -> None:
    executar("""UPDATE compra SET status = 'RECEBIDA', numero_nota = :nota,
                       data_recebimento = :momento, recebido_por = :usuario
                 WHERE id = :id""",
             {"id": compra_id, "nota": numero_nota, "momento": momento, "usuario": usuario_id},
             conn)


def marcar_cancelada(conn: Connection, compra_id: int, motivo: str, momento: datetime,
                     usuario_id: int) -> None:
    executar("""UPDATE compra SET status = 'CANCELADA', motivo_cancelamento = :motivo,
                       cancelado_em = :momento, cancelado_por = :usuario
                 WHERE id = :id""",
             {"id": compra_id, "motivo": motivo, "momento": momento, "usuario": usuario_id}, conn)


def listar(status: str | None, inicio: date, fim: date, fornecedor_id: int | None = None) -> list[dict]:
    return consultar(
        """SELECT c.id, c.data_pedido, COALESCE(f.nome_fantasia, f.razao_social) AS fornecedor,
                  c.fornecedor_id, c.status, c.numero_nota, c.valor_produtos, c.valor_frete,
                  c.valor_total, fp.nome AS forma_pagamento, c.parcelas, c.data_recebimento,
                  c.observacao, c.motivo_cancelamento, u.nome AS criado_por,
                  (SELECT count(*) FROM compra_item i WHERE i.compra_id = c.id) AS qtd_itens
             FROM compra c
             JOIN fornecedor f ON f.id = c.fornecedor_id
             LEFT JOIN forma_pagamento fp ON fp.id = c.forma_pagamento_id
             JOIN usuario u ON u.id = c.criado_por
            WHERE (CAST(:status AS TEXT) IS NULL OR c.status = :status)
              AND (CAST(:fornecedor AS INT) IS NULL OR c.fornecedor_id = :fornecedor)
              AND c.data_pedido::date BETWEEN :inicio AND :fim
            ORDER BY c.data_pedido DESC
            LIMIT 1000""",
        {"status": status, "inicio": inicio, "fim": fim, "fornecedor": fornecedor_id})


def titulos(compra_id: int) -> list[dict]:
    return consultar(
        """SELECT parcela || '/' || total_parcelas AS parcela, valor, valor_pago,
                  data_vencimento, status
             FROM conta_pagar WHERE compra_id = :id ORDER BY parcela""", {"id": compra_id})
