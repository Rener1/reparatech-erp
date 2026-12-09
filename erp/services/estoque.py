"""Estoque: livro-razão de movimentações, custo médio e inventário.

As funções com `conn` são chamadas por Compras, Vendas e Ordens de Serviço
DENTRO da transação delas: se qualquer parte falhar, nada é gravado.
"""
from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.engine import Connection

from erp import validacao as v
from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, exigir_perfil
from erp.repositories import auditoria, estoque as repo
from erp.tempo import momento_operacao

TIPOS = {
    "ENTRADA_COMPRA": "Entrada por compra",
    "SAIDA_VENDA": "Saída por venda",
    "SAIDA_OS": "Saída por OS",
    "ESTORNO_VENDA": "Estorno de venda",
    "ESTORNO_OS": "Estorno de OS",
    "AJUSTE_INVENTARIO": "Ajuste de inventário",
}

_QUATRO_CASAS = Decimal("0.0001")


def _produto(conn: Connection, produto_id: int) -> dict:
    produto = repo.bloquear_produto(conn, produto_id)
    if produto is None:
        raise RegraNegocioError("Produto não encontrado.")
    return produto


def custo_medio_ponderado(saldo: int, custo_atual: Decimal, quantidade: int,
                          custo_entrada: Decimal) -> Decimal:
    """RN07: (saldo × custo atual + entrada × custo da entrada) / (saldo + entrada)."""
    if saldo <= 0:
        return custo_entrada.quantize(_QUATRO_CASAS, ROUND_HALF_UP)
    total = saldo * custo_atual + quantidade * custo_entrada
    return (total / (saldo + quantidade)).quantize(_QUATRO_CASAS, ROUND_HALF_UP)


def entrada_compra(conn: Connection, usuario_id: int, produto_id: int, quantidade: int,
                   custo_unitario: Decimal, compra_id: int, momento: datetime) -> None:
    produto = _produto(conn, produto_id)
    novo_custo = custo_medio_ponderado(produto["saldo_atual"], produto["custo_medio"],
                                       quantidade, custo_unitario)
    repo.atualizar_custo_medio(conn, produto_id, novo_custo)
    repo.inserir_movimentacao(conn, produto_id=produto_id, tipo="ENTRADA_COMPRA",
                              quantidade=quantidade, custo_unitario=custo_unitario,
                              compra_id=compra_id, usuario_id=usuario_id, momento=momento)


def saida(conn: Connection, usuario_id: int, produto_id: int, quantidade: int, tipo: str,
          momento: datetime, *, venda_id: int | None = None, os_id: int | None = None) -> Decimal:
    """Baixa do estoque (RN01). Devolve o custo médio no momento, para cálculo de margem."""
    if tipo not in ("SAIDA_VENDA", "SAIDA_OS"):
        raise ValueError(tipo)
    produto = _produto(conn, produto_id)
    if not produto["ativo"]:
        raise RegraNegocioError(f"O produto {produto['nome']} está inativo.")
    if produto["saldo_atual"] < quantidade:
        raise RegraNegocioError(
            f"Estoque insuficiente de {produto['sku']} — {produto['nome']}: "
            f"disponível {produto['saldo_atual']}, necessário {quantidade} (RN01).")
    repo.inserir_movimentacao(conn, produto_id=produto_id, tipo=tipo, quantidade=-quantidade,
                              custo_unitario=produto["custo_medio"], venda_id=venda_id,
                              os_id=os_id, usuario_id=usuario_id, momento=momento)
    return produto["custo_medio"]


def estorno(conn: Connection, usuario_id: int, produto_id: int, quantidade: int, tipo: str,
            momento: datetime, custo_unitario: Decimal | None, *, venda_id: int | None = None,
            os_id: int | None = None, observacao: str | None = None) -> None:
    """Devolve ao estoque itens de uma venda ou OS cancelada (RN09)."""
    if tipo not in ("ESTORNO_VENDA", "ESTORNO_OS"):
        raise ValueError(tipo)
    _produto(conn, produto_id)
    repo.inserir_movimentacao(conn, produto_id=produto_id, tipo=tipo, quantidade=quantidade,
                              custo_unitario=custo_unitario, venda_id=venda_id, os_id=os_id,
                              observacao=observacao, usuario_id=usuario_id, momento=momento)


def ajustar_inventario(executor: dict, produto_id: int, quantidade_contada,
                       justificativa: str, momento: datetime | None = None) -> int:
    """Corrige o saldo após contagem física. Retorna a diferença lançada."""
    exigir_perfil(executor, ADMIN)
    contada = v.inteiro(quantidade_contada, "a quantidade contada", minimo=0)
    justificativa = v.texto(justificativa, "a justificativa", obrigatorio=True, max_len=500)
    momento = momento_operacao(momento)
    with transacao() as conn:
        produto = _produto(conn, produto_id)
        diferenca = contada - produto["saldo_atual"]
        if diferenca == 0:
            raise RegraNegocioError("A quantidade contada é igual ao saldo: nada a ajustar.")
        mov = repo.inserir_movimentacao(
            conn, produto_id=produto_id, tipo="AJUSTE_INVENTARIO", quantidade=diferenca,
            custo_unitario=produto["custo_medio"], observacao=justificativa,
            usuario_id=executor["id"], momento=momento)
        auditoria.registrar(conn, executor["id"], "AJUSTAR", "movimentacao_estoque", mov["id"], {
            "produto": produto["sku"], "saldo_anterior": produto["saldo_atual"],
            "contado": contada, "diferenca": diferenca, "justificativa": justificativa})
        return diferenca
