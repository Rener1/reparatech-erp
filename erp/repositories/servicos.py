from __future__ import annotations

from erp.db import consultar
from erp.repositories.base import termo_busca


def listar(busca: str | None = None, incluir_inativos: bool = False) -> list[dict]:
    return consultar(
        """SELECT id, nome, descricao, preco, tempo_estimado_min, ativo
             FROM servico
            WHERE (:inativos OR ativo)
              AND (CAST(:busca AS TEXT) IS NULL OR nome ILIKE :busca OR descricao ILIKE :busca)
            ORDER BY nome""",
        {"inativos": incluir_inativos, "busca": termo_busca(busca)})


def opcoes() -> list[dict]:
    return consultar("SELECT id, nome, preco FROM servico WHERE ativo ORDER BY nome")
