"""Regras comerciais compartilhadas por Vendas e Ordens de Serviço."""
from __future__ import annotations

from decimal import Decimal

from erp import validacao as v
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN
from erp.services import parametros


def validar_desconto(executor: dict, subtotal: Decimal, desconto) -> Decimal:
    """RN08: desconto acima do limite (parâmetro) só com perfil Administrador."""
    desconto = v.dinheiro(desconto or 0, "o desconto")
    if desconto and desconto >= subtotal:
        raise RegraNegocioError("O desconto deve ser menor que o subtotal.")
    limite = parametros.desconto_max_percentual()
    if subtotal and desconto * 100 / subtotal > limite and executor["perfil"] != ADMIN:
        raise RegraNegocioError(f"Desconto acima de {limite}% exige um administrador (RN08).")
    return desconto
