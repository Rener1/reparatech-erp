"""Catálogo de serviços (mão de obra)."""
from __future__ import annotations

from erp import validacao as v
from erp.perfis import ADMIN, exigir_perfil
from erp.services import cadastro_base as cb

TABELA = "servico"


def _validar(dados: dict, registro_id: int | None) -> dict:
    limpos = {
        "nome": v.texto(dados.get("nome"), "o nome", obrigatorio=True, max_len=120),
        "descricao": v.texto(dados.get("descricao"), "a descrição", max_len=1000),
        "preco": v.dinheiro(dados.get("preco"), "o preço", permitir_zero=False),
        "tempo_estimado_min": v.inteiro(dados.get("tempo_estimado_min"), "o tempo estimado",
                                        minimo=1, maximo=1440, obrigatorio=False),
    }
    cb.garantir_unico(TABELA, "nome", limpos["nome"], registro_id,
                      "Já existe um serviço com este nome.")
    return limpos


def criar(executor: dict, dados: dict) -> int:
    exigir_perfil(executor, ADMIN)
    return cb.criar(executor, TABELA, _validar(dados, None), com_autor=False)


def atualizar(executor: dict, registro_id: int, dados: dict) -> None:
    exigir_perfil(executor, ADMIN)
    cb.atualizar(executor, TABELA, registro_id, _validar(dados, registro_id))


def remover(executor: dict, registro_id: int) -> str:
    exigir_perfil(executor, ADMIN)
    return cb.remover(executor, TABELA, registro_id)


def reativar(executor: dict, registro_id: int) -> None:
    exigir_perfil(executor, ADMIN)
    cb.reativar(executor, TABELA, registro_id)
