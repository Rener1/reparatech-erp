"""Compras: pedido ao fornecedor → recebimento (estoque + financeiro).

Integração (tudo em UMA transação no recebimento):
  * Estoque: entrada de cada item e recálculo do custo médio (RN07),
    com o frete rateado entre os itens proporcionalmente ao valor.
  * Financeiro: conta(s) a pagar na categoria 'Compra de mercadorias'.
"""
from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from erp import validacao as v
from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, FINANCEIRO, exigir_perfil
from erp.repositories import auditoria, base, compras as repo
from erp.services import estoque, financeiro
from erp.tempo import momento_operacao

PERFIS = (ADMIN, FINANCEIRO)
STATUS = {"PEDIDO": "Pedido", "RECEBIDA": "Recebida", "CANCELADA": "Cancelada"}


def _validar_itens(itens: list[dict]) -> list[dict]:
    limpos, vistos = [], set()
    for item in itens or []:
        if not item.get("produto_id"):
            continue  # linha vazia do editor
        produto = base.buscar(None, "produto", item["produto_id"])
        if produto is None or not produto["ativo"]:
            raise RegraNegocioError("Há um produto inválido ou inativo nos itens.")
        if produto["id"] in vistos:
            raise RegraNegocioError(f"O produto {produto['sku']} aparece mais de uma vez.")
        vistos.add(produto["id"])
        limpos.append({
            "produto_id": produto["id"],
            "quantidade": v.inteiro(item.get("quantidade"), f"a quantidade de {produto['sku']}",
                                    minimo=1, maximo=100000),
            "custo_unitario": v.dinheiro(item.get("custo_unitario"),
                                         f"o custo de {produto['sku']}", permitir_zero=False),
        })
    if not limpos:
        raise RegraNegocioError("Inclua pelo menos um item.")
    return limpos


def criar_pedido(executor: dict, fornecedor_id: int, itens: list[dict], forma_pagamento_id: int,
                 parcelas=1, valor_frete=0, observacao: str | None = None,
                 momento: datetime | None = None) -> int:
    exigir_perfil(executor, *PERFIS)
    fornecedor = base.buscar(None, "fornecedor", fornecedor_id or 0)
    if fornecedor is None or not fornecedor["ativo"]:
        raise RegraNegocioError("Selecione um fornecedor ativo.")
    itens = _validar_itens(itens)
    forma, parcelas = financeiro.validar_pagamento(forma_pagamento_id, parcelas)
    frete = v.dinheiro(valor_frete or 0, "o frete")
    momento = momento_operacao(momento)
    valor_produtos = sum((Decimal(i["quantidade"]) * i["custo_unitario"] for i in itens),
                         Decimal("0")).quantize(Decimal("0.01"), ROUND_HALF_UP)
    with transacao() as conn:
        compra_id = repo.inserir(conn, {
            "fornecedor_id": fornecedor["id"], "valor_produtos": valor_produtos,
            "valor_frete": frete, "forma_pagamento_id": forma["id"], "parcelas": parcelas,
            "observacao": v.texto(observacao, "a observação", max_len=1000),
            "data_pedido": momento, "criado_por": executor["id"]})
        for item in itens:
            repo.inserir_item(conn, compra_id, item["produto_id"], item["quantidade"],
                              item["custo_unitario"])
        auditoria.registrar(conn, executor["id"], "CRIAR", "compra", compra_id,
                            {"fornecedor": fornecedor["razao_social"], "itens": itens,
                             "frete": frete, "total": valor_produtos + frete})
    return compra_id


def ratear_frete(itens: list[dict], frete: Decimal) -> dict[int, Decimal]:
    """Custo unitário efetivo de cada item = custo + parcela do frete (proporcional ao valor)."""
    total = sum(Decimal(i["quantidade"]) * i["custo_unitario"] for i in itens)
    custos = {}
    for i in itens:
        valor_item = Decimal(i["quantidade"]) * i["custo_unitario"]
        frete_item = frete * valor_item / total if total else Decimal("0")
        custos[i["produto_id"]] = (i["custo_unitario"] + frete_item / i["quantidade"]).quantize(
            Decimal("0.0001"), ROUND_HALF_UP)
    return custos


def receber(executor: dict, compra_id: int, numero_nota: str | None = None,
            momento: datetime | None = None) -> None:
    exigir_perfil(executor, *PERFIS)
    numero_nota = v.texto(numero_nota, "o número da nota", max_len=30)
    momento = momento_operacao(momento)
    with transacao() as conn:
        compra = repo.bloquear(conn, compra_id)
        if compra is None:
            raise RegraNegocioError("Compra não encontrada.")
        if compra["status"] != "PEDIDO":
            raise RegraNegocioError("Só pedidos em aberto podem ser recebidos.")
        if momento < compra["data_pedido"]:
            raise RegraNegocioError("O recebimento não pode ser anterior ao pedido.")
        itens = repo.itens(compra_id, conn)
        custos = ratear_frete(itens, compra["valor_frete"])
        for item in itens:
            estoque.entrada_compra(conn, executor["id"], item["produto_id"], item["quantidade"],
                                   custos[item["produto_id"]], compra_id, momento)
        repo.marcar_recebida(conn, compra_id, numero_nota, momento, executor["id"])
        forma = base.buscar(conn, "forma_pagamento", compra["forma_pagamento_id"])
        titulos = financeiro.gerar_pagar(
            conn, executor["id"], descricao=f"Compra #{compra_id}"
            + (f" — NF {numero_nota}" if numero_nota else ""),
            categoria_codigo="COMPRA_MERCADORIA", valor=compra["valor_total"], forma=forma,
            parcelas=compra["parcelas"], momento=momento, fornecedor_id=compra["fornecedor_id"],
            compra_id=compra_id)
        auditoria.registrar(conn, executor["id"], "RECEBER", "compra", compra_id,
                            {"nota": numero_nota, "titulos": titulos})


def cancelar(executor: dict, compra_id: int, motivo: str, momento: datetime | None = None) -> None:
    """Só pedidos ainda não recebidos: depois do recebimento a mercadoria já
    entrou no estoque e a dívida já existe."""
    exigir_perfil(executor, *PERFIS)
    motivo = v.texto(motivo, "o motivo", obrigatorio=True, max_len=500)
    momento = momento_operacao(momento)
    with transacao() as conn:
        compra = repo.bloquear(conn, compra_id)
        if compra is None:
            raise RegraNegocioError("Compra não encontrada.")
        if compra["status"] != "PEDIDO":
            raise RegraNegocioError("Só pedidos ainda não recebidos podem ser cancelados.")
        repo.marcar_cancelada(conn, compra_id, motivo, momento, executor["id"])
        auditoria.registrar(conn, executor["id"], "CANCELAR", "compra", compra_id,
                            {"motivo": motivo})
