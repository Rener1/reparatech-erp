"""Regras de negócio de usuários e controle de acesso (RN14, RN15)."""
from __future__ import annotations

import re

from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, PERFIS, exigir_perfil
from erp.repositories import auditoria, usuarios as repo

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def autenticar(email: str, nome_google: str | None, admins_bootstrap: list[str]) -> dict | None:
    """Vincula a conta Google a um usuário do sistema.

    Retorna o usuário ativo, ou None se o e-mail não tem acesso. E-mails
    listados em `admins_bootstrap` (secrets) são criados como ADMIN no
    primeiro login, para que o sistema possa ser configurado.
    """
    email = email.lower()
    with transacao() as conn:
        usuario = repo.buscar_por_email(email, conn)
        if usuario is None and email in {a.lower() for a in admins_bootstrap}:
            usuario = repo.inserir(conn, email, nome_google or email, ADMIN)
            auditoria.registrar(conn, usuario["id"], "CRIAR", "usuario", usuario["id"],
                                {"origem": "bootstrap de administrador"})
        if usuario is None or not usuario["ativo"]:
            return None
        repo.registrar_acesso(conn, usuario["id"])
        auditoria.registrar(conn, usuario["id"], "LOGIN", "usuario", usuario["id"])
        return usuario


def criar(executor: dict, email: str, nome: str, perfil: str) -> dict:
    exigir_perfil(executor, ADMIN)
    email = email.strip().lower()
    nome = nome.strip()
    if not _EMAIL_RE.match(email):
        raise RegraNegocioError("E-mail inválido.")
    if not nome:
        raise RegraNegocioError("Informe o nome.")
    if perfil not in PERFIS:
        raise RegraNegocioError("Perfil inválido.")
    with transacao() as conn:
        if repo.buscar_por_email(email, conn):
            raise RegraNegocioError("Já existe um usuário com este e-mail.")
        novo = repo.inserir(conn, email, nome, perfil)
        auditoria.registrar(conn, executor["id"], "CRIAR", "usuario", novo["id"],
                            {"email": email, "perfil": perfil})
        return novo


def atualizar(executor: dict, usuario_id: int, nome: str, perfil: str, ativo: bool) -> None:
    exigir_perfil(executor, ADMIN)
    nome = nome.strip()
    if not nome:
        raise RegraNegocioError("Informe o nome.")
    if perfil not in PERFIS:
        raise RegraNegocioError("Perfil inválido.")
    with transacao() as conn:
        atual = repo.buscar_por_id(usuario_id, conn)
        if atual is None:
            raise RegraNegocioError("Usuário não encontrado.")
        if usuario_id == executor["id"] and (not ativo or perfil != ADMIN):
            raise RegraNegocioError("Você não pode inativar nem rebaixar o seu próprio usuário.")
        perde_admin = atual["perfil"] == ADMIN and atual["ativo"] and (perfil != ADMIN or not ativo)
        if perde_admin and repo.contar_admins_ativos(conn) <= 1:
            raise RegraNegocioError("O sistema precisa ter pelo menos um administrador ativo.")
        repo.atualizar(conn, usuario_id, nome, perfil, ativo)
        auditoria.registrar(conn, executor["id"], "ATUALIZAR", "usuario", usuario_id, {
            "antes": {"nome": atual["nome"], "perfil": atual["perfil"], "ativo": atual["ativo"]},
            "depois": {"nome": nome, "perfil": perfil, "ativo": ativo},
        })
