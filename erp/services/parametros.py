"""Parâmetros de negócio configuráveis (garantia, taxa de diagnóstico, desconto)."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, exigir_perfil
from erp.repositories import auditoria, parametros as repo

# Validação de cada parâmetro: (conversor, mínimo, máximo)
_REGRAS = {
    "garantia_dias": (int, 0, 365),
    "taxa_diagnostico": (Decimal, Decimal("0"), Decimal("1000")),
    "desconto_max_percentual": (Decimal, Decimal("0"), Decimal("100")),
}


def garantia_dias() -> int:
    return int(repo.obter("garantia_dias"))


def taxa_diagnostico() -> Decimal:
    return Decimal(repo.obter("taxa_diagnostico"))


def desconto_max_percentual() -> Decimal:
    return Decimal(repo.obter("desconto_max_percentual"))


def atualizar(executor: dict, chave: str, valor: str) -> None:
    exigir_perfil(executor, ADMIN)
    if chave not in _REGRAS:
        raise RegraNegocioError("Parâmetro desconhecido.")
    conversor, minimo, maximo = _REGRAS[chave]
    try:
        convertido = conversor(valor.strip().replace(",", "."))
    except (ValueError, InvalidOperation):
        raise RegraNegocioError("Valor inválido.") from None
    if not (minimo <= convertido <= maximo):
        raise RegraNegocioError(f"O valor deve estar entre {minimo} e {maximo}.")
    with transacao() as conn:
        anterior = repo.obter(chave, conn)
        repo.atualizar(conn, chave, str(convertido), executor["id"])
        auditoria.registrar(conn, executor["id"], "ATUALIZAR", "parametro", None,
                            {"chave": chave, "antes": anterior, "depois": str(convertido)})
