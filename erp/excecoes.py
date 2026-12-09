"""Exceções da camada de negócio."""


class RegraNegocioError(Exception):
    """Operação recusada por uma regra de negócio (mensagem exibida ao usuário)."""


class AcessoNegadoError(RegraNegocioError):
    """Usuário sem permissão para a operação (RN15)."""
