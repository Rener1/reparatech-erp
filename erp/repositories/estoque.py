from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar
from erp.repositories.base import termo_busca


def bloquear_produto(conn: Connection, produto_id: int) -> dict | None:
    """Lê o produto travando a linha até o fim da transação (evita duas vendas
    simultâneas da última unidade)."""
    return consultar_um(
        """SELECT id, sku, nome, saldo_atual, custo_medio, preco_venda, ativo
             FROM produto WHERE id = :id FOR UPDATE""", {"id": produto_id}, conn)


def atualizar_custo_medio(conn: Connection, produto_id: int, custo: Decimal) -> None:
    executar("UPDATE produto SET custo_medio = :custo WHERE id = :id",
             {"id": produto_id, "custo": custo}, conn)


def inserir_movimentacao(conn: Connection, *, produto_id: int, tipo: str, quantidade: int,
                         usuario_id: int, momento: datetime, custo_unitario: Decimal | None = None,
                         compra_id: int | None = None, venda_id: int | None = None,
                         os_id: int | None = None, observacao: str | None = None) -> dict:
    return consultar_um(
        """INSERT INTO movimentacao_estoque
               (produto_id, tipo, quantidade, custo_unitario, compra_id, venda_id, os_id,
                observacao, criado_em, criado_por)
           VALUES (:produto_id, :tipo, :quantidade, :custo, :compra_id, :venda_id, :os_id,
                   :observacao, :momento, :usuario_id)
           RETURNING id, saldo_apos""",
        {"produto_id": produto_id, "tipo": tipo, "quantidade": quantidade,
         "custo": custo_unitario, "compra_id": compra_id, "venda_id": venda_id, "os_id": os_id,
         "observacao": observacao, "momento": momento, "usuario_id": usuario_id}, conn)


def listar_saldos(busca: str | None = None, categoria_id: int | None = None,
                  somente_abaixo_minimo: bool = False) -> list[dict]:
    return consultar(
        """SELECT p.id, p.sku, p.nome, p.tipo, c.nome AS categoria, l.codigo AS local,
                  p.saldo_atual, p.estoque_minimo, p.custo_medio, p.preco_venda,
                  round(p.saldo_atual * p.custo_medio, 2) AS valor_estoque,
                  p.saldo_atual <= p.estoque_minimo AS abaixo_minimo,
                  (SELECT max(m.criado_em) FROM movimentacao_estoque m
                    WHERE m.produto_id = p.id) AS ultima_movimentacao
             FROM produto p
             JOIN categoria_produto c ON c.id = p.categoria_id
             LEFT JOIN local_estoque l ON l.id = p.local_id
            WHERE p.ativo
              AND (CAST(:busca AS TEXT) IS NULL OR p.nome ILIKE :busca OR p.sku ILIKE :busca)
              AND (CAST(:categoria AS INT) IS NULL OR p.categoria_id = :categoria)
              AND (NOT :abaixo OR p.saldo_atual <= p.estoque_minimo)
            ORDER BY p.nome""",
        {"busca": termo_busca(busca), "categoria": categoria_id, "abaixo": somente_abaixo_minimo})


def listar_movimentacoes(produto_id: int | None, tipo: str | None, inicio: date,
                         fim: date) -> list[dict]:
    return consultar(
        """SELECT m.id, m.criado_em, p.sku, p.nome AS produto, m.tipo, m.quantidade,
                  m.saldo_apos, m.custo_unitario, m.compra_id, m.venda_id, m.os_id,
                  m.observacao, u.nome AS usuario
             FROM movimentacao_estoque m
             JOIN produto p ON p.id = m.produto_id
             JOIN usuario u ON u.id = m.criado_por
            WHERE (CAST(:produto AS INT) IS NULL OR m.produto_id = :produto)
              AND (CAST(:tipo AS TEXT) IS NULL OR m.tipo = :tipo)
              AND m.criado_em::date BETWEEN :inicio AND :fim
            ORDER BY m.criado_em DESC, m.id DESC
            LIMIT 2000""",
        {"produto": produto_id, "tipo": tipo, "inicio": inicio, "fim": fim})


def conferencia() -> list[dict]:
    return consultar("SELECT * FROM v_conferencia_estoque WHERE NOT consistente")
