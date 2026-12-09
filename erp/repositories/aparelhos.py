from __future__ import annotations

from erp.db import consultar
from erp.repositories.base import termo_busca


def listar(busca: str | None = None, cliente_id: int | None = None,
           incluir_inativos: bool = False) -> list[dict]:
    return consultar(
        """SELECT a.id, a.cliente_id, c.nome AS cliente, a.modelo_id, mo.marca_id,
                  ma.nome AS marca, mo.nome AS modelo, mo.tipo, a.imei_serie, a.cor,
                  a.observacoes, a.ativo, a.criado_em
             FROM aparelho a
             JOIN cliente c ON c.id = a.cliente_id
             JOIN modelo_aparelho mo ON mo.id = a.modelo_id
             JOIN marca ma ON ma.id = mo.marca_id
            WHERE (:inativos OR a.ativo)
              AND (CAST(:cliente AS INT) IS NULL OR a.cliente_id = :cliente)
              AND (CAST(:busca AS TEXT) IS NULL OR c.nome ILIKE :busca OR mo.nome ILIKE :busca
                   OR ma.nome ILIKE :busca OR a.imei_serie ILIKE :busca)
            ORDER BY c.nome, ma.nome, mo.nome
            LIMIT 500""",
        {"inativos": incluir_inativos, "cliente": cliente_id, "busca": termo_busca(busca)})


def opcoes_do_cliente(cliente_id: int) -> list[dict]:
    return consultar(
        """SELECT a.id, ma.nome || ' ' || mo.nome AS descricao, a.imei_serie, a.cor
             FROM aparelho a
             JOIN modelo_aparelho mo ON mo.id = a.modelo_id
             JOIN marca ma ON ma.id = mo.marca_id
            WHERE a.ativo AND a.cliente_id = :cliente
            ORDER BY 2""", {"cliente": cliente_id})


def historico_os(aparelho_id: int) -> list[dict]:
    return consultar(
        """SELECT id, data_abertura, defeito_relatado, status, valor_total, em_garantia
             FROM ordem_servico WHERE aparelho_id = :id ORDER BY data_abertura DESC""",
        {"id": aparelho_id})
