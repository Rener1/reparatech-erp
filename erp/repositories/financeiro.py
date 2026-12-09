from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.engine import Connection

from erp.db import consultar, consultar_um, executar

# Nomes das tabelas/colunas por tipo de título (vêm do código, nunca do usuário)
TABELAS = {"RECEBER": ("conta_receber", "valor_recebido", "cliente"),
           "PAGAR": ("conta_pagar", "valor_pago", "fornecedor")}


def categoria_por_codigo(conn: Connection, codigo: str) -> int:
    r = consultar_um("SELECT id FROM categoria_financeira WHERE codigo = :c", {"c": codigo}, conn)
    if r is None:
        raise RuntimeError(f"Categoria financeira do sistema '{codigo}' não cadastrada (seed.sql)")
    return r["id"]


def inserir_conta_receber(conn: Connection, dados: dict) -> int:
    return consultar_um(
        """INSERT INTO conta_receber (descricao, categoria_id, cliente_id, venda_id, os_id,
               forma_pagamento_id, parcela, total_parcelas, valor, data_emissao,
               data_vencimento, criado_por)
           VALUES (:descricao, :categoria_id, :cliente_id, :venda_id, :os_id,
               :forma_pagamento_id, :parcela, :total_parcelas, :valor, :data_emissao,
               :data_vencimento, :criado_por)
           RETURNING id""", dados, conn)["id"]


def inserir_conta_pagar(conn: Connection, dados: dict) -> int:
    return consultar_um(
        """INSERT INTO conta_pagar (descricao, categoria_id, fornecedor_id, compra_id,
               forma_pagamento_id, parcela, total_parcelas, valor, data_emissao,
               data_vencimento, criado_por)
           VALUES (:descricao, :categoria_id, :fornecedor_id, :compra_id,
               :forma_pagamento_id, :parcela, :total_parcelas, :valor, :data_emissao,
               :data_vencimento, :criado_por)
           RETURNING id""", dados, conn)["id"]


def inserir_baixa(conn: Connection, tipo: str, conta_id: int, valor: Decimal,
                  forma_pagamento_id: int, momento: datetime, usuario_id: int,
                  observacao: str | None = None) -> int:
    coluna = "conta_receber_id" if tipo == "RECEBER" else "conta_pagar_id"
    return consultar_um(
        f"""INSERT INTO baixa ({coluna}, valor, forma_pagamento_id, data_baixa, observacao,
                criado_em, criado_por)
            VALUES (:conta, :valor, :forma, :momento, :obs, :momento, :usuario)
            RETURNING id""",
        {"conta": conta_id, "valor": valor, "forma": forma_pagamento_id, "momento": momento,
         "obs": observacao, "usuario": usuario_id}, conn)["id"]


def bloquear_conta(conn: Connection, tipo: str, conta_id: int) -> dict | None:
    tabela, pago, _ = TABELAS[tipo]
    return consultar_um(
        f"""SELECT *, valor - {pago} AS saldo FROM {tabela} WHERE id = :id FOR UPDATE""",
        {"id": conta_id}, conn)


def cancelar_conta(conn: Connection, tipo: str, conta_id: int, usuario_id: int, motivo: str,
                   momento: datetime) -> None:
    tabela = TABELAS[tipo][0]
    executar(f"""UPDATE {tabela} SET status = 'CANCELADA', cancelado_em = :momento,
                        cancelado_por = :usuario, motivo_cancelamento = :motivo
                  WHERE id = :id""",
             {"id": conta_id, "usuario": usuario_id, "motivo": motivo, "momento": momento}, conn)


def contas_da_origem(conn: Connection, *, venda_id: int | None = None,
                     os_id: int | None = None) -> list[dict]:
    return consultar(
        """SELECT id, valor, valor_recebido, status, forma_pagamento_id, cliente_id
             FROM conta_receber
            WHERE status <> 'CANCELADA'
              AND ((CAST(:venda AS INT) IS NOT NULL AND venda_id = :venda)
                OR (CAST(:os AS INT) IS NOT NULL AND os_id = :os))
            ORDER BY parcela FOR UPDATE""", {"venda": venda_id, "os": os_id}, conn)


