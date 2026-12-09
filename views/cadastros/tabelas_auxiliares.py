from typing import Callable

import streamlit as st

from erp.repositories import auxiliares as repo
from erp.services import auxiliares as service
from erp.ui.componentes import (acoes_registro, cabecalho, executar_acao, indice,
                                tabela_selecionavel, usuario_logado)

cabecalho("Tabelas auxiliares", "Listas de apoio usadas pelos demais cadastros e módulos.")
executor = usuario_logado()
ATIVO = st.column_config.CheckboxColumn("Ativo")


def secao(tabela: str, titulo_novo: str, linhas: list[dict], colunas: dict,
          formulario: Callable[[dict | None, str], dict | None],
          nome: Callable[[dict], str]) -> None:
    """Padrão de cada aba: tabela selecionável + edição + novo registro."""
    chave_tabela = f"tab_{tabela}"
    selecionado = tabela_selecionavel(linhas, chave_tabela, colunas)
    if selecionado:
        st.markdown(f"**Editar: {nome(selecionado)}**")
        dados = formulario(selecionado, f"form_{tabela}_{selecionado['id']}")
        if dados:
            executar_acao(service.salvar, executor, tabela, selecionado["id"], dados,
                          sucesso="Registro atualizado.")
        acoes_registro(selecionado, executor, service.remover, service.reativar,
                       chave_tabela, nome(selecionado), tabela)
    with st.expander(titulo_novo, icon=":material/add:"):
        chave_novo = f"form_{tabela}_novo"
        dados = formulario(None, chave_novo)
        if dados:
            executar_acao(service.salvar, executor, tabela, None, dados,
                          sucesso="Registro cadastrado.", limpar=(chave_novo,))


def _botao(registro):
    return st.form_submit_button("Salvar" if registro else "Cadastrar", type="primary")


# --- formulários ------------------------------------------------------

def form_nome(rotulo: str):
    def formulario(r: dict | None, chave: str) -> dict | None:
        with st.form(chave):
            nome = st.text_input(rotulo, value=(r or {}).get("nome") or "", key=f"{chave}_nome")
            if _botao(r):
                return {"nome": nome}
        return None
    return formulario


def form_modelo(r: dict | None, chave: str) -> dict | None:
    d = r or {}
    marcas = {m["id"]: m["nome"] for m in repo.marcas(incluir_inativos=False)}
    with st.form(chave):
        c1, c2, c3 = st.columns(3)
        marca = c1.selectbox("Marca *", list(marcas), format_func=marcas.get,
                             index=indice(list(marcas), d.get("marca_id"), None),
                             key=f"{chave}_marca")
        nome = c2.text_input("Modelo *", value=d.get("nome") or "", key=f"{chave}_nome")
        tipos = list(service.TIPOS_APARELHO)
        tipo = c3.selectbox("Tipo *", tipos, format_func=service.TIPOS_APARELHO.get,
                            index=indice(tipos, d.get("tipo")), key=f"{chave}_tipo")
        if _botao(r):
            return {"marca_id": marca, "nome": nome, "tipo": tipo}
    return None


def form_local(r: dict | None, chave: str) -> dict | None:
    d = r or {}
    with st.form(chave):
        c1, c2 = st.columns([1, 3])
        codigo = c1.text_input("Código *", value=d.get("codigo") or "", key=f"{chave}_codigo",
                               help="Ex.: P01, GAV-02")
        descricao = c2.text_input("Descrição *", value=d.get("descricao") or "",
                                  key=f"{chave}_descricao")
        if _botao(r):
            return {"codigo": codigo, "descricao": descricao}
    return None


def form_pagamento(r: dict | None, chave: str) -> dict | None:
    d = r or {}
    tipos = list(service.TIPOS_PAGAMENTO)
    with st.form(chave):
        c1, c2, c3, c4 = st.columns([2, 2, 1, 1], vertical_alignment="bottom")
        nome = c1.text_input("Nome *", value=d.get("nome") or "", key=f"{chave}_nome")
        tipo = c2.selectbox("Tipo *", tipos, format_func=service.TIPOS_PAGAMENTO.get,
                            index=indice(tipos, d.get("tipo")), key=f"{chave}_tipo")
        a_vista = c3.checkbox("À vista", value=d.get("a_vista", True), key=f"{chave}_avista",
                              help="Dinheiro, Pix e débito são sempre à vista.")
        parcelas = c4.number_input("Máx. parcelas", min_value=1, max_value=24, step=1,
                                   value=d.get("max_parcelas") or 1, key=f"{chave}_parcelas")
        if _botao(r):
            return {"nome": nome, "tipo": tipo, "a_vista": a_vista, "max_parcelas": parcelas}
    return None


def form_categoria_financeira(r: dict | None, chave: str) -> dict | None:
    d = r or {}
    tipos = list(service.TIPOS_FINANCEIROS)
    with st.form(chave):
        c1, c2 = st.columns([3, 1])
        nome = c1.text_input("Nome *", value=d.get("nome") or "", key=f"{chave}_nome")
        tipo = c2.selectbox("Tipo *", tipos, format_func=service.TIPOS_FINANCEIROS.get,
                            index=indice(tipos, d.get("tipo")), key=f"{chave}_tipo",
                            disabled=bool(d.get("codigo")))
        if d.get("codigo"):
            st.caption("Categoria do sistema (lançamentos automáticos): o tipo não pode mudar.")
        if _botao(r):
            return {"nome": nome, "tipo": tipo}
    return None


# --- abas -------------------------------------------------------------

abas = st.tabs(["Marcas", "Modelos de aparelho", "Categorias de produto", "Locais de estoque",
                "Formas de pagamento", "Categorias financeiras"])

with abas[0]:
    secao("marca", "Nova marca", repo.marcas(), {"nome": "Marca", "ativo": ATIVO},
          form_nome("Nome da marca *"), lambda r: r["nome"])

with abas[1]:
    secao("modelo_aparelho", "Novo modelo", repo.modelos(),
          {"marca": "Marca", "nome": "Modelo", "tipo": "Tipo", "ativo": ATIVO},
          form_modelo, lambda r: f"{r['marca']} {r['nome']}")

with abas[2]:
    secao("categoria_produto", "Nova categoria", repo.categorias_produto(),
          {"nome": "Categoria", "ativo": ATIVO}, form_nome("Nome da categoria *"),
          lambda r: r["nome"])

with abas[3]:
    secao("local_estoque", "Novo local", repo.locais_estoque(),
          {"codigo": "Código", "descricao": "Descrição", "ativo": ATIVO},
          form_local, lambda r: r["codigo"])

with abas[4]:
    secao("forma_pagamento", "Nova forma de pagamento", repo.formas_pagamento(),
          {"nome": "Forma", "tipo": "Tipo", "a_vista": st.column_config.CheckboxColumn("À vista"),
           "max_parcelas": "Máx. parcelas", "ativo": ATIVO},
          form_pagamento, lambda r: r["nome"])

with abas[5]:
    linhas = repo.categorias_financeiras()
    for linha in linhas:
        linha["sistema"] = bool(linha["codigo"])
    secao("categoria_financeira", "Nova categoria financeira", linhas,
          {"nome": "Categoria", "tipo": "Tipo",
           "sistema": st.column_config.CheckboxColumn("Do sistema",
                                                      help="Usada nos lançamentos automáticos"),
           "ativo": ATIVO},
          form_categoria_financeira, lambda r: r["nome"])
