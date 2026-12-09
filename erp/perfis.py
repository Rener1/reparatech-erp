"""Perfis de usuário e permissões (RN15)."""
from __future__ import annotations

from erp.excecoes import AcessoNegadoError

ADMIN = "ADMIN"
ATENDENTE = "ATENDENTE"
TECNICO = "TECNICO"
FINANCEIRO = "FINANCEIRO"

PERFIS = {
    ADMIN: "Administrador",
    ATENDENTE: "Atendente",
    TECNICO: "Técnico",
    FINANCEIRO: "Financeiro",
}

TODOS = frozenset(PERFIS)


def exigir_perfil(usuario: dict, *perfis: str) -> None:
    """Use nos services para ações restritas (ex.: desconto acima do limite)."""
    if usuario["perfil"] not in perfis:
        nomes = ", ".join(PERFIS[p] for p in perfis)
        raise AcessoNegadoError(f"Ação permitida apenas para: {nomes}.")
