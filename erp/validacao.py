"""Validações e normalizações reutilizadas pelos services."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from erp.excecoes import RegraNegocioError

UFS = ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
       "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def somente_digitos(valor: str | None) -> str:
    return re.sub(r"\D", "", valor or "")


def _digito(numeros: str, pesos: list[int]) -> str:
    resto = sum(int(n) * p for n, p in zip(numeros, pesos)) % 11
    return "0" if resto < 2 else str(11 - resto)


def cpf_valido(cpf: str) -> bool:
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    d1 = _digito(cpf[:9], list(range(10, 1, -1)))
    d2 = _digito(cpf[:10], list(range(11, 1, -1)))
    return cpf[9:] == d1 + d2


def cnpj_valido(cnpj: str) -> bool:
    if len(cnpj) != 14 or cnpj == cnpj[0] * 14:
        return False
    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    d1 = _digito(cnpj[:12], pesos)
    d2 = _digito(cnpj[:13], [6] + pesos)
    return cnpj[12:] == d1 + d2


def formatar_documento(doc: str | None) -> str:
    if not doc:
        return ""
    if len(doc) == 11:
        return f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
    if len(doc) == 14:
        return f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
    return doc


# ---------------------------------------------------------------------
# Normalizadores: recebem o valor digitado e devolvem o valor a gravar,
# ou levantam RegraNegocioError com uma mensagem para o usuário.
# ---------------------------------------------------------------------

def texto(valor: str | None, rotulo: str, *, obrigatorio: bool = False,
          max_len: int | None = None) -> str | None:
    valor = (valor or "").strip()
    if not valor:
        if obrigatorio:
            raise RegraNegocioError(f"Informe {rotulo}.")
        return None
    if max_len and len(valor) > max_len:
        raise RegraNegocioError(f"{rotulo.capitalize()} deve ter no máximo {max_len} caracteres.")
    return valor


def documento(valor: str | None, tipo_pessoa: str, *, obrigatorio: bool = False) -> str | None:
    """CPF (pessoa física) ou CNPJ (jurídica), validando os dígitos verificadores (RN11)."""
    doc = somente_digitos(valor)
    nome = "CPF" if tipo_pessoa == "F" else "CNPJ"
    if not doc:
        if obrigatorio:
            raise RegraNegocioError(f"Informe o {nome}.")
        return None
    valido = cpf_valido(doc) if tipo_pessoa == "F" else cnpj_valido(doc)
    if not valido:
        raise RegraNegocioError(f"{nome} inválido.")
    return doc


def email(valor: str | None, *, obrigatorio: bool = False) -> str | None:
    valor = texto(valor, "o e-mail", obrigatorio=obrigatorio, max_len=255)
    if valor is None:
        return None
    valor = valor.lower()
    if not _EMAIL_RE.match(valor):
        raise RegraNegocioError("E-mail inválido.")
    return valor


def telefone(valor: str | None, *, obrigatorio: bool = False) -> str | None:
    digitos = somente_digitos(valor)
    if not digitos:
        if obrigatorio:
            raise RegraNegocioError("Informe o telefone.")
        return None
    if len(digitos) not in (10, 11):
        raise RegraNegocioError("Telefone deve ter DDD + número (10 ou 11 dígitos).")
    return digitos


def formatar_telefone(tel: str | None) -> str:
    if not tel:
        return ""
    if len(tel) == 11:
        return f"({tel[:2]}) {tel[2:7]}-{tel[7:]}"
    if len(tel) == 10:
        return f"({tel[:2]}) {tel[2:6]}-{tel[6:]}"
    return tel


def uf(valor: str | None) -> str | None:
    valor = (valor or "").strip().upper()
    if not valor:
        return None
    if valor not in UFS:
        raise RegraNegocioError("UF inválida.")
    return valor


def dinheiro(valor, rotulo: str, *, permitir_zero: bool = True) -> Decimal:
    try:
        convertido = Decimal(str(valor)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise RegraNegocioError(f"{rotulo.capitalize()} inválido.") from None
    if convertido < 0:
        raise RegraNegocioError(f"{rotulo.capitalize()} não pode ser negativo.")
    if not permitir_zero and convertido == 0:
        raise RegraNegocioError(f"{rotulo.capitalize()} deve ser maior que zero.")
    return convertido


def inteiro(valor, rotulo: str, *, minimo: int | None = None, maximo: int | None = None,
            obrigatorio: bool = True) -> int | None:
    if valor is None or valor == "":
        if obrigatorio:
            raise RegraNegocioError(f"Informe {rotulo}.")
        return None
    try:
        convertido = int(valor)
    except (ValueError, TypeError):
        raise RegraNegocioError(f"{rotulo.capitalize()} inválido.") from None
    if minimo is not None and convertido < minimo:
        raise RegraNegocioError(f"{rotulo.capitalize()} deve ser no mínimo {minimo}.")
    if maximo is not None and convertido > maximo:
        raise RegraNegocioError(f"{rotulo.capitalize()} deve ser no máximo {maximo}.")
    return convertido


def opcao(valor, opcoes, rotulo: str):
    if valor not in opcoes:
        raise RegraNegocioError(f"{rotulo.capitalize()} inválido.")
    return valor
