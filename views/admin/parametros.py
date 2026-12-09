import streamlit as st

from erp.repositories import parametros as repo
from erp.services import parametros as service
from erp.ui.componentes import cabecalho, executar_acao, usuario_logado

cabecalho("Parâmetros", "Valores usados pelas regras de negócio.")
executor = usuario_logado()

for p in repo.listar():
    with st.form(f"form_param_{p['chave']}"):
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        valor = c1.text_input(p["descricao"], value=p["valor"])
        if c2.form_submit_button("Salvar"):
            executar_acao(service.atualizar, executor, p["chave"], valor,
                          sucesso="Parâmetro atualizado.")
