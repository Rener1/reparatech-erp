import streamlit as st

from erp.repositories import estoque as repo
from erp.services import estoque as service
from erp.ui.componentes import cabecalho, executar_acao, moeda, usuario_logado

cabecalho("Ajuste de inventário", "Corrige o saldo depois de uma contagem física. A diferença "
                                  "vira uma movimentação com justificativa obrigatória.")
executor = usuario_logado()

saldos = {p["id"]: p for p in repo.listar_saldos()}
produto_id = st.selectbox("Produto", list(saldos), index=None, placeholder="Selecione...",
                          format_func=lambda i: f"{saldos[i]['sku']} — {saldos[i]['nome']}",
                          key="inv_produto")
if produto_id:
    p = saldos[produto_id]
    c1, c2, c3 = st.columns(3)
    c1.metric("Saldo no sistema", p["saldo_atual"])
    c2.metric("Custo médio", moeda(p["custo_medio"]))
    c3.metric("Local", p["local"] or "—")
    with st.form(f"inv_form_{produto_id}"):
        contada = st.number_input("Quantidade contada", min_value=0, step=1,
                                  value=p["saldo_atual"], key=f"inv_contada_{produto_id}")
        justificativa = st.text_area("Justificativa *",
                                     placeholder="Ex.: contagem mensal; 1 unidade danificada",
                                     key=f"inv_just_{produto_id}")
        if st.form_submit_button("Registrar ajuste", type="primary"):
            executar_acao(service.ajustar_inventario, executor, produto_id, contada, justificativa,
                          sucesso=lambda d: f"Ajuste registrado: {d:+d} unidade(s).",
                          limpar=("inv_",))
