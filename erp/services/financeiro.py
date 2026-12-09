"""Financeiro: contas a receber/pagar, baixas e despesas.

Vendas, Ordens de Serviço e Compras chamam `gerar_receber` / `gerar_pagar`
dentro da própria transação: é assim que toda operação comercial vira, de
forma automática e consistente, um lançamento financeiro.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime
from decimal import ROUND_DOWN, Decimal

from sqlalchemy.engine import Connection

from erp import validacao as v
from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, FINANCEIRO, exigir_perfil
from erp.repositories import auditoria, base, financeiro as repo
from erp.tempo import momento_operacao

PERFIS = (ADMIN, FINANCEIRO)
TIPOS = {"RECEBER": "Conta a receber", "PAGAR": "Conta a pagar"}
_CENTAVO = Decimal("0.01")


# ---------------------------------------------------------------------
# Regras de parcelamento
# ---------------------------------------------------------------------

def validar_pagamento(forma_pagamento_id: int | None, parcelas) -> tuple[dict, int]:
    """Confere forma de pagamento ativa e número de parcelas permitido (RN19)."""
    forma = base.buscar(None, "forma_pagamento", forma_pagamento_id or 0)
    if forma is None or not forma["ativo"]:
        raise RegraNegocioError("Selecione uma forma de pagamento ativa.")
    parcelas = v.inteiro(parcelas or 1, "o número de parcelas", minimo=1)
    if forma["a_vista"] and parcelas != 1:
        raise RegraNegocioError(f"{forma['nome']} é sempre à vista (1 parcela).")
    if parcelas > forma["max_parcelas"]:
        raise RegraNegocioError(f"{forma['nome']} aceita no máximo {forma['max_parcelas']} parcelas.")
    return forma, parcelas


def dividir_parcelas(total: Decimal, parcelas: int) -> list[Decimal]:
    """Divide em parcelas iguais; os centavos que sobram vão para a última."""
    valor = (total / parcelas).quantize(_CENTAVO, ROUND_DOWN)
    lista = [valor] * parcelas
    lista[-1] += total - valor * parcelas
    return lista


def somar_meses(data: date, meses: int) -> date:
    mes = data.month - 1 + meses
    ano = data.year + mes // 12
    mes = mes % 12 + 1
    return date(ano, mes, min(data.day, calendar.monthrange(ano, mes)[1]))


def vencimentos(base_data: date, parcelas: int, a_vista: bool) -> list[date]:
    """À vista vence no dia; a prazo, a 1ª parcela vence em 30 dias (mês seguinte)."""
    if a_vista:
        return [base_data]
    return [somar_meses(base_data, i) for i in range(1, parcelas + 1)]


# ---------------------------------------------------------------------
# Geração automática de títulos (chamada pelos outros módulos)
# ---------------------------------------------------------------------

def _gerar(conn: Connection, tipo: str, usuario_id: int, *, descricao: str, categoria_codigo: str,
           valor: Decimal, forma: dict, parcelas: int, momento: datetime,
           extras: dict) -> list[int]:
    categoria_id = repo.categoria_por_codigo(conn, categoria_codigo)
    ids = []
    valores = dividir_parcelas(valor, parcelas)
    datas = vencimentos(momento.date(), parcelas, forma["a_vista"])
    for i, (valor_parcela, vencimento) in enumerate(zip(valores, datas), start=1):
        dados = {"descricao": descricao if parcelas == 1 else f"{descricao} ({i}/{parcelas})",
                 "categoria_id": categoria_id, "forma_pagamento_id": forma["id"],
                 "parcela": i, "total_parcelas": parcelas, "valor": valor_parcela,
                 "data_emissao": momento, "data_vencimento": vencimento,
                 "criado_por": usuario_id, **extras}
        conta_id = (repo.inserir_conta_receber(conn, dados) if tipo == "RECEBER"
                    else repo.inserir_conta_pagar(conn, dados))
        # À vista (dinheiro, Pix, débito): o dinheiro entra/sai na hora → título já quitado.
        if forma["a_vista"]:
            repo.inserir_baixa(conn, tipo, conta_id, valor_parcela, forma["id"], momento,
                               usuario_id, "Baixa automática (pagamento à vista)")
        ids.append(conta_id)
    return ids


def gerar_receber(conn: Connection, usuario_id: int, *, descricao: str, categoria_codigo: str,
                  valor: Decimal, forma: dict, parcelas: int, momento: datetime,
                  cliente_id: int | None = None, venda_id: int | None = None,
                  os_id: int | None = None) -> list[int]:
    return _gerar(conn, "RECEBER", usuario_id, descricao=descricao,
                  categoria_codigo=categoria_codigo, valor=valor, forma=forma, parcelas=parcelas,
                  momento=momento,
                  extras={"cliente_id": cliente_id, "venda_id": venda_id, "os_id": os_id})


def gerar_pagar(conn: Connection, usuario_id: int, *, descricao: str, categoria_codigo: str,
                valor: Decimal, forma: dict, parcelas: int, momento: datetime,
                fornecedor_id: int | None = None, compra_id: int | None = None) -> list[int]:
    return _gerar(conn, "PAGAR", usuario_id, descricao=descricao,
                  categoria_codigo=categoria_codigo, valor=valor, forma=forma, parcelas=parcelas,
                  momento=momento, extras={"fornecedor_id": fornecedor_id, "compra_id": compra_id})


def cancelar_receber_da_origem(conn: Connection, usuario_id: int, *, motivo: str,
                               momento: datetime, venda_id: int | None = None,
                               os_id: int | None = None, descricao_origem: str) -> Decimal:
    """Cancela os títulos de uma venda/OS cancelada (RN09).

    O que ainda não foi recebido é simplesmente cancelado. O que já foi recebido
    é devolvido ao cliente: gera uma conta a pagar 'Devoluções a clientes' já
    quitada, para que o fluxo de caixa mostre a saída do dinheiro.
    Retorna o valor devolvido.
    """
    devolvido = Decimal("0")
    forma_devolucao = None
    cliente_id = None
    for conta in repo.contas_da_origem(conn, venda_id=venda_id, os_id=os_id):
        repo.cancelar_conta(conn, "RECEBER", conta["id"], usuario_id, motivo, momento)
        if conta["valor_recebido"] > 0:
            devolvido += conta["valor_recebido"]
            forma_devolucao = conta["forma_pagamento_id"]
            cliente_id = conta["cliente_id"]
    if devolvido > 0:
        forma = base.buscar(conn, "forma_pagamento", forma_devolucao)
        conta_id = repo.inserir_conta_pagar(conn, {
            "descricao": f"Devolução ao cliente — {descricao_origem}",
            "categoria_id": repo.categoria_por_codigo(conn, "DEVOLUCAO_CLIENTE"),
            "fornecedor_id": None, "compra_id": None, "forma_pagamento_id": forma["id"],
            "parcela": 1, "total_parcelas": 1, "valor": devolvido, "data_emissao": momento,
            "data_vencimento": momento.date(), "criado_por": usuario_id})
        repo.inserir_baixa(conn, "PAGAR", conta_id, devolvido, forma["id"], momento, usuario_id,
                           f"Devolução (cliente #{cliente_id})" if cliente_id else "Devolução")
    return devolvido


# ---------------------------------------------------------------------
# Operações do usuário
# ---------------------------------------------------------------------

def baixar(executor: dict, tipo: str, conta_id: int, valor, forma_pagamento_id: int,
           observacao: str | None = None, momento: datetime | None = None) -> None:
    """Registra um recebimento ou pagamento, total ou parcial (RN12)."""
    exigir_perfil(executor, *PERFIS)
    v.opcao(tipo, TIPOS, "tipo de título")
    valor = v.dinheiro(valor, "o valor", permitir_zero=False)
    momento = momento_operacao(momento)
    forma, _ = validar_pagamento(forma_pagamento_id, 1)
    with transacao() as conn:
        conta = repo.bloquear_conta(conn, tipo, conta_id)
        if conta is None:
            raise RegraNegocioError("Título não encontrado.")
        if conta["status"] not in ("ABERTA", "PARCIAL"):
            raise RegraNegocioError("O título não está em aberto.")
        if valor > conta["saldo"]:
            raise RegraNegocioError(f"O valor excede o saldo em aberto ({conta['saldo']}) (RN12).")
        baixa_id = repo.inserir_baixa(conn, tipo, conta_id, valor, forma["id"], momento,
                                      executor["id"], v.texto(observacao, "a observação",
                                                              max_len=500))
        auditoria.registrar(conn, executor["id"], "BAIXAR", repo.TABELAS[tipo][0], conta_id,
                            {"baixa_id": baixa_id, "valor": valor, "forma": forma["nome"]})


def cancelar(executor: dict, tipo: str, conta_id: int, motivo: str) -> None:
    """Cancela um título sem baixas. Títulos de vendas, OS e compras são
    cancelados pela operação de origem, para manter os módulos coerentes."""
    exigir_perfil(executor, *PERFIS)
    v.opcao(tipo, TIPOS, "tipo de título")
    motivo = v.texto(motivo, "o motivo", obrigatorio=True, max_len=500)
    with transacao() as conn:
        conta = repo.bloquear_conta(conn, tipo, conta_id)
        if conta is None:
            raise RegraNegocioError("Título não encontrado.")
        if conta["status"] != "ABERTA":
            raise RegraNegocioError("Só é possível cancelar títulos em aberto e sem pagamentos.")
        origem = (conta.get("venda_id") or conta.get("os_id") or conta.get("compra_id"))
        if origem:
            raise RegraNegocioError("Este título foi gerado por uma venda, OS ou compra: "
                                    "cancele a operação de origem.")
        repo.cancelar_conta(conn, tipo, conta_id, executor["id"], motivo, momento_operacao(None))
        auditoria.registrar(conn, executor["id"], "CANCELAR", repo.TABELAS[tipo][0], conta_id,
                            {"motivo": motivo})


def lancar_despesa(executor: dict, descricao: str, categoria_id: int, valor,
                   primeiro_vencimento: date, parcelas=1, fornecedor_id: int | None = None,
                   momento: datetime | None = None) -> list[int]:
    """Despesa avulsa (aluguel, energia...) → contas a pagar mensais."""
    exigir_perfil(executor, *PERFIS)
    descricao = v.texto(descricao, "a descrição", obrigatorio=True, max_len=180)
    valor = v.dinheiro(valor, "o valor", permitir_zero=False)
    parcelas = v.inteiro(parcelas, "o número de parcelas", minimo=1, maximo=24)
    momento = momento_operacao(momento)
    categoria = base.buscar(None, "categoria_financeira", categoria_id or 0)
    if categoria is None or not categoria["ativo"] or categoria["tipo"] != "DESPESA":
        raise RegraNegocioError("Selecione uma categoria de despesa ativa.")
    if categoria["codigo"]:
        raise RegraNegocioError("Esta categoria é usada só nos lançamentos automáticos.")
    if fornecedor_id:
        fornecedor = base.buscar(None, "fornecedor", fornecedor_id)
        if fornecedor is None or not fornecedor["ativo"]:
            raise RegraNegocioError("Fornecedor inválido ou inativo.")
    if primeiro_vencimento is None:
        raise RegraNegocioError("Informe o vencimento.")
    ids = []
    with transacao() as conn:
        for i, valor_parcela in enumerate(dividir_parcelas(valor, parcelas)):
            ids.append(repo.inserir_conta_pagar(conn, {
                "descricao": descricao if parcelas == 1 else f"{descricao} ({i + 1}/{parcelas})",
                "categoria_id": categoria["id"], "fornecedor_id": fornecedor_id,
                "compra_id": None, "forma_pagamento_id": None, "parcela": i + 1,
                "total_parcelas": parcelas, "valor": valor_parcela, "data_emissao": momento,
                "data_vencimento": somar_meses(primeiro_vencimento, i),
                "criado_por": executor["id"]}))
        auditoria.registrar(conn, executor["id"], "CRIAR", "conta_pagar", ids[0],
                            {"despesa": descricao, "valor": valor, "parcelas": parcelas,
                             "titulos": ids})
    return ids
