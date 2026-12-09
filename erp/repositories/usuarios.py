from __future__ import annotations

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar

_COLUNAS = "id, email, nome, perfil, ativo, ultimo_acesso, criado_em"


def buscar_por_email(email: str, conn: Connection | None = None) -> dict | None:
    return consultar_um(f"SELECT {_COLUNAS} FROM usuario WHERE email = :email",
                        {"email": email.lower()}, conn)


def buscar_por_id(usuario_id: int, conn: Connection | None = None) -> dict | None:
    return consultar_um(f"SELECT {_COLUNAS} FROM usuario WHERE id = :id",
                        {"id": usuario_id}, conn)


def listar(conn: Connection | None = None) -> list[dict]:
    return consultar(f"SELECT {_COLUNAS} FROM usuario ORDER BY ativo DESC, nome", conn=conn)


def inserir(conn: Connection, email: str, nome: str, perfil: str) -> dict:
    return consultar_um(
        f"""INSERT INTO usuario (email, nome, perfil) VALUES (:email, :nome, :perfil)
            RETURNING {_COLUNAS}""",
        {"email": email.lower(), "nome": nome, "perfil": perfil}, conn)


def atualizar(conn: Connection, usuario_id: int, nome: str, perfil: str, ativo: bool) -> None:
    executar("UPDATE usuario SET nome = :nome, perfil = :perfil, ativo = :ativo WHERE id = :id",
             {"id": usuario_id, "nome": nome, "perfil": perfil, "ativo": ativo}, conn)


def registrar_acesso(conn: Connection, usuario_id: int) -> None:
    executar("UPDATE usuario SET ultimo_acesso = now() WHERE id = :id", {"id": usuario_id}, conn)


def contar_admins_ativos(conn: Connection | None = None) -> int:
    r = consultar_um("SELECT count(*) AS n FROM usuario WHERE perfil = 'ADMIN' AND ativo", conn=conn)
    return r["n"]
