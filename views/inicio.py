import streamlit as st

from erp.perfis import ADMIN, FINANCEIRO
from erp.repositories import painel
from erp.ui.componentes import moeda, usuario_logado

usuario = usuario_logado()
st.title(f"Olá, {usuario['nome'].split()[0]}!")
st.caption("Resumo da operação da ReparaTech")

r = painel.resumo()
c1, c2, c3 = st.columns(3)
c1.metric("OS em andamento", r["os_em_andamento"], border=True)
c2.metric("OS prontas para retirada", r["os_prontas"], border=True)
c3.metric("Produtos abaixo do mínimo", r["produtos_abaixo_minimo"], border=True)

if usuario["perfil"] in (ADMIN, FINANCEIRO):
    c4, c5 = st.columns(2)
    c4.metric("A receber vencido", moeda(r["receber_vencido"]), border=True)
    c5.metric("A pagar vencido", moeda(r["pagar_vencido"]), border=True)

if r["produtos_abaixo_minimo"]:
    st.subheader("Reposição necessária (RN13)")
    st.dataframe(painel.produtos_abaixo_minimo(), hide_index=True, column_config={
        "sku": "SKU", "nome": "Produto", "saldo_atual": "Saldo",
        "estoque_minimo": "Mínimo", "local": "Local"})
