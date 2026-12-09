from __future__ import annotations

from erp.db import consultar
from erp.repositories.base import termo_busca


def listar(busca: str | None = None, categoria_id: int | None = None, tipo: str | None = None,
           incluir_inativos: bool = False) -> list[dict]:
    return consultar(
        """SELECT p.id, p.sku, p.nome, p.tipo, p.categoria_id, c.nome AS categoria,
                  p.modelo_compativel_id, ma.nome || ' ' || mo.nome AS modelo_compativel,
                  p.local_id, l.codigo AS local, p.unidade, p.preco_venda, p.custo_medio,
                  p.saldo_atual, p.estoque_minimo, p.ativo,
                  p.saldo_atual <= p.estoque_minimo AS abaixo_minimo
             FROM produto p
             JOIN categoria_produto c ON c.id = p.categoria_id
             LEFT JOIN modelo_aparelho mo ON mo.id = p.modelo_compativel_id
             LEFT JOIN marca ma ON ma.id = mo.marca_id
             LEFT JOIN local_estoque l ON l.id = p.local_id
            WHERE (:inativos OR p.ativo)
              AND (CAST(:busca AS TEXT) IS NULL OR p.nome ILIKE :busca OR p.sku ILIKE :busca)
              AND (CAST(:categoria AS INT) IS NULL OR p.categoria_id = :categoria)
              AND (CAST(:tipo AS TEXT) IS NULL OR p.tipo = :tipo)
            ORDER BY p.nome
            LIMIT 1000""",
        {"inativos": incluir_inativos, "busca": termo_busca(busca),
         "categoria": categoria_id, "tipo": tipo})


def opcoes(tipo: str | None = None) -> list[dict]:
    """Produtos ativos para seleção em compras, vendas e OS."""
    return consultar(
        """SELECT id, sku, nome, tipo, preco_venda, custo_medio, saldo_atual
             FROM produto
            WHERE ativo AND (CAST(:tipo AS TEXT) IS NULL OR tipo = :tipo)
            ORDER BY nome""", {"tipo": tipo})
