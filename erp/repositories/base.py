"""Operações genéricas de escrita usadas pelos repositórios de cadastro.

Os nomes de tabela e coluna vêm sempre do código (nunca do usuário);
os valores são passados como parâmetros (sem risco de SQL injection).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from erp.db import consultar_um, executar

EXCLUIDO = "EXCLUIDO"
INATIVADO = "INATIVADO"

_FK_VIOLATION = "23503"


def inserir(conn: Connection, tabela: str, dados: dict[str, Any]) -> int:
    colunas = ", ".join(dados)
    valores = ", ".join(f":{c}" for c in dados)
    r = consultar_um(f"INSERT INTO {tabela} ({colunas}) VALUES ({valores}) RETURNING id",
                     dados, conn)
    return r["id"]


def atualizar(conn: Connection, tabela: str, registro_id: int, dados: dict[str, Any]) -> None:
    sets = ", ".join(f"{c} = :{c}" for c in dados)
    executar(f"UPDATE {tabela} SET {sets} WHERE id = :_id", {**dados, "_id": registro_id}, conn)


def buscar(conn: Connection | None, tabela: str, registro_id: int) -> dict | None:
    return consultar_um(f"SELECT * FROM {tabela} WHERE id = :id", {"id": registro_id}, conn)


def definir_ativo(conn: Connection, tabela: str, registro_id: int, ativo: bool) -> None:
    executar(f"UPDATE {tabela} SET ativo = :ativo WHERE id = :id",
             {"id": registro_id, "ativo": ativo}, conn)


def remover_ou_inativar(conn: Connection, tabela: str, registro_id: int) -> str:
    """Exclui o registro; se ele já foi usado em outra tabela, apenas inativa (RN10).

    A exclusão é tentada dentro de um SAVEPOINT: se o banco recusar por chave
    estrangeira (registro referenciado), desfaz só a tentativa e inativa.
    """
    savepoint = conn.begin_nested()
    try:
        conn.execute(text(f"DELETE FROM {tabela} WHERE id = :id"), {"id": registro_id})
        savepoint.commit()
        return EXCLUIDO
    except IntegrityError as e:
        savepoint.rollback()
        if getattr(e.orig, "pgcode", None) != _FK_VIOLATION:
            raise
    definir_ativo(conn, tabela, registro_id, False)
    return INATIVADO


def existe(tabela: str, coluna: str, valor: Any, ignorar_id: int | None = None,
           conn: Connection | None = None) -> bool:
    """Verifica unicidade antes de gravar (para dar uma mensagem amigável)."""
    r = consultar_um(
        f"""SELECT EXISTS (SELECT 1 FROM {tabela}
                            WHERE {coluna} = :valor AND id IS DISTINCT FROM :ignorar) AS existe""",
        {"valor": valor, "ignorar": ignorar_id}, conn)
    return r["existe"]


def termo_busca(busca: str | None) -> str | None:
    """Converte o texto digitado em padrão para ILIKE (ou None se vazio)."""
    busca = (busca or "").strip()
    return f"%{busca}%" if busca else None
