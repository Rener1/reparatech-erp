import streamlit as st

from erp.repositories import servicos as repo
from erp.services import servicos as service
from erp.ui.componentes import (acoes_registro, cabecalho, executar_acao, filtros_busca,
                                tabela_selecionavel, usuario_logado)

TABELA = "tabela_servicos"

cabecalho("Serviços", "Catálogo de mão de obra usado nos orçamentos das ordens de serviço.")
executor = usuario_logado()


def formulario(s: dict | None, chave: str) -> dict | None:
    d = s or {}
    with st.form(chave):
        c1, c2, c3 = st.columns([3, 1, 1])
        nome = c1.text_input("Nome *", value=d.get("nome") or "", key=f"{chave}_nome")
        preco = c2.number_input("Preço (R$) *", min_value=0.0, step=5.0, format="%.2f",
                                value=float(d.get("preco") or 0), key=f"{chave}_preco")
        tempo = c3.number_input("Tempo estimado (min)", min_value=1, max_value=1440, step=10,
                                value=d.get("tempo_estimado_min"), key=f"{chave}_tempo")
        descricao = st.text_area("Descrição", value=d.get("descricao") or "", height=80,
                                 key=f"{chave}_descricao")
        if st.form_submit_button("Salvar" if s else "Cadastrar", type="primary"):
            return {"nome": nome, "preco": preco, "tempo_estimado_min": tempo,
                    "descricao": descricao}
    return None


consulta, novo = st.tabs(["Consultar", "Novo serviço"])

with consulta:
    busca, inativos = filtros_busca("servicos", "Nome ou descrição")
    selecionado = tabela_selecionavel(repo.listar(busca, inativos), TABELA, {
        "nome": "Serviço", "descricao": "Descrição",
        "preco": st.column_config.NumberColumn("Preço", format="R$ %.2f"),
        "tempo_estimado_min": st.column_config.NumberColumn("Tempo (min)"),
        "ativo": st.column_config.CheckboxColumn("Ativo"),
    })
    if selecionado:
        st.subheader(selecionado["nome"])
        dados = formulario(selecionado, f"form_servico_{selecionado['id']}")
        if dados:
            executar_acao(service.atualizar, executor, selecionado["id"], dados,
                          sucesso="Serviço atualizado.")
        acoes_registro(selecionado, executor, service.remover, service.reativar, TABELA,
                       selecionado["nome"])

with novo:
    dados = formulario(None, "form_servico_novo")
    if dados:
        executar_acao(service.criar, executor, dados, sucesso="Serviço cadastrado.",
                      limpar=("form_servico_novo",))
