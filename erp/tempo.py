"""Data e hora no fuso da empresa (o servidor do Streamlit Cloud e o Supabase usam UTC)."""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from erp.excecoes import RegraNegocioError

FUSO = ZoneInfo("America/Recife")
FUSO_NOME = "America/Recife"


def agora() -> datetime:
    return datetime.now(FUSO)


def hoje() -> date:
    return agora().date()


def momento_operacao(momento: datetime | None) -> datetime:
    """Momento em que a operação acontece. Padrão: agora.

    Permitir informar o momento possibilita registrar operações retroativas
    (ex.: lançar um pagamento feito ontem) mas nunca no futuro.
    """
    if momento is None:
        return agora()
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=FUSO)
    if momento > agora():
        raise RegraNegocioError("A data da operação não pode estar no futuro.")
    return momento
