"""Fluxo comum dos cadastros: gravar em transação + registrar auditoria (RN14).

Cada service de cadastro valida os dados com suas próprias regras e chama
estas funções para persistir.
"""
from __future__ import annotations

from typing import Any

from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.repositories import auditoria, base


def _diferencas(antes: dict, depois: dict) -> dict:
    return {c: {"antes": antes.get(c), "depois": v}
            for c, v in depois.items() if antes.get(c) != v}


def criar(executor: dict, tabela: str, dados: dict[str, Any], *, com_autor: bool = True) -> int:
    if com_autor:
        dados = {**dados, "criado_por": executor["id"]}
    with transacao() as conn:
        novo_id = base.inserir(conn, tabela, dados)
        auditoria.registrar(conn, executor["id"], "CRIAR", tabela, novo_id, dados)
        return novo_id


def atualizar(executor: dict, tabela: str, registro_id: int, dados: dict[str, Any]) -> None:
    with transacao() as conn:
        antes = base.buscar(conn, tabela, registro_id)
        if antes is None:
            raise RegraNegocioError("Registro não encontrado.")
        mudancas = _diferencas(antes, dados)
        if not mudancas:
            return
        base.atualizar(conn, tabela, registro_id, dados)
        auditoria.registrar(conn, executor["id"], "ATUALIZAR", tabela, registro_id, mudancas)


def remover(executor: dict, tabela: str, registro_id: int) -> str:
    """Exclui; se o registro já foi usado, inativa (RN10). Retorna EXCLUIDO/INATIVADO."""
    with transacao() as conn:
        antes = base.buscar(conn, tabela, registro_id)
        if antes is None:
            raise RegraNegocioError("Registro não encontrado.")
        resultado = base.remover_ou_inativar(conn, tabela, registro_id)
        acao = "EXCLUIR" if resultado == base.EXCLUIDO else "INATIVAR"
        auditoria.registrar(conn, executor["id"], acao, tabela, registro_id,
                            antes if resultado == base.EXCLUIDO else None)
        return resultado


def reativar(executor: dict, tabela: str, registro_id: int) -> None:
    with transacao() as conn:
        base.definir_ativo(conn, tabela, registro_id, True)
        auditoria.registrar(conn, executor["id"], "REATIVAR", tabela, registro_id)


def garantir_unico(tabela: str, coluna: str, valor: Any, registro_id: int | None,
                   mensagem: str) -> None:
    if valor is not None and base.existe(tabela, coluna, valor, registro_id):
        raise RegraNegocioError(mensagem)
