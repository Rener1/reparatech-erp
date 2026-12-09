"""Cadastro de produtos (peças e acessórios).

Saldo e custo médio NÃO são editados aqui: o saldo muda só por movimentações
de estoque (compras, vendas, OS, inventário) e o custo médio é recalculado no
recebimento das compras (RN07). Todo produto nasce com saldo zero.
"""
from __future__ import annotations

import re

from erp import validacao as v
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, FINANCEIRO, exigir_perfil
from erp.repositories import base
from erp.services import cadastro_base as cb

TABELA = "produto"
PERFIS_EDICAO = (ADMIN, FINANCEIRO)
TIPOS = {"PECA": "Peça", "ACESSORIO": "Acessório"}
UNIDADES = ["UN", "PC", "KIT", "CX"]
_SKU_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-_.]*$")


def _ativo(tabela: str, registro_id: int | None, rotulo: str, obrigatorio: bool) -> int | None:
    if registro_id is None:
        if obrigatorio:
            raise RegraNegocioError(f"Informe {rotulo}.")
        return None
    registro = base.buscar(None, tabela, registro_id)
    if registro is None or not registro["ativo"]:
        raise RegraNegocioError(f"{rotulo.capitalize()} não existe ou está inativo(a).")
    return registro_id


def _validar(dados: dict, registro_id: int | None) -> dict:
    sku = v.texto(dados.get("sku"), "o SKU", obrigatorio=True, max_len=30).upper()
    if not _SKU_RE.match(sku):
        raise RegraNegocioError("SKU deve conter apenas letras, números, hífen, ponto ou _.")
    limpos = {
        "sku": sku,
        "nome": v.texto(dados.get("nome"), "o nome", obrigatorio=True, max_len=150),
        "tipo": v.opcao(dados.get("tipo"), TIPOS, "tipo"),
        "categoria_id": _ativo("categoria_produto", dados.get("categoria_id"), "a categoria", True),
        "modelo_compativel_id": _ativo("modelo_aparelho", dados.get("modelo_compativel_id"),
                                       "o modelo compatível", False),
        "local_id": _ativo("local_estoque", dados.get("local_id"), "o local de estoque", False),
        "unidade": v.opcao(dados.get("unidade", "UN"), UNIDADES, "unidade"),
        "preco_venda": v.dinheiro(dados.get("preco_venda"), "o preço de venda",
                                  permitir_zero=False),
        "estoque_minimo": v.inteiro(dados.get("estoque_minimo", 0), "o estoque mínimo",
                                    minimo=0, maximo=100000),
    }
    cb.garantir_unico(TABELA, "sku", sku, registro_id, "Já existe um produto com este SKU.")
    return limpos


def criar(executor: dict, dados: dict) -> int:
    exigir_perfil(executor, *PERFIS_EDICAO)
    return cb.criar(executor, TABELA, _validar(dados, None))


def atualizar(executor: dict, registro_id: int, dados: dict) -> None:
    exigir_perfil(executor, *PERFIS_EDICAO)
    cb.atualizar(executor, TABELA, registro_id, _validar(dados, registro_id))


def remover(executor: dict, registro_id: int) -> str:
    exigir_perfil(executor, *PERFIS_EDICAO)
    produto = base.buscar(None, TABELA, registro_id)
    if produto and produto["saldo_atual"] > 0:
        raise RegraNegocioError("Produto com saldo em estoque não pode ser removido. "
                                "Zere o saldo (venda ou ajuste de inventário) antes.")
    return cb.remover(executor, TABELA, registro_id)


def reativar(executor: dict, registro_id: int) -> None:
    exigir_perfil(executor, *PERFIS_EDICAO)
    cb.reativar(executor, TABELA, registro_id)
