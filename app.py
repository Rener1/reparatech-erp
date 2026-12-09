"""ReparaTech ERP — ponto de entrada.

Fluxo: login Google (st.login) → vínculo com um usuário do sistema →
menu filtrado pelo perfil (st.navigation) → página escolhida.
"""
import streamlit as st

from erp.perfis import PERFIS
from erp.services import usuarios as usuarios_service
from erp.ui.componentes import exibir_mensagem_pendente
from erp.ui.navegacao import paginas_do_perfil

st.set_page_config(page_title="ReparaTech ERP", page_icon=":material/build:", layout="wide")


def tela_login() -> None:
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        st.title(":material/build: ReparaTech ERP")
        st.write("Sistema de gestão da assistência técnica.")
        st.button("Entrar com Google", icon=":material/login:", type="primary",
                  on_click=st.login, args=("google",), width="stretch")


def tela_sem_acesso() -> None:
    st.title("Acesso não autorizado")
    st.warning(f"A conta **{st.user.email}** não está cadastrada ou está inativa. "
               "Peça a um administrador para liberar o seu acesso.",
               icon=":material/lock:")
    st.button("Sair", icon=":material/logout:", on_click=st.logout)


if not st.user.is_logged_in:
    tela_login()
    st.stop()

# Vincula a conta Google ao usuário do sistema uma vez por sessão.
if st.session_state.get("usuario_email") != st.user.email:
    st.session_state["usuario"] = usuarios_service.autenticar(
        st.user.email, st.user.get("name"), list(st.secrets.get("app", {}).get("admins", [])))
    st.session_state["usuario_email"] = st.user.email

usuario = st.session_state["usuario"]
if usuario is None:
    tela_sem_acesso()
    st.stop()

with st.sidebar:
    st.markdown(f"**{usuario['nome']}**  \n{PERFIS[usuario['perfil']]}")
    st.caption(usuario["email"])
    st.button("Sair", icon=":material/logout:", on_click=st.logout, width="stretch")

exibir_mensagem_pendente()
st.navigation(paginas_do_perfil(usuario["perfil"])).run()
