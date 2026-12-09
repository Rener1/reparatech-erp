from __future__ import annotations

import json
from typing import Any

from sqlalchemy.engine import Connection

from erp.db import consultar, executar


def registrar(conn: Connection, usuario_id: int | None, acao: str, entidade: str,
              entidade_id: int | None = None, detalhes: dict[str, Any] | None = None) -> None:
    executar(
        """INSERT INTO log_operacao (usuario_id, acao, entidade, entidade_id, detalhes)
           VALUES (:usuario_id, :acao, :entidade, :entidade_id, CAST(:detalhes AS JSONB))""",
        {"usuario_id": usuario_id, "acao": acao, "entidade": entidade,
         "entidade_id": entidade_id,
         "detalhes": json.dumps(detalhes, default=str, ensure_ascii=False) if detalhes else None},
        conn)


def listar(limite: int = 500, entidade: str | None = None) -> list[dict]:
    return consultar(
        """SELECT l.criado_em, u.nome AS usuario, l.acao, l.entidade, l.entidade_id, l.detalhes
             FROM log_operacao l
             LEFT JOIN usuario u ON u.id = l.usuario_id
            WHERE (CAST(:entidade AS TEXT) IS NULL OR l.entidade = :entidade)
            ORDER BY l.criado_em DESC
            LIMIT :limite""",
        {"limite": limite, "entidade": entidade})