def listar_contas(tipo: str, situacao: str, inicio: date | None, fim: date | None,
                  busca: str | None = None) -> list[dict]:
    tabela, pago, pessoa = TABELAS[tipo]
    origem = ("CASE WHEN t.venda_id IS NOT NULL THEN 'Venda #' || t.venda_id "
              "WHEN t.os_id IS NOT NULL THEN 'OS #' || t.os_id END"
              if tipo == "RECEBER" else
              "CASE WHEN t.compra_id IS NOT NULL THEN 'Compra #' || t.compra_id "
              "ELSE 'Despesa' END")
    nome_pessoa = "p.nome" if tipo == "RECEBER" else "COALESCE(p.nome_fantasia, p.razao_social)"
    return consultar(
        f"""SELECT t.id, t.descricao, {nome_pessoa} AS pessoa, c.nome AS categoria,
                   {origem} AS origem, t.parcela || '/' || t.total_parcelas AS parcela,
                   t.valor, t.{pago} AS pago, t.valor - t.{pago} AS saldo,
                   t.data_emissao, t.data_vencimento, t.status,
                   (t.status IN ('ABERTA', 'PARCIAL') AND t.data_vencimento < current_date) AS vencida,
                   f.nome AS forma_pagamento, t.motivo_cancelamento
              FROM {tabela} t
              JOIN categoria_financeira c ON c.id = t.categoria_id
              LEFT JOIN {pessoa} p ON p.id = t.{pessoa}_id
              LEFT JOIN forma_pagamento f ON f.id = t.forma_pagamento_id
             WHERE (:situacao = 'TODAS'
                    OR (:situacao = 'EM_ABERTO' AND t.status IN ('ABERTA', 'PARCIAL'))
                    OR (:situacao = 'VENCIDAS' AND t.status IN ('ABERTA', 'PARCIAL')
                        AND t.data_vencimento < current_date)
                    OR t.status = :situacao)
               AND (CAST(:inicio AS DATE) IS NULL OR t.data_vencimento >= :inicio)
               AND (CAST(:fim AS DATE) IS NULL OR t.data_vencimento <= :fim)
               AND (CAST(:busca AS TEXT) IS NULL OR t.descricao ILIKE :busca)
             ORDER BY t.data_vencimento, t.id
             LIMIT 2000""",
        {"situacao": situacao, "inicio": inicio, "fim": fim,
         "busca": f"%{busca.strip()}%" if busca and busca.strip() else None})


def baixas_da_conta(tipo: str, conta_id: int) -> list[dict]:
    coluna = "conta_receber_id" if tipo == "RECEBER" else "conta_pagar_id"
    return consultar(
        f"""SELECT b.data_baixa, b.valor, f.nome AS forma_pagamento, u.nome AS usuario,
                   b.observacao
              FROM baixa b
              JOIN forma_pagamento f ON f.id = b.forma_pagamento_id
              JOIN usuario u ON u.id = b.criado_por
             WHERE b.{coluna} = :id ORDER BY b.data_baixa""", {"id": conta_id})


def fluxo_realizado(inicio: date, fim: date) -> list[dict]:
    return consultar(
        """SELECT data_baixa, tipo, categoria, forma_pagamento, descricao, valor
             FROM v_fluxo_caixa_realizado
            WHERE data_baixa::date BETWEEN :inicio AND :fim
            ORDER BY data_baixa""", {"inicio": inicio, "fim": fim})


def saldo_realizado_ate(data_limite: date) -> Decimal:
    r = consultar_um("""SELECT COALESCE(sum(valor), 0) AS saldo FROM v_fluxo_caixa_realizado
                         WHERE data_baixa::date < :d""", {"d": data_limite})
    return r["saldo"]


def fluxo_previsto(fim: date) -> list[dict]:
    return consultar(
        """SELECT tipo, titulo_id, descricao, data_vencimento, valor_aberto
             FROM v_fluxo_caixa_previsto
            WHERE data_vencimento <= :fim
            ORDER BY data_vencimento""", {"fim": fim})
