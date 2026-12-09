from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar
from erp.repositories.base import termo_busca


def inserir(conn: Connection, dados: dict) -> int:
    return consultar_um(
        """INSERT INTO ordem_servico (cliente_id, aparelho_id, defeito_relatado, estado_aparelho,
               acessorios_deixados, previsao_entrega, os_origem_id, em_garantia, data_abertura,
               criado_por)
           VALUES (:cliente_id, :aparelho_id, :defeito_relatado, :estado_aparelho,
               :acessorios_deixados, :previsao_entrega, :os_origem_id, :em_garantia,
               :data_abertura, :criado_por)
           RETURNING id""", dados, conn)["id"]


def bloquear(conn: Connection, os_id: int) -> dict | None:
    return consultar_um("SELECT * FROM ordem_servico WHERE id = :id FOR UPDATE", {"id": os_id}, conn)


def ultimo_evento(conn: Connection, os_id: int) -> datetime | None:
    r = consultar_um("SELECT max(criado_em) AS m FROM os_historico_status WHERE os_id = :id",
                     {"id": os_id}, conn)
    return r["m"]


def inserir_historico(conn: Connection, os_id: int, anterior: str | None, novo: str,
                      observacao: str | None, momento: datetime, usuario_id: int) -> None:
    executar("""INSERT INTO os_historico_status (os_id, status_anterior, status_novo, observacao,
                    criado_em, criado_por)
                VALUES (:os, :ant, :novo, :obs, :momento, :usuario)""",
             {"os": os_id, "ant": anterior, "novo": novo, "obs": observacao, "momento": momento,
              "usuario": usuario_id}, conn)


def apagar_itens_orcamento(conn: Connection, os_id: int) -> None:
    executar("DELETE FROM os_servico WHERE os_id = :id", {"id": os_id}, conn)
    executar("DELETE FROM os_peca WHERE os_id = :id AND NOT aplicada", {"id": os_id}, conn)


def inserir_servico(conn: Connection, os_id: int, servico_id: int, quantidade: int, preco,
                    momento: datetime, usuario_id: int) -> None:
    executar("""INSERT INTO os_servico (os_id, servico_id, quantidade, preco_unitario, criado_em,
                    criado_por)
                VALUES (:os, :s, :q, :p, :m, :u)""",
             {"os": os_id, "s": servico_id, "q": quantidade, "p": preco, "m": momento,
              "u": usuario_id}, conn)


def inserir_peca(conn: Connection, os_id: int, produto_id: int, quantidade: int, preco,
                 momento: datetime, usuario_id: int) -> None:
    executar("""INSERT INTO os_peca (os_id, produto_id, quantidade, preco_unitario, criado_em,
                    criado_por)
                VALUES (:os, :p, :q, :preco, :m, :u)""",
             {"os": os_id, "p": produto_id, "q": quantidade, "preco": preco, "m": momento,
              "u": usuario_id}, conn)


def marcar_peca_aplicada(conn: Connection, peca_id: int, custo, momento: datetime,
                         usuario_id: int) -> None:
    executar("""UPDATE os_peca SET aplicada = TRUE, custo_unitario = :c, aplicada_em = :m,
                       aplicada_por = :u WHERE id = :id""",
             {"id": peca_id, "c": custo, "m": momento, "u": usuario_id}, conn)


def servicos(os_id: int, conn: Connection | None = None) -> list[dict]:
    return consultar(
        """SELECT i.id, i.servico_id, s.nome AS servico, i.quantidade, i.preco_unitario,
                  i.valor_total
             FROM os_servico i JOIN servico s ON s.id = i.servico_id
            WHERE i.os_id = :id ORDER BY i.id""", {"id": os_id}, conn)


def pecas(os_id: int, conn: Connection | None = None) -> list[dict]:
    return consultar(
        """SELECT i.id, i.produto_id, p.sku, p.nome AS produto, i.quantidade, i.preco_unitario,
                  i.valor_total, i.custo_unitario, i.aplicada, p.saldo_atual
             FROM os_peca i JOIN produto p ON p.id = i.produto_id
            WHERE i.os_id = :id ORDER BY i.id""", {"id": os_id}, conn)


_SELECT_OS = """
    SELECT os.*, c.nome AS cliente, c.telefone, c.cpf_cnpj,
           ma.nome || ' ' || mo.nome AS aparelho, a.imei_serie, a.cor,
           t.nome AS tecnico, fp.nome AS forma_pagamento
      FROM ordem_servico os
      JOIN cliente c ON c.id = os.cliente_id
      JOIN aparelho a ON a.id = os.aparelho_id
      JOIN modelo_aparelho mo ON mo.id = a.modelo_id
      JOIN marca ma ON ma.id = mo.marca_id
      LEFT JOIN usuario t ON t.id = os.tecnico_id
      LEFT JOIN forma_pagamento fp ON fp.id = os.forma_pagamento_id
"""


def buscar_completa(os_id: int) -> dict | None:
    return consultar_um(_SELECT_OS + " WHERE os.id = :id", {"id": os_id})


def listar(status: list[str] | None, inicio: date, fim: date, busca: str | None = None,
           tecnico_id: int | None = None) -> list[dict]:
    return consultar(
        _SELECT_OS + """
         WHERE (CAST(:todos AS BOOLEAN) OR os.status = ANY(:status))
           AND os.data_abertura::date BETWEEN :inicio AND :fim
           -- "minhas OS" do técnico inclui a fila ainda sem técnico
           AND (CAST(:tecnico AS INT) IS NULL OR os.tecnico_id = :tecnico OR os.tecnico_id IS NULL)
           AND (CAST(:busca AS TEXT) IS NULL
                OR (CAST(:numero AS INT) IS NOT NULL AND os.id = :numero)
                OR (CAST(:numero AS INT) IS NULL
                    AND (c.nome ILIKE :busca OR ma.nome ILIKE :busca OR mo.nome ILIKE :busca
                         OR os.defeito_relatado ILIKE :busca)))
         ORDER BY os.data_abertura DESC
         LIMIT 1000""",
        {"todos": not status, "status": status or [], "inicio": inicio, "fim": fim,
         "tecnico": tecnico_id, "busca": termo_busca(busca), "numero": _numero(busca)})


def _numero(busca: str | None) -> int | None:
    """Busca só com dígitos (ex.: 42 ou #42) procura pelo número da OS."""
    texto = (busca or "").strip().lstrip("#")
    return int(texto) if texto.isdigit() else None


def historico(os_id: int) -> list[dict]:
    return consultar(
        """SELECT h.criado_em, h.status_anterior, h.status_novo, h.observacao, u.nome AS usuario
             FROM os_historico_status h JOIN usuario u ON u.id = h.criado_por
            WHERE h.os_id = :id ORDER BY h.criado_em, h.id""", {"id": os_id})


def titulos(os_id: int) -> list[dict]:
    return consultar(
        """SELECT parcela || '/' || total_parcelas AS parcela, valor, valor_recebido,
                  data_vencimento, status
             FROM conta_receber WHERE os_id = :id ORDER BY parcela""", {"id": os_id})


def tecnicos() -> list[dict]:
    return consultar("""SELECT id, nome FROM usuario
                         WHERE ativo AND perfil IN ('TECNICO', 'ADMIN') ORDER BY nome""")


def contagem_por_status() -> dict[str, int]:
    return {r["status"]: r["n"] for r in consultar(
        "SELECT status, count(*) AS n FROM ordem_servico GROUP BY status")}
