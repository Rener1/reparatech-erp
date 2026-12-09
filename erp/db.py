"""Camada de acesso a dados: conexão com o PostgreSQL e helpers de consulta.

As camadas acima (repositories/services) recebem uma conexão (`conn`) para
que várias operações participem da MESMA transação. Exemplo:

    with transacao() as conn:
        vendas_repo.inserir(conn, ...)
        estoque_repo.registrar_movimentacao(conn, ...)
        financeiro_repo.criar_conta_receber(conn, ...)
    # commit automático ao sair do bloco; rollback se houver exceção
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterator

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection, Engine

from erp.tempo import FUSO_NOME


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        url = st.secrets["database"]["url"]
    # Fixa o driver psycopg2 (o SQLAlchemy 2.1 usa psycopg 3 por padrão em "postgresql://").
    for prefixo in ("postgresql://", "postgres://"):
        if url.startswith(prefixo):
            url = "postgresql+psycopg2://" + url[len(prefixo):]
    return url


@st.cache_resource(show_spinner=False)
def get_engine() -> Engine:
    engine = create_engine(
        _database_url(),
        pool_pre_ping=True,   # descarta conexões derrubadas pelo pooler do Supabase
        pool_size=3,
        max_overflow=2,
        pool_recycle=300,
    )

    @event.listens_for(engine, "connect")
    def _fuso_horario(dbapi_conn, _registro):
        # current_date, now() e as datas devolvidas passam a usar o fuso da empresa.
        with dbapi_conn.cursor() as cur:
            cur.execute(f"SET TIME ZONE '{FUSO_NOME}'")
        dbapi_conn.commit()

    return engine


@contextmanager
def transacao() -> Iterator[Connection]:
    """Abre uma transação: commit ao final, rollback em caso de erro."""
    with get_engine().begin() as conn:
        yield conn


@contextmanager
def _conexao(conn: Connection | None) -> Iterator[Connection]:
    if conn is not None:
        yield conn
    else:
        with transacao() as nova:
            yield nova


def consultar(sql: str, params: dict[str, Any] | None = None,
              conn: Connection | None = None) -> list[dict[str, Any]]:
    with _conexao(conn) as c:
        return [dict(r) for r in c.execute(text(sql), params or {}).mappings()]


def consultar_um(sql: str, params: dict[str, Any] | None = None,
                 conn: Connection | None = None) -> dict[str, Any] | None:
    linhas = consultar(sql, params, conn)
    return linhas[0] if linhas else None


def executar(sql: str, params: dict[str, Any] | None = None,
             conn: Connection | None = None) -> int:
    """Executa INSERT/UPDATE/DELETE. Retorna o número de linhas afetadas."""
    with _conexao(conn) as c:
        return c.execute(text(sql), params or {}).rowcount


def consultar_df(sql: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
    with get_engine().connect() as c:
        return pd.read_sql_query(text(sql), c, params=params or {})
