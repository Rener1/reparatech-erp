from __future__ import annotations

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar


def listar(conn: Connection | None = None) -> list[dict]:
    return consultar("SELECT chave, valor, descricao, atualizado_em FROM parametro ORDER BY chave",
                     conn=conn)


def obter(chave: str, conn: Connection | None = None) -> str:
    r = consultar_um("SELECT valor FROM parametro WHERE chave = :chave", {"chave": chave}, conn)
    if r is None:
        raise KeyError(f"Parâmetro '{chave}' não cadastrado")
    return r["valor"]


def atualizar(conn: Connection, chave: str, valor: str, usuario_id: int) -> None:
    executar("""UPDATE parametro SET valor = :valor, atualizado_em = now(), atualizado_por = :uid
                 WHERE chave = :chave""",
             {"chave": chave, "valor": valor, "uid": usuario_id}, conn)
