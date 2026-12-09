"""Tabelas auxiliares (somente administrador)."""
from __future__ import annotations

from erp import validacao as v
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, exigir_perfil
from erp.repositories import auxiliares as repo, base
from erp.services import cadastro_base as cb

TIPOS_APARELHO = {"SMARTPHONE": "Smartphone", "TABLET": "Tablet", "NOTEBOOK": "Notebook",
                  "OUTRO": "Outro"}
TIPOS_PAGAMENTO = {"DINHEIRO": "Dinheiro", "PIX": "Pix", "CARTAO_DEBITO": "Cartão de débito",
                   "CARTAO_CREDITO": "Cartão de crédito", "BOLETO": "Boleto",
                   "TRANSFERENCIA": "Transferência"}
_PAGAMENTO_SEMPRE_A_VISTA = {"DINHEIRO", "PIX", "CARTAO_DEBITO"}
TIPOS_FINANCEIROS = {"RECEITA": "Receita", "DESPESA": "Despesa"}


def _marca(d: dict, rid: int | None) -> dict:
    limpos = {"nome": v.texto(d.get("nome"), "o nome", obrigatorio=True, max_len=60)}
    cb.garantir_unico("marca", "nome", limpos["nome"], rid, "Marca já cadastrada.")
    return limpos


def _modelo(d: dict, rid: int | None) -> dict:
    marca = base.buscar(None, "marca", d.get("marca_id") or 0)
    if marca is None or not marca["ativo"]:
        raise RegraNegocioError("Selecione uma marca ativa.")
    nome = v.texto(d.get("nome"), "o nome do modelo", obrigatorio=True, max_len=80)
    for m in repo.modelos(marca["id"]):
        if m["nome"].lower() == nome.lower() and m["id"] != rid:
            raise RegraNegocioError("Modelo já cadastrado para esta marca.")
    return {"marca_id": marca["id"], "nome": nome,
            "tipo": v.opcao(d.get("tipo"), TIPOS_APARELHO, "tipo de aparelho")}


def _categoria_produto(d: dict, rid: int | None) -> dict:
    limpos = {"nome": v.texto(d.get("nome"), "o nome", obrigatorio=True, max_len=60)}
    cb.garantir_unico("categoria_produto", "nome", limpos["nome"], rid, "Categoria já cadastrada.")
    return limpos


def _local_estoque(d: dict, rid: int | None) -> dict:
    codigo = v.texto(d.get("codigo"), "o código", obrigatorio=True, max_len=20).upper()
    cb.garantir_unico("local_estoque", "codigo", codigo, rid, "Código de local já cadastrado.")
    return {"codigo": codigo,
            "descricao": v.texto(d.get("descricao"), "a descrição", obrigatorio=True, max_len=100)}


def _forma_pagamento(d: dict, rid: int | None) -> dict:
    tipo = v.opcao(d.get("tipo"), TIPOS_PAGAMENTO, "tipo de pagamento")
    a_vista = bool(d.get("a_vista")) or tipo in _PAGAMENTO_SEMPRE_A_VISTA
    max_parcelas = 1 if a_vista else v.inteiro(d.get("max_parcelas"), "o máximo de parcelas",
                                               minimo=1, maximo=24)
    nome = v.texto(d.get("nome"), "o nome", obrigatorio=True, max_len=40)
    cb.garantir_unico("forma_pagamento", "nome", nome, rid, "Forma de pagamento já cadastrada.")
    return {"nome": nome, "tipo": tipo, "a_vista": a_vista, "max_parcelas": max_parcelas}


def _categoria_financeira(d: dict, rid: int | None) -> dict:
    tipo = v.opcao(d.get("tipo"), TIPOS_FINANCEIROS, "tipo")
    if rid is not None:
        atual = base.buscar(None, "categoria_financeira", rid)
        if atual and atual["codigo"] and atual["tipo"] != tipo:
            raise RegraNegocioError("O tipo de uma categoria do sistema não pode ser alterado.")
    nome = v.texto(d.get("nome"), "o nome", obrigatorio=True, max_len=60)
    cb.garantir_unico("categoria_financeira", "nome", nome, rid, "Categoria já cadastrada.")
    return {"nome": nome, "tipo": tipo}


_VALIDADORES = {
    "marca": _marca,
    "modelo_aparelho": _modelo,
    "categoria_produto": _categoria_produto,
    "local_estoque": _local_estoque,
    "forma_pagamento": _forma_pagamento,
    "categoria_financeira": _categoria_financeira,
}


def _tabela(tabela: str) -> str:
    if tabela not in _VALIDADORES:
        raise RegraNegocioError("Tabela inválida.")
    return tabela


def salvar(executor: dict, tabela: str, registro_id: int | None, dados: dict) -> int | None:
    exigir_perfil(executor, ADMIN)
    limpos = _VALIDADORES[_tabela(tabela)](dados, registro_id)
    if registro_id is None:
        return cb.criar(executor, tabela, limpos, com_autor=False)
    cb.atualizar(executor, tabela, registro_id, limpos)
    return registro_id


def remover(executor: dict, tabela: str, registro_id: int) -> str:
    exigir_perfil(executor, ADMIN)
    if tabela == "categoria_financeira":
        cat = base.buscar(None, tabela, registro_id)
        if cat and cat["codigo"]:
            raise RegraNegocioError("Categoria usada nos lançamentos automáticos do sistema; "
                                    "não pode ser removida.")
    return cb.remover(executor, _tabela(tabela), registro_id)


def reativar(executor: dict, tabela: str, registro_id: int) -> None:
    exigir_perfil(executor, ADMIN)
    cb.reativar(executor, _tabela(tabela), registro_id)
