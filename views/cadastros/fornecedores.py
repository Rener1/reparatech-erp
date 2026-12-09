import streamlit as st

from erp.repositories import fornecedores as repo
from erp.services import fornecedores as service
from erp.ui.componentes import (acoes_registro, cabecalho, executar_acao, filtros_busca,
                                indice, tabela_selecionavel, usuario_logado)
from erp.validacao import UFS, formatar_documento, formatar_telefone

TABELA = "tabela_fornecedores"

cabecalho("Fornecedores", "Distribuidores de peças e acessórios.")
executor = usuario_logado()


def formulario(f: dict | None, chave: str) -> dict | None:
    d = f or {}
    with st.form(chave):
        c1, c2, c3 = st.columns([2, 2, 1])
        razao = c1.text_input("Razão social *", value=d.get("razao_social") or "",
                              key=f"{chave}_razao")
        fantasia = c2.text_input("Nome fantasia", value=d.get("nome_fantasia") or "",
                                 key=f"{chave}_fantasia")
        cnpj = c3.text_input("CNPJ *", value=formatar_documento(d.get("cnpj")), key=f"{chave}_cnpj")
        c1, c2, c3 = st.columns(3)
        contato = c1.text_input("Pessoa de contato", value=d.get("contato") or "",
                                key=f"{chave}_contato")
        telefone = c2.text_input("Telefone", value=formatar_telefone(d.get("telefone")),
                                 key=f"{chave}_telefone")
        email = c3.text_input("E-mail", value=d.get("email") or "", key=f"{chave}_email")
        c1, c2, c3 = st.columns([3, 1, 2])
        cidade = c1.text_input("Cidade", value=d.get("cidade") or "", key=f"{chave}_cidade")
        uf = c2.selectbox("UF", [""] + UFS, index=indice([""] + UFS, d.get("uf") or ""),
                          key=f"{chave}_uf")
        prazo = c3.number_input("Prazo de entrega (dias)", min_value=0, max_value=365, step=1,
                                value=d.get("prazo_entrega_dias"), key=f"{chave}_prazo")
        if st.form_submit_button("Salvar" if f else "Cadastrar", type="primary"):
            return {"razao_social": razao, "nome_fantasia": fantasia, "cnpj": cnpj,
                    "contato": contato, "telefone": telefone, "email": email,
                    "cidade": cidade, "uf": uf, "prazo_entrega_dias": prazo}
    return None


consulta, novo = st.tabs(["Consultar", "Novo fornecedor"])

with consulta:
    busca, inativos = filtros_busca("fornecedores", "Razão social, nome fantasia ou CNPJ")
    linhas = repo.listar(busca, inativos)
    for linha in linhas:
        linha["documento"] = formatar_documento(linha["cnpj"])
        linha["fone"] = formatar_telefone(linha["telefone"])
    selecionado = tabela_selecionavel(linhas, TABELA, {
        "nome_fantasia": "Nome fantasia", "razao_social": "Razão social", "documento": "CNPJ",
        "contato": "Contato", "fone": "Telefone", "prazo_entrega_dias": "Prazo (dias)",
        "ativo": st.column_config.CheckboxColumn("Ativo"),
    })

    if selecionado:
        st.subheader(selecionado["nome_fantasia"] or selecionado["razao_social"])
        dados_tab, historico = st.tabs(["Dados", "Histórico de compras"])
        with dados_tab:
            dados = formulario(selecionado, f"form_fornecedor_{selecionado['id']}")
            if dados:
                executar_acao(service.atualizar, executor, selecionado["id"], dados,
                              sucesso="Fornecedor atualizado.")
            acoes_registro(selecionado, executor, service.remover, service.reativar, TABELA,
                           selecionado["razao_social"])
        with historico:
            st.dataframe(repo.historico_compras(selecionado["id"]), hide_index=True, column_config={
                "id": "Compra",
                "data_pedido": st.column_config.DatetimeColumn("Pedido", format="DD/MM/YYYY"),
                "status": "Status", "numero_nota": "Nota fiscal",
                "valor_total": st.column_config.NumberColumn("Total", format="R$ %.2f")})

with novo:
    dados = formulario(None, "form_fornecedor_novo")
    if dados:
        executar_acao(service.criar, executor, dados, sucesso="Fornecedor cadastrado.",
                      limpar=("form_fornecedor_novo",))
