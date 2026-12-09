from __future__ import annotations

from erp.db import consultar
from erp.repositories.base import termo_busca
from erp.validacao import somente_digitos


def listar(busca: str | None = None, incluir_inativos: bool = False) -> list[dict]:
    digitos = somente_digitos(busca)
    return consultar(
        """SELECT id, tipo_pessoa, nome, cpf_cnpj, telefone, email, endereco, bairro,
                  cidade, uf, ativo, criado_em
             FROM cliente
            WHERE (:inativos OR ativo)
              AND (CAST(:busca AS TEXT) IS NULL
                   OR nome ILIKE :busca OR email ILIKE :busca
                   OR (CAST(:digitos AS TEXT) IS NOT NULL
                       AND (cpf_cnpj LIKE :digitos OR telefone LIKE :digitos)))
            ORDER BY nome
            LIMIT 500""",
        {"inativos": incluir_inativos, "busca": termo_busca(busca),
         "digitos": f"%{digitos}%" if digitos else None})


def opcoes() -> list[dict]:
    """Clientes ativos para caixas de seleção."""
    return consultar("SELECT id, nome, cpf_cnpj, telefone FROM cliente WHERE ativo ORDER BY nome")


def historico_os(cliente_id: int) -> list[dict]:
    return consultar(
        """SELECT os.id, os.data_abertura, ma.nome || ' ' || mo.nome AS aparelho,
                  os.status, os.valor_total
             FROM ordem_servico os
             JOIN aparelho a ON a.id = os.aparelho_id
             JOIN modelo_aparelho mo ON mo.id = a.modelo_id
             JOIN marca ma ON ma.id = mo.marca_id
            WHERE os.cliente_id = :id
            ORDER BY os.data_abertura DESC""", {"id": cliente_id})


def historico_vendas(cliente_id: int) -> list[dict]:
    return consultar(
        """SELECT id, COALESCE(data_venda, criado_em) AS data, status, total
             FROM venda WHERE cliente_id = :id
            ORDER BY COALESCE(data_venda, criado_em) DESC""", {"id": cliente_id})
