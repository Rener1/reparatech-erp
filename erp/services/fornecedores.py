"""Cadastro de fornecedores (RN10, RN11)."""
from __future__ import annotations

from erp import validacao as v
from erp.perfis import ADMIN, FINANCEIRO, exigir_perfil
from erp.services import cadastro_base as cb

TABELA = "fornecedor"
PERFIS_EDICAO = (ADMIN, FINANCEIRO)


def _validar(dados: dict, registro_id: int | None) -> dict:
    limpos = {
        "razao_social": v.texto(dados.get("razao_social"), "a razão social",
                                obrigatorio=True, max_len=150),
        "nome_fantasia": v.texto(dados.get("nome_fantasia"), "o nome fantasia", max_len=150),
        "cnpj": v.documento(dados.get("cnpj"), "J", obrigatorio=True),
        "telefone": v.telefone(dados.get("telefone")),
        "email": v.email(dados.get("email")),
        "contato": v.texto(dados.get("contato"), "o contato", max_len=100),
        "cidade": v.texto(dados.get("cidade"), "a cidade", max_len=100),
        "uf": v.uf(dados.get("uf")),
        "prazo_entrega_dias": v.inteiro(dados.get("prazo_entrega_dias"), "o prazo de entrega",
                                        minimo=0, maximo=365, obrigatorio=False),
    }
    cb.garantir_unico(TABELA, "cnpj", limpos["cnpj"], registro_id,
                      "Já existe um fornecedor com este CNPJ (RN11).")
    return limpos


def criar(executor: dict, dados: dict) -> int:
    exigir_perfil(executor, *PERFIS_EDICAO)
    return cb.criar(executor, TABELA, _validar(dados, None))


def atualizar(executor: dict, registro_id: int, dados: dict) -> None:
    exigir_perfil(executor, *PERFIS_EDICAO)
    cb.atualizar(executor, TABELA, registro_id, _validar(dados, registro_id))


def remover(executor: dict, registro_id: int) -> str:
    exigir_perfil(executor, *PERFIS_EDICAO)
    return cb.remover(executor, TABELA, registro_id)


def reativar(executor: dict, registro_id: int) -> None:
    exigir_perfil(executor, *PERFIS_EDICAO)
    cb.reativar(executor, TABELA, registro_id)
