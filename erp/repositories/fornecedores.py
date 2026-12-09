from __future__ import annotations

from erp.db import consultar
from erp.repositories.base import termo_busca
from erp.validacao import somente_digitos


def listar(busca: str | None = None, incluir_inativos: bool = False) -> list[dict]:
    digitos = somente_digitos(busca)
    return consultar(
        """SELECT id, razao_social, nome_fantasia, cnpj, telefone, email, contato,
                  cidade, uf, prazo_entrega_dias, ativo, criado_em
             FROM fornecedor
            WHERE (:inativos OR ativo)
              AND (CAST(:busca AS TEXT) IS NULL
                   OR razao_social ILIKE :busca OR nome_fantasia ILIKE :busca
                   OR (CAST(:digitos AS TEXT) IS NOT NULL AND cnpj LIKE :digitos))
            ORDER BY COALESCE(nome_fantasia, razao_social)
            LIMIT 500""",
        {"inativos": incluir_inativos, "busca": termo_busca(busca),
         "digitos": f"%{digitos}%" if digitos else None})


def opcoes() -> list[dict]:
    return consultar("""SELECT id, COALESCE(nome_fantasia, razao_social) AS nome, cnpj
                          FROM fornecedor WHERE ativo ORDER BY 2""")


def historico_compras(fornecedor_id: int) -> list[dict]:
    return consultar(
        """SELECT id, data_pedido, status, numero_nota, valor_total
             FROM compra WHERE fornecedor_id = :id ORDER BY data_pedido DESC""",
        {"id": fornecedor_id})
