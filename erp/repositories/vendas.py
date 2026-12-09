from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar


def inserir(conn: Connection, dados: dict) -> int:
    return consultar_um(
        """INSERT INTO venda (cliente_id, subtotal, desconto, observacao, criado_em, criado_por)
           VALUES (:cliente_id, :subtotal, :desconto, :observacao, :criado_em, :criado_por)
           RETURNING id""", dados, conn)["id"]


def atualizar_cabecalho(conn: Connection, venda_id: int, dados: dict) -> None:
    executar("""UPDATE venda SET cliente_id = :cliente_id, subtotal = :subtotal,
                       desconto = :desconto, observacao = :observacao WHERE id = :id""",
             {**dados, "id": venda_id}, conn)


def apagar_itens(conn: Connection, venda_id: int) -> None:
    executar("DELETE FROM venda_item WHERE venda_id = :id", {"id": venda_id}, conn)


def inserir_item(conn: Connection, venda_id: int, item: dict) -> None:
    executar("""INSERT INTO venda_item (venda_id, produto_id, quantidade, preco_unitario)
                VALUES (:v, :produto_id, :quantidade, :preco_unitario)""",
             {**item, "v": venda_id}, conn)


def bloquear(conn: Connection, venda_id: int) -> dict | None:
    return consultar_um("SELECT * FROM venda WHERE id = :id FOR UPDATE", {"id": venda_id}, conn)


def itens(venda_id: int, conn: Connection | None = None) -> list[dict]:
    return consultar(
        """SELECT i.id, i.produto_id, p.sku, p.nome AS produto, i.quantidade, i.preco_unitario,
                  i.custo_unitario, i.valor_total, p.saldo_atual
             FROM venda_item i JOIN produto p ON p.id = i.produto_id
            WHERE i.venda_id = :id ORDER BY p.nome""", {"id": venda_id}, conn)


def registrar_custo_item(conn: Connection, item_id: int, custo) -> None:
    executar("UPDATE venda_item SET custo_unitario = :c WHERE id = :id",
             {"id": item_id, "c": custo}, conn)


def marcar_finalizada(conn: Connection, venda_id: int, forma_id: int, parcelas: int,
                      momento: datetime, usuario_id: int) -> None:
    executar("""UPDATE venda SET status = 'FINALIZADA', forma_pagamento_id = :forma,
                       parcelas = :parcelas, data_venda = :momento, finalizada_por = :usuario
                 WHERE id = :id""",
             {"id": venda_id, "forma": forma_id, "parcelas": parcelas, "momento": momento,
              "usuario": usuario_id}, conn)


def marcar_cancelada(conn: Connection, venda_id: int, motivo: str, momento: datetime,
                     usuario_id: int) -> None:
    executar("""UPDATE venda SET status = 'CANCELADA', motivo_cancelamento = :motivo,
                       cancelado_em = :momento, cancelado_por = :usuario WHERE id = :id""",
             {"id": venda_id, "motivo": motivo, "momento": momento, "usuario": usuario_id}, conn)


def listar(status: str | None, inicio: date, fim: date) -> list[dict]:
    return consultar(
        """SELECT v.id, COALESCE(v.data_venda, v.criado_em) AS data, v.status,
                  COALESCE(c.nome, 'Consumidor final') AS cliente, v.cliente_id,
                  v.subtotal, v.desconto, v.total, fp.nome AS forma_pagamento, v.parcelas,
                  u.nome AS vendedor, v.observacao, v.motivo_cancelamento,
                  (SELECT sum(i.quantidade) FROM venda_item i WHERE i.venda_id = v.id) AS qtd_itens
             FROM venda v
             LEFT JOIN cliente c ON c.id = v.cliente_id
             LEFT JOIN forma_pagamento fp ON fp.id = v.forma_pagamento_id
             JOIN usuario u ON u.id = v.criado_por
            WHERE (CAST(:status AS TEXT) IS NULL OR v.status = :status)
              AND COALESCE(v.data_venda, v.criado_em)::date BETWEEN :inicio AND :fim
            ORDER BY COALESCE(v.data_venda, v.criado_em) DESC
            LIMIT 1000""", {"status": status, "inicio": inicio, "fim": fim})


def buscar_completa(venda_id: int) -> dict | None:
    return consultar_um(
        """SELECT v.*, COALESCE(c.nome, 'Consumidor final') AS cliente_nome, c.cpf_cnpj,
                  c.telefone, fp.nome AS forma_pagamento, u.nome AS vendedor
             FROM venda v
             LEFT JOIN cliente c ON c.id = v.cliente_id
             LEFT JOIN forma_pagamento fp ON fp.id = v.forma_pagamento_id
             JOIN usuario u ON u.id = COALESCE(v.finalizada_por, v.criado_por)
            WHERE v.id = :id""", {"id": venda_id})


def titulos(venda_id: int) -> list[dict]:
    return consultar(
        """SELECT parcela || '/' || total_parcelas AS parcela, valor, valor_recebido,
                  data_vencimento, status
             FROM conta_receber WHERE venda_id = :id ORDER BY parcela""", {"id": venda_id})
