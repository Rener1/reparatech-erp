import streamlit as st

from erp.perfis import PERFIS
from erp.repositories import usuarios as repo
from erp.services import usuarios as service
from erp.ui.componentes import cabecalho, executar_acao, usuario_logado

cabecalho("Usuários", "Contas Google com acesso ao sistema e seus perfis (RN15).")
executor = usuario_logado()

usuarios = repo.listar()
st.dataframe(
    usuarios, hide_index=True,
    column_order=["nome", "email", "perfil", "ativo", "ultimo_acesso"],
    column_config={
        "nome": "Nome", "email": "E-mail",
        "perfil": "Perfil",
        "ativo": st.column_config.CheckboxColumn("Ativo"),
        "ultimo_acesso": st.column_config.DatetimeColumn("Último acesso", format="DD/MM/YYYY HH:mm"),
    },
)

novo, editar = st.tabs(["Novo usuário", "Editar usuário"])

with novo:
    with st.form("form_novo_usuario", clear_on_submit=True):
        email = st.text_input("E-mail da conta Google")
        nome = st.text_input("Nome")
        perfil = st.selectbox("Perfil", list(PERFIS), format_func=PERFIS.get)
        if st.form_submit_button("Cadastrar", type="primary"):
            executar_acao(service.criar, executor, email, nome, perfil,
                          sucesso="Usuário cadastrado.")

with editar:
    if usuarios:
        por_id = {u["id"]: u for u in usuarios}
        selecionado = por_id[st.selectbox(
            "Usuário", list(por_id), format_func=lambda i: f"{por_id[i]['nome']} ({por_id[i]['email']})")]
        with st.form("form_editar_usuario"):
            nome_ed = st.text_input("Nome", value=selecionado["nome"],
                                    key=f"nome_{selecionado['id']}")
            perfil_ed = st.selectbox("Perfil", list(PERFIS), format_func=PERFIS.get,
                                     index=list(PERFIS).index(selecionado["perfil"]),
                                     key=f"perfil_{selecionado['id']}")
            ativo_ed = st.checkbox("Ativo", value=selecionado["ativo"],
                                   key=f"ativo_{selecionado['id']}")
            if st.form_submit_button("Salvar", type="primary"):
                executar_acao(service.atualizar, executor, selecionado["id"],
                              nome_ed, perfil_ed, ativo_ed, sucesso="Usuário atualizado.")
