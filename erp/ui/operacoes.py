"""Componentes de interface das telas de operação (compras, vendas, OS, financeiro)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pandas as pd
import streamlit as st

from erp.repositories import auxiliares
from erp.tempo import hoje

CORES_STATUS = {
    # vendas / compras / títulos
    "ORCAMENTO": "gray", "PEDIDO": "blue", "FINALIZADA": "green", "RECEBIDA": "green",
    "ABERTA": "blue", "PARCIAL": "orange", "QUITADA": "green", "CANCELADA": "red",
    # OS
    "EM_DIAGNOSTICO": "violet", "AGUARDANDO_APROVACAO": "orange", "APROVADA": "blue",
    "EM_EXECUCAO": "violet", "PRONTA": "green", "ENTREGUE": "gray", "REPROVADA": "red",
    "DEVOLVIDA": "gray",
}


def badge_status(status: str, rotulos: dict[str, str]) -> None:
    st.badge(rotulos.get(status, status), color=CORES_STATUS.get(status, "gray"))


def filtro_periodo(chave: str, dias: int = 30, rotulo: str = "Período") -> tuple[date, date]:
    valor = st.date_input(rotulo, value=(hoje() - timedelta(days=dias), hoje()),
                          format="DD/MM/YYYY", key=f"periodo_{chave}")
    if isinstance(valor, (list, tuple)):
        if len(valor) == 2:
            return valor[0], valor[1]
        if len(valor) == 1:
            return valor[0], valor[0]
    return hoje() - timedelta(days=dias), hoje()


def editor_itens(chave: str, opcoes: dict[int, str], *, rotulo_item: str = "Produto",
                 com_custo: bool = False, iniciais: list[dict] | None = None,
                 max_qtd: int = 1000) -> list[dict]:
    """Tabela editável de itens (linhas dinâmicas). Retorna [{id, quantidade, [custo]}]."""
    colunas: dict[str, Any] = {
        "item": st.column_config.SelectboxColumn(rotulo_item, options=list(opcoes),
                                                 format_func=lambda i: opcoes.get(i, "?"),
                                                 required=True, width="large"),
        "quantidade": st.column_config.NumberColumn("Qtd.", min_value=1, max_value=max_qtd,
                                                    step=1, default=1, required=True),
    }
    dados: dict[str, list] = {"item": [], "quantidade": []}
    if com_custo:
        colunas["custo"] = st.column_config.NumberColumn("Custo unit. (R$)", min_value=0.01,
                                                         step=0.01, format="%.2f", required=True)
        dados["custo"] = []
    for i in iniciais or []:
        dados["item"].append(i["item"])
        dados["quantidade"].append(i["quantidade"])
        if com_custo:
            dados["custo"].append(i.get("custo"))
    df = pd.DataFrame(dados).astype({"item": "Int64", "quantidade": "Int64",
                                     **({"custo": "float"} if com_custo else {})})
    editado = st.data_editor(df, key=chave, num_rows="dynamic", hide_index=True,
                             column_config=colunas, width="stretch")
    itens = []
    for linha in editado.to_dict("records"):
        if pd.isna(linha.get("item")):
            continue
        item = {"id": int(linha["item"]),
                "quantidade": None if pd.isna(linha.get("quantidade")) else int(linha["quantidade"])}
        if com_custo:
            item["custo"] = None if pd.isna(linha.get("custo")) else float(linha["custo"])
        itens.append(item)
    return itens


def seletor_pagamento(chave: str, container=None, permitir_parcelas: bool = True) -> tuple[int | None, int]:
    """Forma de pagamento + parcelas (respeitando à vista / máximo da forma)."""
    alvo = container or st
    formas = {f["id"]: f for f in auxiliares.formas_pagamento(incluir_inativos=False)}
    c1, c2 = alvo.columns([2, 1])
    forma_id = c1.selectbox("Forma de pagamento", list(formas),
                            format_func=lambda i: formas[i]["nome"], index=None,
                            placeholder="Selecione...", key=f"{chave}_forma")
    forma = formas.get(forma_id)
    a_prazo = permitir_parcelas and forma is not None and not forma["a_vista"]
    parcelas = c2.number_input("Parcelas", min_value=1,
                               max_value=forma["max_parcelas"] if a_prazo else 1,
                               value=1, step=1, disabled=not a_prazo, key=f"{chave}_parcelas_"
                               f"{forma_id}")
    return forma_id, int(parcelas)


def tabela(linhas: list[dict], colunas: dict[str, Any], **kwargs: Any) -> None:
    """Tabela somente leitura com ordem/rótulos de colunas."""
    if not linhas:
        st.caption("Nenhum registro.")
        return
    st.dataframe(linhas, hide_index=True, column_order=list(colunas), column_config=colunas,
                 **kwargs)


def coluna_moeda(rotulo: str) -> Any:
    return st.column_config.NumberColumn(rotulo, format="R$ %.2f")


def coluna_data(rotulo: str, com_hora: bool = False) -> Any:
    if com_hora:
        return st.column_config.DatetimeColumn(rotulo, format="DD/MM/YYYY HH:mm")
    return st.column_config.DateColumn(rotulo, format="DD/MM/YYYY")
