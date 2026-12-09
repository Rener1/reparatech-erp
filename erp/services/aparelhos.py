"""Cadastro de aparelhos dos clientes."""
from __future__ import annotations

from erp import validacao as v
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, ATENDENTE, TECNICO, exigir_perfil
from erp.repositories import base
from erp.services import cadastro_base as cb

TABELA = "aparelho"
PERFIS_EDICAO = (ADMIN, ATENDENTE, TECNICO)


def imei_valido(imei: str) -> bool:
    """IMEI tem 15 dígitos e o último é verificador (algoritmo de Luhn)."""
    if len(imei) != 15 or not imei.isdigit():
        return False
    soma = 0
    for i, ch in enumerate(imei):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        soma += d
    return soma % 10 == 0


def _validar(dados: dict) -> dict:
    cliente = base.buscar(None, "cliente", dados.get("cliente_id") or 0)
    if cliente is None or not cliente["ativo"]:
        raise RegraNegocioError("Selecione um cliente ativo.")
    modelo = base.buscar(None, "modelo_aparelho", dados.get("modelo_id") or 0)
    if modelo is None or not modelo["ativo"]:
        raise RegraNegocioError("Selecione um modelo ativo.")
    imei_serie = v.texto(dados.get("imei_serie"), "o IMEI/nº de série", max_len=40)
    if imei_serie:
        imei_serie = imei_serie.upper().replace(" ", "")
        # Só números com 15 dígitos são tratados como IMEI e validados.
        if imei_serie.isdigit() and len(imei_serie) == 15 and not imei_valido(imei_serie):
            raise RegraNegocioError("IMEI inválido (dígito verificador não confere).")
    return {
        "cliente_id": cliente["id"],
        "modelo_id": modelo["id"],
        "imei_serie": imei_serie,
        "cor": v.texto(dados.get("cor"), "a cor", max_len=30),
        "observacoes": v.texto(dados.get("observacoes"), "as observações", max_len=1000),
    }


def criar(executor: dict, dados: dict) -> int:
    exigir_perfil(executor, *PERFIS_EDICAO)
    return cb.criar(executor, TABELA, _validar(dados))


def atualizar(executor: dict, registro_id: int, dados: dict) -> None:
    exigir_perfil(executor, *PERFIS_EDICAO)
    cb.atualizar(executor, TABELA, registro_id, _validar(dados))


def remover(executor: dict, registro_id: int) -> str:
    exigir_perfil(executor, *PERFIS_EDICAO)
    return cb.remover(executor, TABELA, registro_id)


def reativar(executor: dict, registro_id: int) -> None:
    exigir_perfil(executor, *PERFIS_EDICAO)
    cb.reativar(executor, TABELA, registro_id)
