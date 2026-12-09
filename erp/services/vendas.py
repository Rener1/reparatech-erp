"""Vendas de balcão: orçamento → venda finalizada (→ cancelamento com estorno).

Integração ao finalizar (UMA transação):
  * Estoque: saída de cada item (RN01), guardando o custo médio do momento
    para o cálculo de margem.
  * Financeiro: conta(s) a receber na categoria 'Receita de produtos'
    (à vista já nasce quitada).
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy.engine import Connection

from erp import validacao as v
from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, ATENDENTE, exigir_perfil
from erp.repositories import auditoria, base, vendas as repo
from erp.services import estoque, financeiro
from erp.services.comercial import validar_desconto
from erp.tempo import momento_operacao

PERFIS = (ADMIN, ATENDENTE)
STATUS = {"ORCAMENTO": "Orçamento", "FINALIZADA": "Finalizada", "CANCELADA": "Cancelada"}


def _itens(itens: list[dict]) -> list[dict]:
    limpos, vistos = [], set()
    for item in itens or []:
        if not item.get("produto_id"):
            continue
        produto = base.buscar(None, "produto", item["produto_id"])
        if produto is None or not produto["ativo"]:
            raise RegraNegocioError("Há um produto inválido ou inativo nos itens.")
        if produto["id"] in vistos:
            raise RegraNegocioError(f"O produto {produto['sku']} aparece mais de uma vez.")
        vistos.add(produto["id"])
        limpos.append({"produto_id": produto["id"],
                       "quantidade": v.inteiro(item.get("quantidade"),
                                               f"a quantidade de {produto['sku']}",
                                               minimo=1, maximo=1000),
                       # O preço vem do cadastro: o atendente não altera preço, só dá desconto.
                       "preco_unitario": produto["preco_venda"]})
    if not limpos:
        raise RegraNegocioError("Inclua pelo menos um item.")
    return limpos


def _salvar(conn: Connection, executor: dict, venda_id: int | None, cliente_id: int | None,
            itens: list[dict], desconto, observacao: str | None, momento: datetime) -> int:
    if cliente_id:
        cliente = base.buscar(conn, "cliente", cliente_id)
        if cliente is None or not cliente["ativo"]:
            raise RegraNegocioError("Cliente inválido ou inativo.")
    itens = _itens(itens)
    subtotal = sum((i["quantidade"] * i["preco_unitario"] for i in itens), Decimal("0"))
    cabecalho = {"cliente_id": cliente_id or None, "subtotal": subtotal,
                 "desconto": validar_desconto(executor, subtotal, desconto),
                 "observacao": v.texto(observacao, "a observação", max_len=500)}
    if venda_id is None:
        venda_id = repo.inserir(conn, {**cabecalho, "criado_em": momento,
                                       "criado_por": executor["id"]})
    else:
        venda = repo.bloquear(conn, venda_id)
        if venda is None or venda["status"] != "ORCAMENTO":
            raise RegraNegocioError("Só orçamentos podem ser alterados.")
        repo.atualizar_cabecalho(conn, venda_id, cabecalho)
        repo.apagar_itens(conn, venda_id)
    for item in itens:
        repo.inserir_item(conn, venda_id, item)
    return venda_id


def _finalizar(conn: Connection, executor: dict, venda_id: int, forma_pagamento_id: int,
               parcelas, momento: datetime) -> None:
    forma, parcelas = financeiro.validar_pagamento(forma_pagamento_id, parcelas)
    venda = repo.bloquear(conn, venda_id)
    if venda is None or venda["status"] != "ORCAMENTO":
        raise RegraNegocioError("Só orçamentos podem ser finalizados.")
    if momento < venda["criado_em"]:
        raise RegraNegocioError("A venda não pode ser anterior ao orçamento.")
    if not forma["a_vista"] and not venda["cliente_id"]:
        raise RegraNegocioError("Venda a prazo exige um cliente identificado (RN21).")
    for item in repo.itens(venda_id, conn):
        custo = estoque.saida(conn, executor["id"], item["produto_id"], item["quantidade"],
                              "SAIDA_VENDA", momento, venda_id=venda_id)
        repo.registrar_custo_item(conn, item["id"], custo)
    repo.marcar_finalizada(conn, venda_id, forma["id"], parcelas, momento, executor["id"])
    financeiro.gerar_receber(conn, executor["id"], descricao=f"Venda #{venda_id}",
                             categoria_codigo="RECEITA_PRODUTO", valor=venda["total"],
                             forma=forma, parcelas=parcelas, momento=momento,
                             cliente_id=venda["cliente_id"], venda_id=venda_id)


def salvar_orcamento(executor: dict, cliente_id: int | None, itens: list[dict], desconto=0,
                     observacao: str | None = None, venda_id: int | None = None,
                     momento: datetime | None = None) -> int:
    exigir_perfil(executor, *PERFIS)
    momento = momento_operacao(momento)
    with transacao() as conn:
        venda_id_final = _salvar(conn, executor, venda_id, cliente_id, itens, desconto,
                                 observacao, momento)
        auditoria.registrar(conn, executor["id"], "CRIAR" if venda_id is None else "ATUALIZAR",
                            "venda", venda_id_final, {"status": "ORCAMENTO", "itens": itens})
    return venda_id_final


def finalizar(executor: dict, venda_id: int, forma_pagamento_id: int, parcelas=1,
              momento: datetime | None = None) -> None:
    exigir_perfil(executor, *PERFIS)
    momento = momento_operacao(momento)
    with transacao() as conn:
        _finalizar(conn, executor, venda_id, forma_pagamento_id, parcelas, momento)
        auditoria.registrar(conn, executor["id"], "FINALIZAR", "venda", venda_id)


def vender(executor: dict, cliente_id: int | None, itens: list[dict], forma_pagamento_id: int,
           parcelas=1, desconto=0, observacao: str | None = None,
           momento: datetime | None = None) -> int:
    """Venda direta: cria e finaliza numa única transação."""
    exigir_perfil(executor, *PERFIS)
    momento = momento_operacao(momento)
    with transacao() as conn:
        venda_id = _salvar(conn, executor, None, cliente_id, itens, desconto, observacao, momento)
        _finalizar(conn, executor, venda_id, forma_pagamento_id, parcelas, momento)
        auditoria.registrar(conn, executor["id"], "FINALIZAR", "venda", venda_id,
                            {"itens": itens, "desconto": desconto})
    return venda_id


def cancelar(executor: dict, venda_id: int, motivo: str, momento: datetime | None = None) -> Decimal:
    """Cancela orçamento ou venda. Venda finalizada só pelo administrador (RN22):
    estorna o estoque e cancela/devolve os valores no financeiro (RN09).
    Retorna o valor devolvido ao cliente."""
    exigir_perfil(executor, *PERFIS)
    motivo = v.texto(motivo, "o motivo", obrigatorio=True, max_len=500)
    momento = momento_operacao(momento)
    with transacao() as conn:
        venda = repo.bloquear(conn, venda_id)
        if venda is None:
            raise RegraNegocioError("Venda não encontrada.")
        if venda["status"] == "CANCELADA":
            raise RegraNegocioError("A venda já está cancelada.")
        devolvido = Decimal("0")
        if venda["status"] == "FINALIZADA":
            exigir_perfil(executor, ADMIN)
            for item in repo.itens(venda_id, conn):
                estoque.estorno(conn, executor["id"], item["produto_id"], item["quantidade"],
                                "ESTORNO_VENDA", momento, item["custo_unitario"],
                                venda_id=venda_id, observacao=motivo)
            devolvido = financeiro.cancelar_receber_da_origem(
                conn, executor["id"], motivo=motivo, momento=momento, venda_id=venda_id,
                descricao_origem=f"Venda #{venda_id}")
        repo.marcar_cancelada(conn, venda_id, motivo, momento, executor["id"])
        auditoria.registrar(conn, executor["id"], "CANCELAR", "venda", venda_id,
                            {"motivo": motivo, "status_anterior": venda["status"],
                             "devolvido": devolvido})
    return devolvido
