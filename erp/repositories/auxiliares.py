"""Tabelas auxiliares: marcas, modelos, categorias, locais, formas de pagamento."""
from __future__ import annotations

from erp.db import consultar


def marcas(incluir_inativos: bool = True) -> list[dict]:
    return consultar("SELECT id, nome, ativo FROM marca WHERE (:i OR ativo) ORDER BY nome",
                     {"i": incluir_inativos})


def modelos(marca_id: int | None = None, incluir_inativos: bool = True) -> list[dict]:
    return consultar(
        """SELECT mo.id, mo.marca_id, ma.nome AS marca, mo.nome, mo.tipo, mo.ativo
             FROM modelo_aparelho mo JOIN marca ma ON ma.id = mo.marca_id
            WHERE (:i OR mo.ativo) AND (CAST(:marca AS INT) IS NULL OR mo.marca_id = :marca)
            ORDER BY ma.nome, mo.nome""",
        {"i": incluir_inativos, "marca": marca_id})


def categorias_produto(incluir_inativos: bool = True) -> list[dict]:
    return consultar("SELECT id, nome, ativo FROM categoria_produto WHERE (:i OR ativo) ORDER BY nome",
                     {"i": incluir_inativos})


def locais_estoque(incluir_inativos: bool = True) -> list[dict]:
    return consultar("""SELECT id, codigo, descricao, ativo FROM local_estoque
                         WHERE (:i OR ativo) ORDER BY codigo""", {"i": incluir_inativos})


def formas_pagamento(incluir_inativos: bool = True) -> list[dict]:
    return consultar("""SELECT id, nome, tipo, a_vista, max_parcelas, ativo FROM forma_pagamento
                         WHERE (:i OR ativo) ORDER BY nome""", {"i": incluir_inativos})


def categorias_financeiras(incluir_inativos: bool = True, tipo: str | None = None) -> list[dict]:
    return consultar(
        """SELECT id, codigo, nome, tipo, ativo FROM categoria_financeira
            WHERE (:i OR ativo) AND (CAST(:tipo AS TEXT) IS NULL OR tipo = :tipo)
            ORDER BY tipo DESC, nome""", {"i": incluir_inativos, "tipo": tipo})
