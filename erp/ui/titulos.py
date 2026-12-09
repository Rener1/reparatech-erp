"""Tela comum de contas a receber e a pagar."""
from __future__ import annotations

import streamlit as st

from erp.repositories import financeiro as repo
from erp.services import financeiro as service
from erp.ui.componentes import executar_acao, moeda, tabela_selecionavel, usuario_logado
from erp.ui.operacoes import badge_status, coluna_data, coluna_moeda, filtro_periodo, seletor_pagamento, tabela

SITUACOES = {"EM_ABERTO": "Em aberto", "VENCIDAS": "Vencidas", "QUITADA": "Quitadas",
             "CANCELADA": "Canceladas", "TODAS": "Todas"}
STATUS = {"ABERTA": "Aberta", "PARCIAL": "Parcial", "QUITADA": "Quitada", "CANCELADA": "Cancelada"}


def pagina_titulos(tipo: str) -> None:
    executor = usuario_logado()
    receber = tipo == "RECEBER"
    chave = tipo.lower()
    c1, c2, c3 = st.columns([1, 2, 2])
    situacao = c1.selectbox("Situação", list(SITUACOES), format_func=SITUACOES.get,
                            key=f"sit_{chave}")
    with c2:
        usar_periodo = st.toggle("Filtrar por vencimento", key=f"usa_periodo_{chave}")
        inicio, fim = filtro_periodo(chave, dias=60, rotulo="Vencimento") if usar_periodo \
            else (None, None)
    busca = c3.text_input("Descrição", key=f"busca_{chave}")

    linhas = repo.listar_contas(tipo, situacao, inicio, fim, busca)
    abertas = [l for l in linhas if l["status"] in ("ABERTA", "PARCIAL")]
    m1, m2, m3 = st.columns(3)
    m1.metric("Títulos listados", len(linhas), border=True)
    m2.metric("Saldo em aberto", moeda(sum(l["saldo"] for l in abertas)), border=True)
    m3.metric("Vencido", moeda(sum(l["saldo"] for l in abertas if l["vencida"])), border=True)

    for linha in linhas:
        linha["alerta"] = "⚠️" if linha["vencida"] else ""
        linha["situacao"] = STATUS[linha["status"]]
    selecionado = tabela_selecionavel(linhas, f"tabela_{chave}", {
        "alerta": st.column_config.TextColumn("", help="Vencida"),
        "data_vencimento": coluna_data("Vencimento"), "descricao": "Descrição",
        "pessoa": "Cliente" if receber else "Fornecedor", "categoria": "Categoria",
        "origem": "Origem", "parcela": "Parcela", "valor": coluna_moeda("Valor"),
        "pago": coluna_moeda("Recebido" if receber else "Pago"), "saldo": coluna_moeda("Saldo"),
        "situacao": "Situação",
    })
    if not selecionado:
        return

    t = selecionado
    st.subheader(t["descricao"])
    badge_status(t["status"], STATUS)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Valor", moeda(t["valor"]))
    c2.metric("Recebido" if receber else "Pago", moeda(t["pago"]))
    c3.metric("Saldo", moeda(t["saldo"]))
    c4.metric("Vencimento", f"{t['data_vencimento']:%d/%m/%Y}")

    baixas = repo.baixas_da_conta(tipo, t["id"])
    if baixas:
        st.markdown("**Pagamentos registrados**")
        tabela(baixas, {"data_baixa": coluna_data("Data", True), "valor": coluna_moeda("Valor"),
                        "forma_pagamento": "Forma", "usuario": "Usuário",
                        "observacao": "Observação"})

    if t["status"] in ("ABERTA", "PARCIAL"):
        st.markdown("**Registrar " + ("recebimento**" if receber else "pagamento**"))
        c1, c2 = st.columns([1, 3])
        valor = c1.number_input("Valor (R$)", min_value=0.01, max_value=float(t["saldo"]),
                                value=float(t["saldo"]), step=1.0, format="%.2f",
                                key=f"baixa_valor_{chave}_{t['id']}",
                                help="Pode ser parcial (RN12).")
        with c2:
            forma, _ = seletor_pagamento(f"baixa_{chave}_{t['id']}", permitir_parcelas=False)
        obs = st.text_input("Observação", key=f"baixa_obs_{chave}_{t['id']}")
        if st.button("Confirmar", type="primary", key=f"baixar_{chave}_{t['id']}"):
            executar_acao(service.baixar, executor, tipo, t["id"], valor, forma, obs,
                          sucesso="Baixa registrada.")
    if t["status"] == "ABERTA" and t["origem"] in (None, "Despesa"):
        with st.popover("Cancelar título", icon=":material/cancel:"):
            motivo = st.text_input("Motivo", key=f"motivo_tit_{chave}_{t['id']}")
            if st.button("Confirmar cancelamento", key=f"cancelar_tit_{chave}_{t['id']}"):
                executar_acao(service.cancelar, executor, tipo, t["id"], motivo,
                              sucesso="Título cancelado.", limpar=(f"tabela_{chave}",))
    elif t["status"] == "CANCELADA":
        st.warning(f"Cancelado: {t['motivo_cancelamento']}")
