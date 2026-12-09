from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

import streamlit as st

from erp.repositories import financeiro as repo
from erp.tempo import hoje
from erp.ui.componentes import cabecalho, moeda
from erp.ui.operacoes import coluna_data, coluna_moeda, filtro_periodo, tabela

cabecalho("Fluxo de caixa", "Realizado: dinheiro que efetivamente entrou e saiu (baixas). "
                            "Previsto: títulos ainda em aberto, por vencimento.")

realizado, previsto = st.tabs(["Realizado", "Previsto"])

with realizado:
    inicio, fim = filtro_periodo("fluxo", dias=30)
    movimentos = repo.fluxo_realizado(inicio, fim)
    saldo_inicial = repo.saldo_realizado_ate(inicio)
    entradas = sum((m["valor"] for m in movimentos if m["valor"] > 0), Decimal("0"))
    saidas = -sum((m["valor"] for m in movimentos if m["valor"] < 0), Decimal("0"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Saldo inicial", moeda(saldo_inicial), border=True)
    c2.metric("Entradas", moeda(entradas), border=True)
    c3.metric("Saídas", moeda(saidas), border=True)
    c4.metric("Saldo final", moeda(saldo_inicial + entradas - saidas),
              delta=moeda(entradas - saidas), border=True)

    por_dia: dict = defaultdict(lambda: {"entradas": Decimal("0"), "saidas": Decimal("0")})
    por_categoria: dict = defaultdict(lambda: Decimal("0"))
    for m in movimentos:
        dia = m["data_baixa"].date()
        por_dia[dia]["entradas" if m["valor"] > 0 else "saidas"] += abs(m["valor"])
        por_categoria[(m["tipo"], m["categoria"])] += abs(m["valor"])
    acumulado = saldo_inicial
    diario = []
    for dia in sorted(por_dia):
        acumulado += por_dia[dia]["entradas"] - por_dia[dia]["saidas"]
        diario.append({"dia": dia, **por_dia[dia], "saldo": acumulado})

    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown("**Movimento diário**")
        tabela(diario, {"dia": coluna_data("Dia"), "entradas": coluna_moeda("Entradas"),
                        "saidas": coluna_moeda("Saídas"), "saldo": coluna_moeda("Saldo")})
    with c2:
        st.markdown("**Por categoria**")
        tabela([{"tipo": "Entrada" if t == "ENTRADA" else "Saída", "categoria": c, "valor": v}
                for (t, c), v in sorted(por_categoria.items())],
               {"tipo": "Tipo", "categoria": "Categoria", "valor": coluna_moeda("Valor")})
    with st.expander("Lançamentos do período"):
        tabela(movimentos, {"data_baixa": coluna_data("Data", True), "tipo": "Tipo",
                            "categoria": "Categoria", "descricao": "Descrição",
                            "forma_pagamento": "Forma", "valor": coluna_moeda("Valor")})

with previsto:
    dias = st.segmented_control("Horizonte", [30, 60, 90], default=30,
                                format_func=lambda d: f"{d} dias", key="horizonte_fluxo")
    titulos = repo.fluxo_previsto(hoje() + timedelta(days=dias or 30))
    a_receber = sum((t["valor_aberto"] for t in titulos if t["valor_aberto"] > 0), Decimal("0"))
    a_pagar = -sum((t["valor_aberto"] for t in titulos if t["valor_aberto"] < 0), Decimal("0"))
    vencidos = sum((t["valor_aberto"] for t in titulos if t["data_vencimento"] < hoje()),
                   Decimal("0"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("A receber", moeda(a_receber), border=True)
    c2.metric("A pagar", moeda(a_pagar), border=True)
    c3.metric("Saldo previsto", moeda(a_receber - a_pagar), border=True)
    c4.metric("Vencidos (líquido)", moeda(vencidos), border=True,
              help="Títulos com vencimento já passado e ainda em aberto.")
    for t in titulos:
        t["tipo_nome"] = "A receber" if t["tipo"] == "ENTRADA" else "A pagar"
        t["alerta"] = "⚠️" if t["data_vencimento"] < hoje() else ""
    tabela(titulos, {"alerta": st.column_config.TextColumn("", help="Vencido"),
                     "data_vencimento": coluna_data("Vencimento"), "tipo_nome": "Tipo",
                     "descricao": "Descrição", "valor_aberto": coluna_moeda("Valor")})
