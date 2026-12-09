"""Cadastro de clientes (RN10, RN11)."""
from __future__ import annotations

from erp import validacao as v
from erp.perfis import ADMIN, ATENDENTE, exigir_perfil
from erp.services import cadastro_base as cb

TABELA = "cliente"
PERFIS_EDICAO = (ADMIN, ATENDENTE)


def _validar(dados: dict, registro_id: int | None) -> dict:
    tipo = v.opcao(dados.get("tipo_pessoa"), ("F", "J"), "tipo de pessoa")
    limpos = {
        "tipo_pessoa": tipo,
        "nome": v.texto(dados.get("nome"), "o nome", obrigatorio=True, max_len=150),
        # CPF é opcional (consumidor de balcão); CNPJ é obrigatório para empresas.
        "cpf_cnpj": v.documento(dados.get("cpf_cnpj"), tipo, obrigatorio=(tipo == "J")),
        # Telefone obrigatório: é o canal para avisar que o aparelho está pronto.
        "telefone": v.telefone(dados.get("telefone"), obrigatorio=True),
        "email": v.email(dados.get("email")),
        "endereco": v.texto(dados.get("endereco"), "o endereço", max_len=255),
        "bairro": v.texto(dados.get("bairro"), "o bairro", max_len=100),
        "cidade": v.texto(dados.get("cidade"), "a cidade", max_len=100),
        "uf": v.uf(dados.get("uf")),
    }
    cb.garantir_unico(TABELA, "cpf_cnpj", limpos["cpf_cnpj"], registro_id,
                      "Já existe um cliente com este CPF/CNPJ (RN11).")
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
