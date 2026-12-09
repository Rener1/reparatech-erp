import streamlit as st

from erp.repositories import clientes as repo
from erp.services import clientes as service
from erp.ui.componentes import (acoes_registro, cabecalho, executar_acao, filtros_busca,
                                indice, tabela_selecionavel, usuario_logado)
from erp.validacao import UFS, formatar_documento, formatar_telefone

TABELA = "tabela_clientes"
TIPOS = {"F": "Pessoa física", "J": "Pessoa jurídica"}

cabecalho("Clientes", "Pessoas e empresas atendidas pela assistência.")
executor = usuario_logado()


def formulario(cliente: dict | None, chave: str) -> dict | None:
    """Formulário de cliente. Retorna os dados digitados quando enviado."""
    c = cliente or {}
    with st.form(chave):
        c1, c2, c3 = st.columns([1, 2, 1])
        tipo = c1.selectbox("Tipo", list(TIPOS), format_func=TIPOS.get,
                            index=indice(list(TIPOS), c.get("tipo_pessoa", "F")), key=f"{chave}_tipo")
        nome = c2.text_input("Nome / razão social *", value=c.get("nome") or "", key=f"{chave}_nome")
        documento = c3.text_input("CPF / CNPJ", value=formatar_documento(c.get("cpf_cnpj")),
                                  help="Obrigatório para pessoa jurídica.", key=f"{chave}_documento")
        c1, c2 = st.columns(2)
        telefone = c1.text_input("Telefone *", value=formatar_telefone(c.get("telefone")),
                                 placeholder="(87) 99999-9999", key=f"{chave}_telefone")
        email = c2.text_input("E-mail", value=c.get("email") or "", key=f"{chave}_email")
        c1, c2, c3, c4 = st.columns([3, 2, 2, 1])
        endereco = c1.text_input("Endereço", value=c.get("endereco") or "", key=f"{chave}_endereco")
        bairro = c2.text_input("Bairro", value=c.get("bairro") or "", key=f"{chave}_bairro")
        cidade = c3.text_input("Cidade", value=c.get("cidade") or "", key=f"{chave}_cidade")
        uf = c4.selectbox("UF", [""] + UFS, index=indice([""] + UFS, c.get("uf") or "PE"), key=f"{chave}_uf")
        if st.form_submit_button("Salvar" if cliente else "Cadastrar", type="primary"):
            return {"tipo_pessoa": tipo, "nome": nome, "cpf_cnpj": documento,
                    "telefone": telefone, "email": email, "endereco": endereco,
                    "bairro": bairro, "cidade": cidade, "uf": uf}
    return None


consulta, novo = st.tabs(["Consultar", "Novo cliente"])

with consulta:
    busca, inativos = filtros_busca("clientes", "Nome, CPF/CNPJ, telefone ou e-mail")
    linhas = repo.listar(busca, inativos)
    for linha in linhas:
        linha["documento"] = formatar_documento(linha["cpf_cnpj"])
        linha["fone"] = formatar_telefone(linha["telefone"])
    selecionado = tabela_selecionavel(linhas, TABELA, {
        "nome": "Nome", "documento": "CPF/CNPJ", "fone": "Telefone", "email": "E-mail",
        "cidade": "Cidade", "uf": "UF", "ativo": st.column_config.CheckboxColumn("Ativo"),
    })

    if selecionado:
        st.subheader(selecionado["nome"])
        editar, historico = st.tabs(["Dados", "Histórico"])
        with editar:
            dados = formulario(selecionado, f"form_cliente_{selecionado['id']}")
            if dados:
                executar_acao(service.atualizar, executor, selecionado["id"], dados,
                              sucesso="Cliente atualizado.")
            acoes_registro(selecionado, executor, service.remover, service.reativar,
                           TABELA, selecionado["nome"])
        with historico:
            st.markdown("**Ordens de serviço**")
            st.dataframe(repo.historico_os(selecionado["id"]), hide_index=True, column_config={
                "id": "OS", "data_abertura": st.column_config.DatetimeColumn(
                    "Abertura", format="DD/MM/YYYY"),
                "aparelho": "Aparelho", "status": "Status",
                "valor_total": st.column_config.NumberColumn("Total", format="R$ %.2f")})
            st.markdown("**Compras no balcão**")
            st.dataframe(repo.historico_vendas(selecionado["id"]), hide_index=True, column_config={
                "id": "Venda", "data": st.column_config.DatetimeColumn("Data", format="DD/MM/YYYY"),
                "status": "Status",
                "total": st.column_config.NumberColumn("Total", format="R$ %.2f")})

with novo:
    dados = formulario(None, "form_cliente_novo")
    if dados:
        executar_acao(service.criar, executor, dados, sucesso="Cliente cadastrado.",
                      limpar=("form_cliente_novo",))
